# Contributing

Thanks for improving HydroPredict Hyderabad.

## Local Setup

```powershell
git clone https://github.com/WhatsThisClint/HydroPredict-Hyderabad.git
cd HydroPredict-Hyderabad
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Before Submitting Changes

Run:

```powershell
python -m py_compile app.py data_loader.py forecast_engine.py
python data_loader.py
```

If your change touches forecasting, also run:

```powershell
python forecast_engine.py
```

## Contribution Guidelines

- Keep hydrology claims precise and avoid overstating model certainty.
- Document any new data fields in `docs/DATA_AND_MODEL_NOTES.md`.
- Keep generated files, local logs, virtual environments, and cache directories out of Git.
- Prefer small, focused changes with clear commit messages.
