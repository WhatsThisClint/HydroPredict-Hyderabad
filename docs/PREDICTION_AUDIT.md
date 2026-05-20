# Prediction Audit

This document explains what the forecasting code is doing, what was improved, and how to interpret the predictions.

## What Was Happening Before

The original dashboard used TimesFM 2.5 as a direct zero-shot forecaster:

1. User selects one station and one variable.
2. The app extracts only that single historical series.
3. TimesFM receives the selected series as a univariate input.
4. The app plots the median forecast plus TimesFM's 10th and 90th percentile outputs.

That means the rainfall forecast used only historical rainfall. The net-water-balance forecast used only historical net water balance. The model did not jointly use rainfall, evaporation, temperature, location, or live ECMWF data as multivariate inputs.

This is useful, but it can be misleading if the forecast is shown without a recent validation check.

## What Was Improved

The forecast tab now compares multiple candidates before showing the future forecast:

- `timesfm`: Google TimesFM 2.5 zero-shot forecast.
- `seasonal`: day-of-year climatology baseline using nearby historical dates.
- `persistence`: repeats the latest observed value.
- `validation_weighted_ensemble`: blends the candidates using inverse recent validation MAE and applies recent bias correction.
- `auto_mae`: selects the raw candidate with the best recent validation MAE.

The app now displays:

- Forecast method used.
- Best method on the recent holdout window.
- Validation window size.
- Ensemble weights.
- Recent backtest metrics: MAE, RMSE, bias, actual horizon sum, predicted horizon sum, and horizon sum error.

This helps users see when TimesFM is genuinely helping and when a simpler baseline is safer.

## Backtest Findings

A 30-day backtest was run across all six stations, five variables, and two cutoff dates: `2024-12-31` and `2025-06-30`.

Key findings:

- TimesFM generally improved daily MAE for `net_water_balance`, `rainfall (mm)`, and `tmax (C)`.
- TimesFM often underpredicted cumulative rainfall and net-water-balance totals in the sampled windows.
- `tmin (C)` was often competitive with or better served by seasonal climatology.
- For hydrological planning, daily MAE is not enough; the horizon-total error matters because water balance is cumulative.
- The validation-weighted ensemble reduced the rainfall and net-water-balance horizon-total error compared with raw TimesFM in the sampled windows, while still keeping TimesFM in the mix when it validated well.

Example aggregate result from the audit:

| Variable | Raw TimesFM MAE | Ensemble MAE | Raw TimesFM Horizon Sum Error | Ensemble Horizon Sum Error |
| --- | ---: | ---: | ---: | ---: |
| `rainfall (mm)` | 4.188 | 4.771 | 114.878 | 49.946 |
| `net_water_balance` | 4.399 | 4.860 | 118.534 | 55.753 |
| `tmax (C)` | 1.338 | 1.945 | 13.154 | 42.745 |
| `tmin (C)` | 1.599 | 1.047 | 42.575 | 16.214 |

Interpretation: raw TimesFM can be best for daily shape, especially max temperature and net balance, while the ensemble can better control cumulative water-volume error for rainfall and net balance. The app exposes both so users can choose the strategy that matches their planning goal.

## How To Run The Backtest

```powershell
python scripts\backtest_forecasts.py
```

Custom horizon and cutoff dates:

```powershell
python scripts\backtest_forecasts.py --horizon 30 --origins 2024-12-31,2025-06-30 --output backtest_metrics.csv
```

The script writes per-station metrics to CSV and prints an aggregate summary.

## What Would Make Predictions Better Next

The current improvements are model-selection and calibration improvements. The next bigger step would be better data and a more hydrologically complete target:

- Add measured groundwater level or borewell depth observations.
- Add pumping/extraction estimates.
- Add soil, land-use, runoff, and impervious-surface features.
- Forecast weekly or monthly aggregates for rainfall and recharge, because daily rainfall is noisy and sparse.
- Use live weather forecasts as exogenous features in a model designed for multivariate inputs.
- Validate on more historical years if available.

Without measured groundwater levels, the app should still call its output a water-balance proxy, not a direct groundwater-level forecast.
