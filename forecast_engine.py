import torch
import numpy as np
from transformers import TimesFm2_5ModelForPrediction, TimesFm2_5Config

class TimesFMForecaster:
    def __init__(self, model_id: str = "google/timesfm-2.5-200m-transformers"):
        """
        Initializes Google's TimesFM 2.5 zero-shot time-series forecaster.
        Downloads and caches the model from Hugging Face if not already present.
        """
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Initializing TimesFM Forecaster on device: {self.device}")
        
        # Load the configuration and model
        self.config = TimesFm2_5Config.from_pretrained(model_id)
        self.model = TimesFm2_5ModelForPrediction.from_pretrained(
            model_id, 
            config=self.config
        )
        
        # Set to evaluation mode and move to device
        self.model = self.model.to(self.device).eval()
        print("TimesFM 2.5 Model loaded successfully.")

    def forecast(self, history: np.ndarray, horizon: int = 90, context_len: int = 512) -> dict:
        """
        Generates zero-shot probabilistic forecasts for a given history.
        
        Parameters:
        - history (np.ndarray): 1D array of historical time-series data.
        - horizon (int): Number of time steps to predict in the future (max 128).
        - context_len (int): Historical context window. Will be rounded to nearest multiple of 32.
        
        Returns:
        - dict: Containing median predictions, lower bounds (10th percentile),
                and upper bounds (90th percentile).
        """
        # TimesFM 2.5 has a hardcoded native horizon length of 128 in its projection weights.
        # We slice predictions to the requested horizon.
        horizon_clip = min(max(horizon, 1), 128)
        
        # Round context_len to the nearest multiple of 32 (TimesFM 2.5 patch length)
        patch_len = 32
        context_len = int(((context_len + patch_len - 1) // patch_len) * patch_len)
        
        # Ensure correct type and shape
        history_clean = np.asarray(history, dtype=np.float32)
        
        # Slice or pad the history to context_len
        if len(history_clean) >= context_len:
            history_input = history_clean[-context_len:]
        else:
            # Pad with leading zeros if shorter than context_len
            history_input = np.pad(history_clean, (context_len - len(history_clean), 0), 'edge')
        
        # Convert to tensor and add batch dimension (1, context_len)
        input_tensor = torch.tensor(history_input).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(
                past_values=[input_tensor[0]], 
                forecast_context_len=context_len
            )
            
            # Extract point forecast (mean/median prediction) and slice to requested horizon
            mean_predictions = outputs.mean_predictions[0].cpu().numpy()[:horizon_clip]
            
            # Extract quantiles from full_predictions
            full_predictions = outputs.full_predictions[0].cpu().numpy()[:horizon_clip]
            
            # 10th percentile (Index 1) and 90th percentile (Index 9)
            lower_bound = full_predictions[:, 1]
            upper_bound = full_predictions[:, 9]
            
            # Standard post-processing: enforce non-negativity if input is non-negative
            if np.min(history_clean) >= 0:
                mean_predictions = np.clip(mean_predictions, 0, None)
                lower_bound = np.clip(lower_bound, 0, None)
                upper_bound = np.clip(upper_bound, 0, None)
                
            return {
                'median': mean_predictions.tolist(),
                'lower_10': lower_bound.tolist(),
                'upper_90': upper_bound.tolist(),
                'historical_context': history_input.tolist()
            }

if __name__ == "__main__":
    print("Testing TimesFMForecaster...")
    try:
        forecaster = TimesFMForecaster()
        
        # Generate dummy data
        dummy_history = np.sin(np.linspace(0, 20, 500)) + np.random.normal(0, 0.1, 500)
        
        # Forecast 90 days
        result = forecaster.forecast(dummy_history, horizon=90, context_len=512)
        
        print("\nForecast completed successfully!")
        print("Forecast length:", len(result['median']))
        print("Median predictions (first 5):", result['median'][:5])
        print("Lower 10% bounds (first 5):", result['lower_10'][:5])
        print("Upper 90% bounds (first 5):", result['upper_90'][:5])
    except Exception as e:
        import traceback
        traceback.print_exc()
