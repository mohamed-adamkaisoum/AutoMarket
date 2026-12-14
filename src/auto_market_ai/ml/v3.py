"""Shared feature extraction, routing and uncertainty for V3."""
import re

import numpy as np
import pandas as pd

from auto_market_ai.data.schema import ML_FEATURES
from auto_market_ai.preprocessing.cleaning import strip_accents

FEATURES = ML_FEATURES + ["engine_family", "engine_litres", "horsepower", "age_adjusted_price", "model_support"]
TRIM = re.compile(r"\b(amg[\s-]*line|m[\s-]*(?:sport|pack)|s[\s-]*line|r[\s-]*line|gt[\s-]*line|st[\s-]*line|black edition|x[\s-]*line|allure|intens|initiale paris|prestige|stepway|techno|titanium|highline|comfortline|avantgarde|business|summum|autobiography|hse|exclusive|active|style|sportline|fr)\b")
ENGINE = re.compile(r"\b(blue\s*hdi|dci|tdi|tsi|tfsi|hdi|tce|crdi|d-?4d|cd[i]|puretech|ecoboost|multijet|jtd|phev|mhev|hev|e-tech|skyactiv|v[68])\b")
SIZE = re.compile(r"\b([1-6][.,]\d|0[.,][89])\s*(?:l(?:itres?)?|bluehdi|tdi|tsi|tfsi|dci|hdi|tce|crdi|diesel|essence|turbo|v[68]|puretech)\b")
HP = re.compile(r"\b([1-9]\d{1,2})\s*(?:ch|hp|bhp|chevaux)\b")


def specs(title, trim):
    text = strip_accents(title)
    t, engine, size, hp = (pattern.search(text) for pattern in (TRIM, ENGINE, SIZE, HP))
    return (re.sub(r"[\s-]+", "", t[1]) if t else trim,
            engine[1].replace(" ", "") if engine else "unknown",
            float(size[1].replace(",", ".")) if size else -1.,
            int(hp[1]) if hp and int(hp[1]) >= 40 else -1)


def enrich(df):
    result = df.copy()
    titles = result.get("titre", pd.Series("", index=result.index)).fillna("")
    result[["trim_level", "engine_family", "engine_litres", "horsepower"]] = [
        specs(title, trim) for title, trim in zip(titles, result.trim_level)]
    return result


class RoutedModel:
    def __init__(self, prep, model, specialist=None):
        self.prep = prep
        self.general = model
        self.specialist = specialist

    def predict(self, frame):
        x = self.prep.transform(frame[self.prep.feature_names_in_])
        preds = self.general.predict(x)
        premium = frame.premium_brand.to_numpy() == 1
        if self.specialist is not None and premium.any():
            preds[premium] = self.specialist.predict(x[premium])
        return np.maximum(1, np.expm1(preds))

    def contributions(self, frame):
        model = self.specialist if self.specialist is not None and frame.premium_brand.iloc[0] else self.general
        x = self.prep.transform(frame[self.prep.feature_names_in_])
        if hasattr(model, "booster_"):
            vals = model.booster_.predict(x, pred_contrib=True)
            vals = vals.toarray() if hasattr(vals, "toarray") else vals
        elif hasattr(model, "get_booster"):
            from xgboost import DMatrix
            vals = model.get_booster().predict(DMatrix(x), pred_contribs=True)
        else:
            from catboost import Pool
            vals = model.get_feature_importance(Pool(x), type="ShapValues")
        return self.prep.get_feature_names_out(), vals[0]


def group(row, counts):
    n = counts.get((row.brand_model, int(row.annee)), 0)
    return ("premium" if row.premium_brand else "standard") + ("_common" if n >= 5 else "_rare"), n


def confidence(row, artifact, prediction):
    key, n = group(row, artifact["counts"])
    stats = artifact["calibration"][key]
    level = "faible"
    if n >= 5 and stats["n"] >= 60 and stats["within_10"] >= .50:
        level = "élevée" if n >= 20 and stats["within_10"] >= .70 else "modérée"
    if row.carburant == "unknown" or row.boite_vitesses == "unknown":
        level = "faible"
    return dict(confidence=level, support=n, calibration_size=stats["n"],
                group_accuracy=stats["within_10"],
                estimated_low=round(prediction*(1+stats["lo"]), 2),
                estimated_high=round(prediction*(1+stats["hi"]), 2))
