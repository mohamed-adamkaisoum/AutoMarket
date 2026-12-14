"""Run with PYTHONPATH=src. Test data is used only after model selection."""
import json
import os
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import optuna
from sklearn.model_selection import KFold
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor
from xgboost import XGBRegressor

from auto_market_ai.config import CLEAN_DATA_PATH, MODELS_DIR, REPORTS_DIR
from auto_market_ai.ml.train import (build_preprocessor, build_market_reference,
                                     regression_metrics, segment_metrics)
from auto_market_ai.ml.predict import apply_market_reference
from auto_market_ai.ml.v3 import FEATURES, RoutedModel, enrich, group, confidence


def create(family, t):
    depth = t.suggest_int("depth", 6, 9)
    common = dict(n_estimators=t.suggest_int("trees", 320, 720, step=100),
                  learning_rate=t.suggest_float("lr", .035, .12, log=True),
                  random_state=42, max_depth=depth)
    penalty = t.suggest_float("penalty", .5, 8., log=True)
    robust = t.suggest_categorical("robust", [True, False])
    if family == "catboost":
        return CatBoostRegressor(**common, loss_function="MAE" if robust else "RMSE", l2_leaf_reg=penalty, thread_count=3,
                                 verbose=False, allow_writing_files=False)
    if family == "xgboost":
        return XGBRegressor(**common, objective="reg:absoluteerror" if robust else "reg:squarederror", reg_lambda=penalty, tree_method="hist", n_jobs=3,
                            min_child_weight=t.suggest_int("min_child", 1, 10), colsample_bytree=.85)
    return LGBMRegressor(**common, objective="mae" if robust else "regression", reg_lambda=penalty, verbosity=-1, n_jobs=3,
                         num_leaves=t.suggest_int("leaves", 20, 60),
                         min_child_samples=t.suggest_int("min_child", 6, 30))


def metrics(frame, pred):
    err = np.abs(pred / frame.prix.to_numpy() - 1)
    return dict(regression_metrics(frame.prix, pred), rows=len(pred),
                median_ape=float(np.median(err)), within_10=float(np.mean(err <= .10)))


def assess(frame, artifact, original, baseline):
    pred = artifact["model"].predict(frame)
    low_high = [confidence(r, artifact, p) for r,p in zip(frame.itertuples(), pred)]
    covered = [b["estimated_low"] <= price <= b["estimated_high"]
               for b,price in zip(low_high, frame.prix)]
    old = baseline["model"].predict(apply_market_reference(original.copy(), baseline)[baseline["features"]])
    result = dict(v2=metrics(frame, old), v3=metrics(frame,pred), coverage=float(np.mean(covered)))
    for label, mask in [("premium", frame.premium_brand == 1), ("standard", frame.premium_brand == 0)]:
        if mask.sum() >= 2:
            result[label] = dict(v2=metrics(frame[mask],old[mask]), v3=metrics(frame[mask],pred[mask]))
    for level in ("faible","modérée","élevée"):
        mask = np.array([b["confidence"] == level for b in low_high])
        if mask.sum() >= 2:
            result[level] = metrics(frame[mask],pred[mask])
    return result


