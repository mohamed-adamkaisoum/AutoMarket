from __future__ import annotations

import pandas as pd
from auto_market_ai.profiles import benchmarks, personalize
from auto_market_ai.catalog import load_catalog, to_listing_card
from auto_market_ai.preprocessing.cleaning import FUEL_MAP, TRANSMISSION_MAP, normalize_category


def _normalize_preference(key: str, value: object) -> str:
    text = str(value).strip()
    if not text:
        return ""
    if key == "carburant":
        return normalize_category(text, FUEL_MAP)
    if key == "boite_vitesses":
        return normalize_category(text, TRANSMISSION_MAP)
    return normalize_category(text)


def apply_filters(data: pd.DataFrame, preferences: dict) -> pd.DataFrame:
    filtered = data.copy()
    if preferences.get("recent"):
        dates = pd.to_datetime(filtered.date_publication, utc=True, errors="coerce")
        filtered = filtered[dates >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)]
    budget = preferences.get("budget")
    if budget is not None:
        filtered = filtered[filtered["prix"] <= float(budget)]

    if preferences.get("annee_min"):
        filtered = filtered[filtered["annee"] >= int(preferences["annee_min"])]

    if preferences.get("kilometrage_max") is not None:
        filtered = filtered[filtered["kilometrage"] <= int(preferences["kilometrage_max"])]

    for key in ("marque", "modele", "carburant", "boite_vitesses", "ville"):
        value = preferences.get(key)
        if not value:
            continue
        normalized = _normalize_preference(key, value)
        filtered = filtered[filtered[key].astype(str).str.lower() == normalized]

    return filtered


def recommend_cars(
    preferences: dict,
    catalog: pd.DataFrame | None = None,
    top_n: int = 10,
    slim: bool = True,
) -> list[dict]:
    data = catalog.copy() if catalog is not None else load_catalog()
    if data.empty:
        return []

    filtered = apply_filters(data, preferences)
    if filtered.empty:
        return []

    ranked = filtered.copy()
    gap = 1 - ranked.prix / ranked.estimate
    value = (.5 + gap * 2).clip(0, 1).where(gap.abs() <= .4, 0)
    support = (ranked.comparables / 10).clip(0, 1)
    value = .5 + (value - .5) * support
    age = ranked.annee.rank(pct=True)
    usage = ranked.kilometrage.rank(ascending=False, pct=True)
    weights = {"recent": (.2, .65, .15), "km": (.2, .15, .65),
               "value": (.6, .2, .2)}
    a, b, c = weights.get(preferences.get("priority"), weights["value"])
    ranked["similarity_score"] = a * value + b * age + c * usage
    personalize(ranked, preferences.get("profile","all"), age, usage)
    ranked["reason"] = "Prix proche de la référence"
    ranked.loc[gap > .08, "reason"] = "Sous la référence"
    ranked.loc[gap < -.08, "reason"] = "Au-dessus de la référence"
    ranked.loc[ranked.comparables < 3, "reason"] = "Peu de comparables"
    ranked.loc[gap.abs() > .4, "reason"] = "Écart inhabituel à vérifier"
    ranked = ranked.sort_values(["similarity_score", "prix"], ascending=[False, True]).head(top_n)
    records = ranked.to_dict(orient="records")
    if not slim:
        return records
    return [dict(to_listing_card(row), benchmarks=benchmarks(row),
                 profile_reason=row.get("profile_reason","")) for row in records]
