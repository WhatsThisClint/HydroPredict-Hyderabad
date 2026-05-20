Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "💧 Launching HydroPredict Hyderabad Dashboard" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Using Google TimesFM 2.5 foundation model for forecasting..." -ForegroundColor Yellow
Write-Host "Launching local Streamlit web server..." -ForegroundColor Yellow
Write-Host ""

# Run Streamlit using python -m to bypass any PATH shell warnings
python -m streamlit run app.py