def main():
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    raw = pd.read_csv(CLEAN_DATA_PATH)
    raw["date"] = pd.to_datetime(raw.date_publication, utc=True, errors="raise")
    raw = raw.sort_values("date").reset_index(drop=True)
    assert raw.list_id.is_unique
    start, calibration, end = raw.date.quantile([.70, .80, .85])
    data = enrich(raw)
    train = data[data.date < start]
    ref = dict(market_reference=build_market_reference(train))
    xtrain = pd.concat([apply_market_reference(train.iloc[b].copy(),
            dict(market_reference=build_market_reference(train.iloc[a])))
            for a,b in KFold(5, shuffle=True, random_state=42).split(train)]).sort_index()
    valid = apply_market_reference(data[(data.date >= start) & (data.date < calibration)], ref)
    cal = apply_market_reference(data[(data.date >= calibration) & (data.date < end)], ref)
    test = apply_market_reference(data[data.date >= end], ref)
    prep = build_preprocessor()
    prep.transformers[0] = (*prep.transformers[0][:2], [*prep.transformers[0][2], "engine_family"])
    prep.transformers[1] = (*prep.transformers[1][:2], [*prep.transformers[1][2], "engine_litres", "horsepower", "age_adjusted_price", "model_support"])
    x = prep.fit_transform(xtrain[FEATURES])
    y = np.log1p(train.prix.to_numpy())
    val = prep.transform(valid[FEATURES])
    print("split",len(train),len(valid),len(cal),len(test), "matrix",x.shape,flush=True)
    candidates = {}
    fitted = {}
    for family in ["lightgbm","xgboost","catboost"]:
        study = optuna.create_study(direction="minimize",
                sampler=optuna.samplers.TPESampler(seed=42, n_startup_trials=3))
        def objective(t):
            model = create(family,t)
            model.fit(x,y)
            score = mean_absolute_error(valid.prix, np.expm1(model.predict(val)))
            if not fitted.get(family) or score < fitted[family][0]:
                fitted[family] = (score, model)
            print(family,t.number,round(score),flush=True)
            return score
        study.optimize(objective, n_trials=int(os.getenv("TRIALS","6")))
        candidates[family] = dict(mae=study.best_value, params=study.best_params,
            trials=[dict(mae=t.value,params=t.params) for t in study.trials])
        (REPORTS_DIR / "v3_trials.json").write_text(json.dumps(candidates,indent=2))
    winner = min(fitted,key=lambda k:fitted[k][0])
    general = fitted[winner][1]
    premium = train.premium_brand.to_numpy()==1
    pm = valid.premium_brand.to_numpy()==1
    expert = clone(general).fit(x[premium],y[premium])
    base_pred = np.expm1(general.predict(val))
    base = mean_absolute_error(valid.prix[pm],base_pred[pm])
    expert_pred = np.expm1(expert.predict(val[pm]))
    specialist = mean_absolute_error(valid.prix[pm],expert_pred)
    use = bool(specialist < base)
    # Refit selected estimators on training + tuning rows, leaving calibration untouched.
    train = data[data.date < calibration]
    ref = dict(market_reference=build_market_reference(train))
    xtrain = pd.concat([apply_market_reference(train.iloc[b].copy(),
            dict(market_reference=build_market_reference(train.iloc[a])))
            for a,b in KFold(5, shuffle=True, random_state=42).split(train)]).sort_index()
    x = prep.fit_transform(xtrain[FEATURES])
    y = np.log1p(train.prix.to_numpy())
    premium = train.premium_brand.to_numpy()==1
    general = clone(general).fit(x,y)
    expert = clone(general).fit(x[premium],y[premium]) if use else None
    cal = apply_market_reference(cal,ref)
    test = apply_market_reference(test,ref)
    model = RoutedModel(prep,general,expert)
    counts = train.groupby(["brand_model","annee"]).size().to_dict()
    pred = model.predict(cal)
    res = cal.prix.to_numpy()/pred-1
    groups = np.array([group(r,counts)[0] for r in cal.itertuples()])
    buckets = {}
    for kind in ("standard","premium"):
        for freq in ("rare","common"):
            key = kind+"_"+freq
            mask = groups==key
            if mask.sum()<40:
                mask = np.array([k.startswith(kind) for k in groups])
            lo,hi = np.quantile(res[mask],[.1,.9])
            buckets[key] = dict(lo=float(min(0,lo)),hi=float(max(0,hi)),n=int(mask.sum()),
                                within_10=float((abs(pred[mask]/cal.prix.to_numpy()[mask]-1)<=.10).mean()))
    artifact = dict(ref,model=model,features=FEATURES,model_name=winner,counts=counts,
                    calibration=buckets,version=3)
    baseline = joblib.load(MODELS_DIR / "price_model_v2.joblib")
    report = dict(best_model=winner,candidates=candidates,calibration=buckets,
                  premium_validation=dict(general=base,specialist=specialist,used=use),
                  validation_start=str(start),calibration_start=str(calibration),test_start=str(end),
                  historical=assess(test,artifact,raw.loc[test.index],baseline))
    report["best_metrics"] = dict(report["historical"]["v3"], train_rows=len(train),
           validation_rows=len(valid), calibration_rows=len(cal), test_rows=len(test),
           coverage=report["historical"]["coverage"], segments=segment_metrics(test.prix,model.predict(test)))
    joblib.dump(artifact, MODELS_DIR / "price_model_v3.joblib")
    (REPORTS_DIR / "price_model_v3_metrics.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(winner,report["premium_validation"],report["historical"],flush=True)


if __name__ == "__main__":
    main()
