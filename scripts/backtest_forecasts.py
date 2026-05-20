import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data_loader import load_all_stations
from forecast_engine import (
    TimesFMForecaster,
    calculate_metrics,
    persistence_forecast,
    seasonal_climatology_forecast,
)


DEFAULT_VARIABLES = [
    "rainfall (mm)",
    "evaporation_mm",
    "net_water_balance",
    "tmax (C)",
    "tmin (C)",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest HydroPredict forecast strategies on historical station data."
    )
    parser.add_argument("--horizon", type=int, default=30, help="Forecast horizon in days.")
    parser.add_argument(
        "--context-len",
        type=int,
        default=512,
        help="TimesFM historical context length.",
    )
    parser.add_argument(
        "--origins",
        default="2024-12-31,2025-06-30",
        help="Comma-separated cutoff dates. Forecasts start the day after each origin.",
    )
    parser.add_argument(
        "--output",
        default="backtest_metrics.csv",
        help="CSV path for per-station, per-variable metrics.",
    )
    return parser.parse_args()


def clip_if_nonnegative(prediction: np.ndarray, history: np.ndarray) -> np.ndarray:
    if np.nanmin(history) >= 0:
        return np.clip(prediction, 0, None)
    return prediction


def metric_row(station: str, variable: str, origin, method: str, actual, predicted) -> dict:
    metrics = calculate_metrics(actual, predicted)
    return {
        "station": station,
        "variable": variable,
        "origin": pd.Timestamp(origin).date().isoformat(),
        "method": method,
        **metrics,
    }


def main() -> None:
    args = parse_args()
    origins = pd.to_datetime([item.strip() for item in args.origins.split(",") if item.strip()])
    all_data = load_all_stations()
    forecaster = TimesFMForecaster()

    rows = []
    for station, df in all_data.items():
        df = df.sort_values("date").reset_index(drop=True)
        for variable in DEFAULT_VARIABLES:
            for origin in origins:
                train = df[df["date"] <= origin]
                test = df[
                    (df["date"] > origin)
                    & (df["date"] <= origin + pd.Timedelta(days=args.horizon))
                ]
                if len(test) != args.horizon:
                    continue

                history = train[variable].to_numpy(dtype=float)
                actual = test[variable].to_numpy(dtype=float)
                forecast_dates = test["date"]

                timesfm = np.asarray(
                    forecaster.forecast(history, horizon=args.horizon, context_len=args.context_len)["median"],
                    dtype=float,
                )
                seasonal = seasonal_climatology_forecast(history, train["date"], forecast_dates)
                persistence = persistence_forecast(history, args.horizon)
                ensemble = np.asarray(
                    forecaster.forecast_with_validation(
                        history=history,
                        history_dates=train["date"],
                        horizon=args.horizon,
                        context_len=args.context_len,
                        strategy="ensemble",
                    )["median"],
                    dtype=float,
                )

                for method, prediction in {
                    "timesfm": timesfm,
                    "seasonal": seasonal,
                    "persistence": persistence,
                    "validation_weighted_ensemble": ensemble,
                }.items():
                    prediction = clip_if_nonnegative(prediction, history)
                    rows.append(metric_row(station, variable, origin, method, actual, prediction))

    metrics = pd.DataFrame(rows)
    output_path = Path(args.output)
    metrics.to_csv(output_path, index=False)

    summary = (
        metrics.groupby(["variable", "method"])[
            ["mae", "rmse", "bias", "sum_abs_error"]
        ]
        .mean()
        .round(3)
    )
    print(summary.to_string())
    print(f"\nWrote {len(metrics)} metric rows to {output_path}")


if __name__ == "__main__":
    main()
