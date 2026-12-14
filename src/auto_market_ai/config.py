from __future__ import annotations

from pathlib import Path
import os


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"

RAW_DATA_PATH = DATA_DIR / "avito_voitures_30000.csv"
CLEAN_DATA_PATH = DATA_DIR / "processed" / "avito_voitures_v2.csv"
MODEL_VERSION = os.getenv("AUTO_MARKET_VERSION", "v3")
if MODEL_VERSION not in ("v2", "v3"):
    raise ValueError("Version inconnue")
MODEL_PATH = MODELS_DIR / f"price_model_{MODEL_VERSION}.joblib"
METRICS_PATH = REPORTS_DIR / f"price_model_{MODEL_VERSION}_metrics.json"

CURRENT_YEAR = 2026
