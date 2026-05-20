# Troubleshooting

Common issues and fixes for HydroPredict Hyderabad.

## `python` Is Not Found

Install Python and reopen your terminal. On Windows, the `py` launcher often works even when `python` does not:

```powershell
py --version
```

Then create the environment with:

```powershell
py -m venv .venv
```

## PowerShell Blocks Virtual Environment Activation

If this command fails:

```powershell
.\.venv\Scripts\Activate.ps1
```

Run:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then retry activation.

## Dependency Installation Fails

Upgrade packaging tools first:

```powershell
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

If PyTorch installation fails, install the PyTorch build recommended for your operating system and hardware, then rerun:

```powershell
python -m pip install -r requirements.txt
```

## TimesFM Download Is Slow Or Rate Limited

TimesFM weights are downloaded from Hugging Face the first time the model is used. You can keep using the overview, historical, and ECMWF tabs while avoiding the model download.

For higher Hugging Face download limits, set `HF_TOKEN`.

Windows PowerShell:

```powershell
$env:HF_TOKEN="your_hugging_face_token"
python -m streamlit run app.py
```

macOS or Linux:

```bash
export HF_TOKEN="your_hugging_face_token"
python -m streamlit run app.py
```

## ECMWF Forecast Does Not Load

The ECMWF tab needs internet access because it calls Open-Meteo. If it fails:

- Check your internet connection.
- Retry after a minute.
- Confirm that `requests` is installed with `python -m pip install requests`.

The historical dashboard and TimesFM forecast can still work without the live ECMWF request.

## Dataset File Not Found

The Excel file must remain in the repository root:

```text
DATA_ Daily_CGWB_Stations_2022-2025.xlsx
```

If you rename or move it, update `EXCEL_PATH` in `data_loader.py`.

## Port Already In Use

Streamlit defaults to port `8501`. Use a different port:

```powershell
python -m streamlit run app.py --server.port 8502
```

## Run A Quick Health Check

```powershell
python -m py_compile app.py data_loader.py forecast_engine.py
python data_loader.py
python forecast_engine.py
```

Then start the app:

```powershell
python -m streamlit run app.py
```
