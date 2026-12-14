from functools import lru_cache


from pathlib import Path

import joblib
import pandas as pd

from auto_market_ai.config import MODEL_PATH, CURRENT_YEAR
from auto_market_ai.ml.v3 import confidence, enrich
from auto_market_ai.data.schema import ML_FEATURES
from auto_market_ai.preprocessing.cleaning import clean_dataset


@lru_cache(maxsize=2)
def load_model(model_path: Path = MODEL_PATH):
    if not model_path.exists():
        raise FileNotFoundError(f"Modele introuvable: {model_path}")
    return joblib.load(model_path)


def apply_market_reference(features: pd.DataFrame, artifact: dict) -> pd.DataFrame:
    reference = artifact.get("market_reference") or {}
    if not reference:
        return features

    global_median = float(reference.get("global_median", 100_000))
    brand_model_ref = reference.get("brand_model_median_price", {})
    brand_model_year_ref = reference.get("brand_model_year_median_price", {})
    city_brand_ref = reference.get("city_brand_median_price", {})

    features = features.copy()
    if "normalized_price" in reference:
        import numpy as np
        features["model_support"] = features.brand_model.map(reference["model_support"]).fillna(0)
        features["age_adjusted_price"] = (features.brand_model.map(reference["normalized_price"])
                                           * np.exp(-.085 * features.get("car_age", (CURRENT_YEAR - features.annee).clip(lower=0)))).fillna(global_median)
    features["brand_model_median_price"] = features["brand_model"].map(brand_model_ref).fillna(
        global_median
    )
    features["brand_model_year_median_price"] = [
        brand_model_year_ref.get(f"{row.brand_model}||{int(row.annee)}", fallback)
        for row, fallback in zip(
            features[["brand_model", "annee"]].itertuples(index=False),
            features["brand_model_median_price"],
        )
    ]
    features["city_brand_median_price"] = [
        city_brand_ref.get(f"{row.ville}||{row.marque}", global_median)
        for row in features[["ville", "marque"]].itertuples(index=False)
    ]
    return features


def prepare_inference_frame(records: list[dict], artifact: dict | None = None) -> pd.DataFrame:
    raw = pd.DataFrame(records)
    raw["prix"] = 100_000
    clean = clean_dataset(raw)
    if len(clean) != len(raw):
        raise ValueError("Année ou kilométrage hors plage.")
    return model_features(clean, artifact)


def model_features(clean, artifact):
    if not artifact:
        return clean.reindex(columns=ML_FEATURES)
    if artifact.get("version") == 3:
        clean = enrich(clean)
    return apply_market_reference(clean, artifact)[artifact["features"]]


def predict_prices(records: list[dict], model_path: Path = MODEL_PATH) -> list[float]:
    artifact = load_model(model_path)
    model = artifact["model"] if isinstance(artifact, dict) and "model" in artifact else artifact
    features = prepare_inference_frame(records, artifact if isinstance(artifact, dict) else None)
    return [float(value) for value in model.predict(features)]


def predict_price_ranges(records: list[dict], model_path: Path = MODEL_PATH) -> list[dict]:
    artifact = load_model(model_path)
    model = artifact["model"] if isinstance(artifact, dict) and "model" in artifact else artifact
    features = prepare_inference_frame(records, artifact if isinstance(artifact, dict) else None)
    predictions = [float(value) for value in model.predict(features)]
    if artifact.get("calibration"):
        return [dict(estimated_price=round(p, 2), **confidence(r, artifact, p))
                for r, p in zip(features.itertuples(), predictions)]
    residual_q10 = float(artifact.get("residual_q10", 0)) if isinstance(artifact, dict) else 0.0
    residual_q90 = float(artifact.get("residual_q90", 0)) if isinstance(artifact, dict) else 0.0
    ranges = []
    for prediction in predictions:
        lower = max(0.0, prediction + prediction * residual_q10)
        upper = max(lower, prediction + prediction * residual_q90)
        ranges.append(
            {
                "estimated_low": round(lower, 2),
                "estimated_price": round(prediction, 2),
                "estimated_high": round(upper, 2),
            }
        )
    return ranges


def explain(record, features=None):
    artifact = load_model()
    x = prepare_inference_frame([record], artifact) if features is None else features
    if artifact.get("version") == 3:
        names, row = artifact["model"].contributions(x)
    else:
        pipeline = artifact["model"].regressor_
        prep = pipeline["preprocessor"]
        values = pipeline["model"].booster_.predict(prep.transform(x), pred_contrib=True)
        names = prep.get_feature_names_out()
        row = values.toarray()[0] if hasattr(values, "toarray") else values[0]
    factors = {}
    for name, value in zip(names, row[:-1]):
        field = name.split("__", 1)[1]
        key = next((k for k in sorted(artifact["features"], key=len, reverse=True)
                    if field == k or field.startswith(k + "_")), field)
        factors[key] = factors.get(key, 0.) + float(value)
    return sorted(factors.items(), key=lambda item: abs(item[1]), reverse=True)[:5]
