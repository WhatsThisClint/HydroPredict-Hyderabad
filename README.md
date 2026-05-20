# HydroPredict Hyderabad

HydroPredict Hyderabad is a Streamlit dashboard for exploring and forecasting daily hydrology-related time series from six CGWB-style monitoring stations around Hyderabad.

The app combines the included Excel workbook of daily station data from 2022-01-01 through 2025-12-31 with feature engineering, interactive Plotly charts, a TimesFM 2.5 zero-shot forecast, and a short-term ECMWF IFS weather forecast from Open-Meteo.

## What It Does

- Loads six station sheets from `DATA_ Daily_CGWB_Stations_2022-2025.xlsx`.
- Computes net water balance as `rainfall (mm) - evaporation_mm`.
- Computes cumulative net water balance as a simple recharge/deficit proxy.
- Shows a station map, summary metrics, rolling rainfall/evaporation charts, and cumulative storage trend charts.
- Runs Google TimesFM 2.5 forecasts for rainfall, evaporation, net water balance, or temperature series.
- Fetches a live 10-day ECMWF IFS forecast for precipitation and daily min/max temperature at the selected station.

## Important Limits

This is a decision-support and visualization tool, not a full groundwater simulation model. The cumulative net water balance is a proxy based on rainfall minus evaporation; it does not model pumping, soil permeability, land use, runoff, aquifer geometry, or measured water-table depth.

The TimesFM forecast is zero-shot time-series extrapolation. Treat it as a scenario signal that should be validated against domain knowledge and observed hydrological measurements before operational use.

## Run Locally

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On first TimesFM use, the app downloads `google/timesfm-2.5-200m-transformers` from Hugging Face through `transformers`. The map and historical tabs work without loading the model.

## Data

The workbook is included in this repository and contains these sheets:

- `CGWHYD0005`
- `CGWHYD0032`
- `CGWHYD0114`
- `CGWHYD0158`
- `CGWHYD0230`
- `CGWHYD0239`

Each sheet has 1,461 daily records and no missing values in the current checked copy.

## License

MIT. Commercial use is allowed as long as the copyright and license notice are retained.
