# Data And Model Notes

This document explains the dataset columns, engineered features, and modeling assumptions used by HydroPredict Hyderabad.

## Source Workbook

The app reads:

```text
DATA_ Daily_CGWB_Stations_2022-2025.xlsx
```

The workbook is expected to contain one sheet per station. The current repository copy contains:

| Sheet | Display Name |
| --- | --- |
| `CGWHYD0005` | Hyderabad East |
| `CGWHYD0032` | Secunderabad / Central |
| `CGWHYD0114` | Hyderabad Outskirts NE |
| `CGWHYD0158` | Hyderabad East Rural |
| `CGWHYD0230` | Hyderabad North |
| `CGWHYD0239` | Hyderabad NW Rural |

## Required Columns

Each station sheet should include these columns:

| Column | Meaning |
| --- | --- |
| `date` | Daily timestamp. |
| `evaporation_mm` | Daily evaporation estimate in millimeters. |
| `rainfall (mm)` | Daily rainfall in millimeters. |
| `tmax (C)` | Daily maximum temperature in degrees Celsius. |
| `tmin (C)` | Daily minimum temperature in degrees Celsius. |
| `id` | Station identifier. |
| `latitude` | Station latitude. |
| `longitude` | Station longitude. |

## Engineered Features

`data_loader.py` adds these fields:

| Field | Formula | Purpose |
| --- | --- | --- |
| `net_water_balance` | `rainfall (mm) - evaporation_mm` | Simple daily surplus/deficit signal. |
| `cumulative_net_water_balance` | Cumulative sum of `net_water_balance` | Long-run recharge/deficit proxy. |
| `rainfall_rolling_30` | 30-day rolling sum of `rainfall (mm)` | Monsoon intensity context. |
| `temp_range` | `tmax (C) - tmin (C)` | Daily temperature spread. |

## TimesFM Forecasting

The dashboard uses:

```text
google/timesfm-2.5-200m-transformers
```

The model is loaded through Hugging Face `transformers` only when the user clicks **Run TimesFM Forecast**. Forecast output includes:

- Median forecast.
- Lower bound using the 10th percentile.
- Upper bound using the 90th percentile.
- Historical context window used by the model.

TimesFM is used zero-shot, meaning the app does not fine-tune the model on this dataset.

## Forecast Strategies

The forecast tab supports several strategies:

| Strategy | Meaning |
| --- | --- |
| `timesfm` | Raw TimesFM 2.5 median forecast. |
| `seasonal` | Day-of-year historical average using nearby calendar dates. |
| `persistence` | Repeats the most recent observed value. |
| `auto_mae` | Chooses the raw candidate with the best recent validation MAE. |
| `validation_weighted_ensemble` | Blends TimesFM, seasonal, and persistence using inverse validation MAE, with recent bias correction. |

The validation table in the app is there because no single strategy is best for every variable. TimesFM can capture daily shape well, while seasonal or ensemble methods can be more stable for cumulative rainfall or water-balance totals.

## ECMWF Weather Forecast

The weather tab queries Open-Meteo for the ECMWF IFS 0.25 degree model. It fetches:

- Daily precipitation sum.
- Daily maximum temperature.
- Daily minimum temperature.

This short-term weather forecast is contextual. It is not a direct groundwater or aquifer forecast.

## Interpretation Limits

The app uses rainfall minus evaporation as a lightweight hydrological proxy. That proxy is useful for visual exploration, but it does not include:

- Groundwater extraction or pumping.
- Measured borewell depth.
- Aquifer storage coefficients.
- Soil permeability.
- Runoff and drainage.
- Urban impervious-surface effects.
- Land-use change.
- Irrigation return flow.

Use the dashboard to explore patterns and build intuition. Do not treat it as a calibrated hydrogeological model without additional validation.
