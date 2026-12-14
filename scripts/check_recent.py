import pandas as pd
from auto_market_ai.config import CLEAN_DATA_PATH, DATA_DIR
from auto_market_ai.preprocessing.cleaning import clean_dataset
from auto_market_ai.ml.predict import load_model, apply_market_reference
from auto_market_ai.data.schema import ML_FEATURES
from auto_market_ai.ml.train import regression_metrics

data = clean_dataset(pd.read_csv(DATA_DIR / "decembre.csv"))
history = pd.read_csv(CLEAN_DATA_PATH, usecols=["list_id"])
data = data[~data.list_id.isin(history.list_id)]
data = data[(data.marque != "unknown") & (data.modele != "unknown")]
artifact = load_model()
x = apply_market_reference(data.copy(), artifact)
pred = artifact["model"].predict(x[ML_FEATURES])
print(len(data), regression_metrics(data.prix, pred))
data.to_csv(CLEAN_DATA_PATH.with_name("recent.csv"), index=False)
