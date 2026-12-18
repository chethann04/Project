"""Model evaluation metrics and department-wise performance calculation."""

from __future__ import annotations

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def evaluate_predictions(
    y_true: np.ndarray | pd.Series,
    y_pred: np.ndarray,
    departments: pd.Series | List[str] | None = None,
    unit_divisor: float = 1.0,
) -> Dict[str, Any]:
    """Compute regression metrics (MAE, RMSE, R2, bias) and per-department breakdown."""
    yt = np.asarray(y_true, dtype=float) / unit_divisor
    yp = np.asarray(y_pred, dtype=float) / unit_divisor

    mae = float(mean_absolute_error(yt, yp))
    rmse = float(np.sqrt(mean_squared_error(yt, yp)))
    r2 = float(r2_score(yt, yp)) if len(yt) > 1 and np.std(yt) > 1e-9 else 0.0
    mean_error = float(np.mean(yp - yt))

    residuals = yt - yp
    p10 = float(np.percentile(residuals, 10))
    p90 = float(np.percentile(residuals, 90))

    dept_metrics: Dict[str, Dict[str, Any]] = {}
    if departments is not None:
        dept_series = pd.Series(departments).reset_index(drop=True)
        for dept_name in sorted(dept_series.dropna().unique()):
            mask = (dept_series == dept_name).to_numpy()
            if mask.sum() == 0:
                continue
            d_yt = yt[mask]
            d_yp = yp[mask]
            dept_metrics[str(dept_name)] = {
                "count": int(mask.sum()),
                "mae": round(float(mean_absolute_error(d_yt, d_yp)), 3),
                "rmse": round(float(np.sqrt(mean_squared_error(d_yt, d_yp))), 3),
                "r2": round(float(r2_score(d_yt, d_yp)), 3) if len(d_yt) > 1 and np.std(d_yt) > 1e-9 else 0.0,
            }

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "r2": round(r2, 4),
        "mean_error": round(mean_error, 3),
        "residual_p10": round(p10, 3),
        "residual_p90": round(p90, 3),
        "department_metrics": dept_metrics,
        "validation_samples": int(len(yt)),
    }
