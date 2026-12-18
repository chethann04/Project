"""Model initialization script: generates synthetic dataset and trains initial ML models."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.datasets.synthetic_generator import generate_synthetic_datasets  # noqa: E402
from ml.training.trainer import train_and_persist_models  # noqa: E402


def initialize_models(n_records: int = 1200) -> dict:
    datasets_dir = ROOT / "ml" / "datasets"
    models_dir = ROOT / "ml" / "models"
    adm_df, clean_df = generate_synthetic_datasets(n_admissions=n_records, seed=42, output_dir=datasets_dir)
    result = train_and_persist_models(
        admissions_df=adm_df,
        cleaning_df=clean_df,
        artifacts_dir=models_dir,
        min_records=60,
        is_synthetic=True,
        version_prefix="v1_initial",
    )
    return result


if __name__ == "__main__":
    summary = initialize_models()
    print(json.dumps(summary, indent=2))
