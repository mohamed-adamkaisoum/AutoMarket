from __future__ import annotations

from typing import Any

import pandas as pd

from auto_market_ai.config import CLEAN_DATA_PATH


import os
from functools import lru_cache
import time
import json
from auto_market_ai.ml.predict import model_features, load_model
from auto_market_ai.ml.v3 import confidence
from auto_market_ai.data.schema import ML_FEATURES


def snapshot(path=CLEAN_DATA_PATH):
    data = pd.read_csv(path, low_memory=False)
    fresh = path.with_name("recent.csv")
    if fresh.exists():
        data = pd.concat([data, pd.read_csv(fresh)], ignore_index=True)
    return data.drop_duplicates("list_id", keep="last")


def load_catalog(path=CLEAN_DATA_PATH):
    live = path.with_name("active.json")
    token = live.stat().st_mtime_ns if live.exists() else 0
    data = _verified(live, token, int(time.time() // 300))
    if data.empty:
        return data
    cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=48)
    return data[pd.to_datetime(data.checked_at, utc=True, errors="coerce") >= cutoff]


@lru_cache(maxsize=1)
def _verified(live, token, bucket):
    if os.getenv("DATABASE_URL"):
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            data = pd.DataFrame([r[0] for r in db.execute("SELECT payload FROM verified_cars")])
    else:
        data = pd.DataFrame(json.loads(live.read_text(encoding="utf8")) if live.exists() else [])
    if data.empty:
        return pd.DataFrame(columns=["list_id", "date_publication", "checked_at", "prix", *ML_FEATURES])
    for feature in ("puissance_fiscale_num", "nombre_portes_num"):
        data[feature] = pd.to_numeric(data[feature], errors="coerce")
    artifact = load_model()
    x = model_features(data, artifact)
    data["estimate"] = artifact["model"].predict(x).round()
    if artifact.get("calibration"):
        data["confidence"] = [confidence(row, artifact, p)["confidence"]
                              for row,p in zip(x.itertuples(), data.estimate)]
    # Keep the historical reference pool independent from the inventory for sale.
    if CLEAN_DATA_PATH.exists():
        pool = pd.read_csv(CLEAN_DATA_PATH, usecols=["list_id", "brand_model", "annee"])
        counts = pool.groupby(["brand_model", "annee"]).size()
        data["comparables"] = [
            int(counts.get((r.brand_model, r.annee), 0)) for r in data.itertuples()
        ] - data.list_id.isin(pool.list_id).astype(int)
        data["comparables"] = data.comparables.clip(lower=0)
    else:
        data["comparables"] = data.groupby(["brand_model", "annee"]).prix.transform("size") - 1
    return data


LISTING_CARD_FIELDS = [
    "confidence", "checked_at", "list_id", "estimate", "comparables", "date_publication", "reason",
    "id",
    "titre",
    "marque",
    "modele",
    "annee",
    "kilometrage",
    "prix",
    "carburant",
    "boite_vitesses",
    "puissance_fiscale",
    "ville",
    "etat",
    "premiere_main",
    "nombre_portes",
    "equipements",
    "type_vendeur",
    "image_url",
    "url",
    "similarity_score",
]


def to_listing_card(row: dict[str, Any]) -> dict[str, Any]:
    card = {field: row.get(field) for field in LISTING_CARD_FIELDS if pd.notna(row.get(field))}
    card["price_history"] = row.get("price_history", [])
    return card


def get_facets(catalog: pd.DataFrame | None = None) -> dict[str, Any]:
    data = catalog.copy() if catalog is not None else load_catalog()
    if data.empty:
        return dict(brands=[], cities=[], fuels=[], transmissions=[], total_listings=0,
                    price=dict(min=0, max=0, median=0))
    def facet_list(series: pd.Series, top_n: int) -> list[dict[str, Any]]:
        counts = series.astype(str).value_counts().head(top_n)
        return [{"value": str(index), "count": int(count)} for index, count in counts.items()]

    return {
        "brands": facet_list(data["marque"], 40),
        "cities": facet_list(data["ville"], 20),
        "fuels": sorted(data["carburant"].dropna().astype(str).unique().tolist()),
        "transmissions": sorted(data["boite_vitesses"].dropna().astype(str).unique().tolist()),
        "price": {
            "min": float(data["prix"].min()),
            "max": float(data["prix"].max()),
            "median": float(data["prix"].median()),
        },
        "total_listings": int(len(data)),
    }


def get_market_signals(catalog: pd.DataFrame | None = None) -> dict[str, Any]:
    data = catalog.copy() if catalog is not None else load_catalog()
    if data.empty:
        return dict(total_listings=0, median_price=0, median_year=0, median_mileage=0,
                    automatic_share_pct=0, diesel_share_pct=0, segments={}, top_brands=[])
    segments = {
        "under_100k": data["prix"] < 100_000,
        "100k_250k": data["prix"].between(100_000, 250_000, inclusive="left"),
        "250k_500k": data["prix"].between(250_000, 500_000, inclusive="left"),
        "luxury_500k_plus": data["prix"] >= 500_000,
    }
    by_segment = {}
    for name, mask in segments.items():
        segment = data[mask]
        if segment.empty:
            continue
        by_segment[name] = {
            "count": int(len(segment)),
            "median_price": float(segment["prix"].median()),
            "median_year": float(segment["annee"].median()),
            "median_km": float(segment["kilometrage"].median()),
        }

    top_brands = (
        data.groupby("marque")["prix"]
        .agg(count="count", median_price="median")
        .sort_values("count", ascending=False)
        .head(10)
        .reset_index()
    )
    auto_share = float((data["boite_vitesses"] == "automatique").mean())
    diesel_share = float((data["carburant"] == "diesel").mean())

    return {
        "total_listings": int(len(data)),
        "median_price": float(data["prix"].median()),
        "median_year": float(data["annee"].median()),
        "median_mileage": float(data["kilometrage"].median()),
        "automatic_share_pct": round(auto_share * 100, 1),
        "diesel_share_pct": round(diesel_share * 100, 1),
        "segments": by_segment,
        "top_brands": top_brands.to_dict(orient="records"),

    }
