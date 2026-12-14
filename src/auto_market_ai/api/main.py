from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from auto_market_ai.catalog import get_facets, get_market_signals
from auto_market_ai.config import METRICS_PATH
from auto_market_ai.deal_finder import classify_deal
from auto_market_ai.ml.predict import predict_price_ranges, explain
from auto_market_ai.recommendation import recommend_cars
from auto_market_ai.profiles import Profile


app = FastAPI(title="Auto Market AI", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CarInput(BaseModel):
    titre: str = Field(default="", max_length=500)
    marque: str
    modele: str
    annee: int
    kilometrage: int
    carburant: str
    boite_vitesses: str
    puissance_fiscale: str | None = None
    etat: str | None = None
    ville: str | None = None
    premiere_main: str | None = None
    nombre_portes: int | None = None
    equipements: str | None = None
    type_vendeur: str | None = None
    prix: float | None = None


class RecommendationInput(BaseModel):
    profile: Profile = "all"
    budget: float | None = Field(default=None, gt=0)
    marque: str | None = None
    modele: str | None = None
    carburant: str | None = None
    boite_vitesses: str | None = None
    ville: str | None = None
    annee_min: int | None = Field(default=None, ge=1980, le=2030)
    kilometrage_max: int | None = Field(default=None, ge=0)
    top_n: int = Field(default=10, ge=1, le=50)


class SearchInput(BaseModel):
    profile: Profile = "all"
    recent: bool = False
    priority: str = "value"
    budget: float = Field(gt=0, description="Budget maximum en MAD")
    marque: str | None = None
    modele: str | None = None
    carburant: str | None = None
    boite_vitesses: str | None = None
    ville: str | None = None
    annee_min: int | None = Field(default=None, ge=1980, le=2030)
    kilometrage_max: int | None = Field(default=None, ge=0)
    top_n: int = Field(default=20, ge=1, le=50)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/model-metrics")
def model_metrics() -> dict[str, Any]:
    if not METRICS_PATH.exists():
        raise HTTPException(status_code=404, detail="Metrics file not found.")
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    recent = METRICS_PATH.with_name("v3_recent.json")
    if recent.exists() and "v3" in METRICS_PATH.name:
        metrics["recent"] = json.loads(recent.read_text(encoding="utf-8"))
    return metrics


@app.get("/catalog/facets")
def catalog_facets() -> dict[str, Any]:
    try:
        return get_facets()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/market-signals")
def market_signals() -> dict[str, Any]:
    try:
        return get_market_signals()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/predict")
def predict(car: CarInput) -> dict[str, Any]:
    try:
        prediction = predict_price_ranges([car.model_dump()])[0]
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    prediction["predicted_price"] = prediction.pop("estimated_price")
    return prediction


@app.post("/deal-analysis")
def deal_analysis(car: CarInput) -> dict[str, Any]:
    if car.prix is None:
        raise HTTPException(status_code=400, detail="Le champ prix est requis pour analyser un deal.")
    if car.prix <= 0:
        raise HTTPException(status_code=400, detail="Le prix affiche doit etre positif.")
    try:
        bounds = predict_price_ranges([car.model_dump()])[0]
        factors = explain(car.model_dump())
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    deal = classify_deal(bounds["estimated_price"], car.prix)
    if bounds["estimated_low"] <= car.prix <= bounds["estimated_high"]:
        deal["classification"] = "fair_price"
    return {**deal, **bounds, "factors": factors}


@app.post("/recommendations")
def recommendations(preferences: RecommendationInput) -> dict[str, Any]:
    try:
        results = recommend_cars(
            preferences.model_dump(exclude_none=True),
            top_n=preferences.top_n,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"results": results, "count": len(results)}


@app.post("/search")
def search_cars(filters: SearchInput) -> dict[str, Any]:
    try:
        results = recommend_cars(filters.model_dump(exclude_none=True), top_n=filters.top_n)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    message = None
    if not results:
        message = "Aucune annonce ne correspond a ces criteres. Essayez un budget plus eleve ou moins de filtres."
    return {"results": results, "count": len(results), "message": message}


@app.get("/listing/{list_id}")
def listing_analysis(list_id: int):
    from auto_market_ai.catalog import load_catalog
    from auto_market_ai.ml.predict import model_features, load_model
    from auto_market_ai.ml.v3 import confidence

    data = load_catalog()
    row = data.loc[data.list_id == list_id].copy()
    if row.empty:
        raise HTTPException(404, "Annonce introuvable")
    artifact = load_model()
    features = model_features(row, artifact)
    price = float(row.estimate.iloc[0])
    listed = float(row.prix.iloc[0])
    if artifact.get("calibration"):
        bounds = confidence(features.iloc[0], artifact, price)
    else:
        bounds = dict(estimated_low=price*(1+artifact["residual_q10"]),
                      estimated_high=price*(1+artifact["residual_q90"]))
    deal = classify_deal(price, listed)
    if bounds["estimated_low"] <= listed <= bounds["estimated_high"]:
        deal["classification"] = "fair_price"
    return {**deal, **bounds, "factors": explain(None, features)}


@app.get("/listing/{list_id}/photo")
def listing_photo(list_id: int):
    from fastapi.responses import RedirectResponse, Response
    from auto_market_ai.photos import resolve_photo
    from auto_market_ai.catalog import load_catalog

    data = load_catalog()
    rows = data.loc[data.list_id == list_id]
    if not rows.empty:
        row = rows.iloc[0]
        photo = resolve_photo(list_id, row.url, row.get("image_url"))
        if photo:
            return RedirectResponse(photo, headers={"Cache-Control": "private, max-age=3600"})
    return Response(status_code=404)


class AvitoInput(BaseModel):
    url: str = Field(min_length=1,max_length=2048)


@app.post("/avito/analyze")
def analyze_link(payload: AvitoInput):
    from auto_market_ai.avito_link import fetch_listing
    result = fetch_listing(payload.url)
    result["analysis"] = None
    if not result["missing"]:
        car = CarInput(**result["car"])
        result["analysis"] = deal_analysis(car)
    return result
