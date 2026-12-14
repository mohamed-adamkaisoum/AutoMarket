"""Freeze a dated holdout of verified ads. Do not tune on this sample."""
from datetime import datetime, timezone
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from publish_catalog import build
from refresh_catalog import observations
from scripts.train_v3 import assess
from auto_market_ai.config import CLEAN_DATA_PATH, MODELS_DIR, REPORTS_DIR
from auto_market_ai.ml.predict import apply_market_reference
from auto_market_ai.ml.v3 import enrich


def main():
    now = datetime.now(timezone.utc)
    events = list(observations())
    rows, _ = build(events, [], now)
    df = pd.DataFrame(rows)
    original = pd.read_csv(CLEAN_DATA_PATH, usecols=["list_id", "id", "date_publication"])
    dates = pd.to_datetime(df.date_publication, utc=True, errors="coerce")
    mask = (~df.list_id.isin(original.list_id) &
            ~df.id.astype(str).isin(original.id.astype(str)) &
            dates.between(now - pd.Timedelta(days=30), now))
    recent = df[mask].copy()
    assert len(recent) > 1 and recent.list_id.is_unique
    recent.to_json(CLEAN_DATA_PATH.with_name("holdout_v3.json"), orient="records", force_ascii=False)
    v3 = joblib.load(MODELS_DIR / "price_model_v3.joblib")
    v2 = joblib.load(MODELS_DIR / "price_model_v2.joblib")
    x = apply_market_reference(enrich(recent),v3)
    report = assess(x,v3,recent,v2)
    old = v2["model"].predict(apply_market_reference(recent.copy(),v2)[v2["features"]])
    new = v3["model"].predict(x)
    delta = abs(recent.prix.to_numpy()-old) - abs(recent.prix.to_numpy()-new)
    draws = np.random.default_rng(42).choice(delta,size=(2000,len(delta)),replace=True)
    report["mae_improvement_ci95"] = np.quantile(draws.mean(axis=1), [.025,.975]).tolist()
    report.update(as_of=now.isoformat(), first=str(dates[mask].min()), last=str(dates[mask].max()),
                  excluded=len(df)-len(recent))
    (REPORTS_DIR / "v3_recent.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report)


if __name__ == "__main__":
    main()
