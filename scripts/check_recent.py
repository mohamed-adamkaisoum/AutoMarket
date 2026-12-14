"""Evaluate a supplemental CSV and export rows absent from the historical dataset."""
import argparse
from pathlib import Path

import pandas as pd

from auto_market_ai.config import CLEAN_DATA_PATH, DATA_DIR
from auto_market_ai.ml.predict import load_model, model_features
from auto_market_ai.ml.train import regression_metrics
from auto_market_ai.preprocessing.cleaning import clean_dataset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source", nargs="?", type=Path, default=DATA_DIR / "decembre.csv",
        help="Supplemental listings CSV (default: %(default)s)",
    )
    parser.add_argument("--output", type=Path, default=CLEAN_DATA_PATH.with_name("recent.csv"))
    args = parser.parse_args()

    data = clean_dataset(pd.read_csv(args.source))
    history = pd.read_csv(CLEAN_DATA_PATH, usecols=["list_id"])
    data = data[~data.list_id.isin(history.list_id)]
    data = data[(data.marque != "unknown") & (data.modele != "unknown")]
    if len(data) < 2:
        parser.error("At least two eligible listings are required for evaluation.")

    artifact = load_model()
    predictions = artifact["model"].predict(model_features(data, artifact))
    print(len(data), regression_metrics(data.prix, predictions))
    data.to_csv(args.output, index=False)


if __name__ == "__main__":
    main()
