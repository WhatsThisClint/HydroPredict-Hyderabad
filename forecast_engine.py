import numpy as np
import pandas as pd
import torch
from transformers import TimesFm2_5Config, TimesFm2_5ModelForPrediction


def calculate_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    """Return compact point-forecast metrics for one validation window."""
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    error = predicted - actual
    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "bias": float(np.mean(error)),
        "sum_actual": float(np.sum(actual)),
        "sum_pred": float(np.sum(predicted)),
        "sum_abs_error": float(abs(np.sum(predicted) - np.sum(actual))),
    }


def persistence_forecast(history: np.ndarray, horizon: int) -> np.ndarray:
    """Repeat the most recent observation."""
    history = np.asarray(history, dtype=float)
    return np.repeat(float(history[-1]), horizon)


def seasonal_climatology_forecast(
    history: np.ndarray,
    history_dates,
    forecast_dates,
    window_days: int = 7,
) -> np.ndarray:
    """
    Forecast from historical day-of-year averages.

    A small +/- day window is used because the dataset has only a few years of
    observations, and daily rainfall is sparse/noisy.
    """
    history = np.asarray(history, dtype=float)
    history_dates = pd.to_datetime(pd.Series(history_dates)).reset_index(drop=True)
    forecast_dates = pd.to_datetime(pd.Series(forecast_dates)).reset_index(drop=True)

    if len(history) != len(history_dates):
        raise ValueError("history and history_dates must have the same length")

    frame = pd.DataFrame({"date": history_dates, "value": history}).dropna()
    frame["doy"] = frame["date"].dt.dayofyear.clip(upper=365)

    predictions = []
    for date in forecast_dates:
        day_of_year = min(date.dayofyear, 365)
        candidates = frame[(frame["doy"] - day_of_year).abs() <= window_days]["value"]
        if candidates.empty:
            candidates = frame["value"]
        predictions.append(float(candidates.mean()))

    return np.asarray(predictions, dtype=float)


class TimesFMForecaster:
    def __init__(self, model_id: str = "google/timesfm-2.5-200m-transformers"):
        """
        Initializes Google's TimesFM 2.5 zero-shot time-series forecaster.
        Downloads and caches the model from Hugging Face if not already present.
        """
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Initializing TimesFM Forecaster on device: {self.device}")

        self.config = TimesFm2_5Config.from_pretrained(model_id)
        self.model = TimesFm2_5ModelForPrediction.from_pretrained(
            model_id,
            config=self.config,
        )

        self.model = self.model.to(self.device).eval()
        print("TimesFM 2.5 Model loaded successfully.")

    @staticmethod
    def _round_context_len(context_len: int) -> int:
        patch_len = 32
        return int(((context_len + patch_len - 1) // patch_len) * patch_len)

    @staticmethod
    def _clip_if_nonnegative(predictions: np.ndarray, history: np.ndarray) -> np.ndarray:
        if np.nanmin(history) >= 0:
            return np.clip(predictions, 0, None)
        return predictions

    @staticmethod
    def _future_dates(history_dates, horizon: int) -> pd.Series:
        history_dates = pd.to_datetime(pd.Series(history_dates)).reset_index(drop=True)
        last_date = history_dates.iloc[-1]
        return pd.date_range(last_date + pd.Timedelta(days=1), periods=horizon, freq="D")

    @staticmethod
    def _empirical_interval(
        point_forecast: np.ndarray,
        validation_actual: np.ndarray,
        validation_predicted: np.ndarray,
        history: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        residuals = np.asarray(validation_actual, dtype=float) - np.asarray(validation_predicted, dtype=float)
        if len(residuals) == 0:
            lower = point_forecast.copy()
            upper = point_forecast.copy()
        else:
            lower = point_forecast + np.quantile(residuals, 0.10)
            upper = point_forecast + np.quantile(residuals, 0.90)

        raw_lower = lower.copy()
        raw_upper = upper.copy()
        lower = np.minimum(raw_lower, raw_upper)
        upper = np.maximum(raw_lower, raw_upper)
        lower = TimesFMForecaster._clip_if_nonnegative(lower, history)
        upper = TimesFMForecaster._clip_if_nonnegative(upper, history)
        return lower, upper

    def forecast(self, history: np.ndarray, horizon: int = 90, context_len: int = 512) -> dict:
        """
        Generates zero-shot probabilistic forecasts for a single historical series.

        Parameters:
        - history: 1D array of historical time-series data.
        - horizon: Number of time steps to predict in the future. TimesFM 2.5
          natively returns up to 128 steps; this app caps the UI at 120.
        - context_len: Historical context window, rounded to a multiple of 32.
        """
        horizon_clip = min(max(horizon, 1), 128)
        context_len = self._round_context_len(context_len)
        history_clean = np.asarray(history, dtype=np.float32)

        if len(history_clean) >= context_len:
            history_input = history_clean[-context_len:]
        else:
            history_input = np.pad(history_clean, (context_len - len(history_clean), 0), "edge")

        input_tensor = torch.tensor(history_input).unsqueeze(0).to(self.device)

        with torch.no_grad():
            outputs = self.model(
                past_values=[input_tensor[0]],
                forecast_context_len=context_len,
            )

            mean_predictions = outputs.mean_predictions[0].cpu().numpy()[:horizon_clip]
            full_predictions = outputs.full_predictions[0].cpu().numpy()[:horizon_clip]

            lower_bound = full_predictions[:, 1]
            upper_bound = full_predictions[:, 9]

            mean_predictions = self._clip_if_nonnegative(mean_predictions, history_clean)
            lower_bound = self._clip_if_nonnegative(lower_bound, history_clean)
            upper_bound = self._clip_if_nonnegative(upper_bound, history_clean)

            return {
                "median": mean_predictions.tolist(),
                "lower_10": lower_bound.tolist(),
                "upper_90": upper_bound.tolist(),
                "historical_context": history_input.tolist(),
                "method": "timesfm",
            }

    def _candidate_forecasts(
        self,
        history: np.ndarray,
        history_dates,
        horizon: int,
        context_len: int,
    ) -> dict:
        history = np.asarray(history, dtype=float)
        forecast_dates = self._future_dates(history_dates, horizon)
        timesfm_result = self.forecast(history, horizon=horizon, context_len=context_len)

        candidates = {
            "timesfm": np.asarray(timesfm_result["median"], dtype=float),
            "seasonal": seasonal_climatology_forecast(history, history_dates, forecast_dates),
            "persistence": persistence_forecast(history, horizon),
        }
        return {
            name: self._clip_if_nonnegative(prediction, history)
            for name, prediction in candidates.items()
        }

    def forecast_with_validation(
        self,
        history: np.ndarray,
        history_dates,
        horizon: int = 90,
        context_len: int = 512,
        strategy: str = "ensemble",
        validation_horizon: int = 30,
    ) -> dict:
        """
        Forecast future values and score candidate methods on a recent holdout.

        Strategies:
        - timesfm: raw TimesFM 2.5 forecast.
        - seasonal: day-of-year climatology baseline.
        - persistence: repeats the latest observed value.
        - auto_mae: raw candidate with the lowest recent validation MAE.
        - ensemble: inverse-validation-MAE weighted blend with recent bias correction.
        """
        history = np.asarray(history, dtype=float)
        history_dates = pd.to_datetime(pd.Series(history_dates)).reset_index(drop=True)
        horizon = min(max(int(horizon), 1), 128)
        context_len = self._round_context_len(context_len)

        validation_horizon = min(int(validation_horizon), horizon, max(len(history) // 5, 7))
        if len(history) <= validation_horizon + 2:
            validation_horizon = min(max(len(history) // 4, 1), horizon)

        validation_history = history[:-validation_horizon]
        validation_history_dates = history_dates.iloc[:-validation_horizon]
        validation_actual = history[-validation_horizon:]

        validation_candidates = self._candidate_forecasts(
            validation_history,
            validation_history_dates,
            validation_horizon,
            context_len,
        )
        future_candidates = self._candidate_forecasts(history, history_dates, horizon, context_len)

        validation_metrics = []
        metrics_by_method = {}
        for method, prediction in validation_candidates.items():
            method_metrics = calculate_metrics(validation_actual, prediction)
            metrics_by_method[method] = method_metrics
            validation_metrics.append({"method": method, **method_metrics})

        best_method = min(metrics_by_method, key=lambda item: metrics_by_method[item]["mae"])
        epsilon = 1e-6
        weights = {
            method: 1.0 / (metrics_by_method[method]["mae"] + epsilon)
            for method in future_candidates
        }
        weight_total = sum(weights.values())
        normalized_weights = {
            method: weight / weight_total
            for method, weight in weights.items()
        }

        corrected_future_candidates = {
            method: self._clip_if_nonnegative(
                prediction - metrics_by_method[method]["bias"],
                history,
            )
            for method, prediction in future_candidates.items()
        }
        ensemble_prediction = sum(
            corrected_future_candidates[method] * normalized_weights[method]
            for method in corrected_future_candidates
        )
        ensemble_validation_prediction = sum(
            validation_candidates[method] * normalized_weights[method]
            for method in validation_candidates
        )

        if strategy == "seasonal":
            selected_method = "seasonal"
            point_forecast = future_candidates["seasonal"]
            interval_basis = validation_candidates["seasonal"]
        elif strategy == "persistence":
            selected_method = "persistence"
            point_forecast = future_candidates["persistence"]
            interval_basis = validation_candidates["persistence"]
        elif strategy == "auto_mae":
            selected_method = best_method
            point_forecast = future_candidates[best_method]
            interval_basis = validation_candidates[best_method]
        elif strategy == "ensemble":
            selected_method = "validation_weighted_ensemble"
            point_forecast = self._clip_if_nonnegative(ensemble_prediction, history)
            interval_basis = ensemble_validation_prediction
        else:
            selected_method = "timesfm"
            point_forecast = future_candidates["timesfm"]
            interval_basis = validation_candidates["timesfm"]

        if selected_method == "timesfm":
            timesfm_result = self.forecast(history, horizon=horizon, context_len=context_len)
            lower = np.asarray(timesfm_result["lower_10"], dtype=float)
            upper = np.asarray(timesfm_result["upper_90"], dtype=float)
        else:
            lower, upper = self._empirical_interval(
                point_forecast,
                validation_actual,
                interval_basis,
                history,
            )

        history_context = history[-context_len:] if len(history) >= context_len else np.pad(
            history,
            (context_len - len(history), 0),
            "edge",
        )

        return {
            "median": point_forecast.tolist(),
            "lower_10": lower.tolist(),
            "upper_90": upper.tolist(),
            "historical_context": history_context.tolist(),
            "method": selected_method,
            "best_recent_method": best_method,
            "validation_horizon": validation_horizon,
            "validation_metrics": validation_metrics,
            "ensemble_weights": normalized_weights,
        }


if __name__ == "__main__":
    print("Testing TimesFMForecaster...")
    try:
        forecaster = TimesFMForecaster()

        dummy_dates = pd.date_range("2024-01-01", periods=500, freq="D")
        dummy_history = np.sin(np.linspace(0, 20, 500)) + np.random.normal(0, 0.1, 500)

        result = forecaster.forecast_with_validation(
            dummy_history,
            dummy_dates,
            horizon=30,
            context_len=512,
            strategy="ensemble",
        )

        print("\nForecast completed successfully!")
        print("Forecast length:", len(result["median"]))
        print("Method:", result["method"])
        print("Best recent method:", result["best_recent_method"])
        print("Median predictions (first 5):", result["median"][:5])
        print("Validation metrics:", result["validation_metrics"])
    except Exception:
        import traceback

        traceback.print_exc()
