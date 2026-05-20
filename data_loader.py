from pathlib import Path
import pandas as pd
import numpy as np

# Excel file path relative to current workspace
EXCEL_PATH = Path(__file__).resolve().with_name("DATA_ Daily_CGWB_Stations_2022-2025.xlsx")

# Coordinates database for the Hyderabad CGWB stations
STATION_METADATA = {
    'CGWHYD0005': {'name': 'Hyderabad East (CGWHYD0005)', 'lat': 17.3500793637901, 'lon': 78.5503593098394},
    'CGWHYD0032': {'name': 'Secunderabad / Central (CGWHYD0032)', 'lat': 17.4500798212183, 'lon': 78.4503588524112},
    'CGWHYD0114': {'name': 'Hyderabad Outskirts NE (CGWHYD0114)', 'lat': 17.6500807360746, 'lon': 80.7503693732594},
    'CGWHYD0158': {'name': 'Hyderabad East Rural (CGWHYD0158)', 'lat': 17.4500798212183, 'lon': 80.6503689158313},
    'CGWHYD0230': {'name': 'Hyderabad North (CGWHYD0230)', 'lat': 17.9500821083592, 'lon': 78.4503588524112},
    'CGWHYD0239': {'name': 'Hyderabad NW Rural (CGWHYD0239)', 'lat': 17.9500821083592, 'lon': 78.2503579375548}
}

def load_station_data(station_id: str) -> pd.DataFrame:
    """
    Loads daily weather and location records for a specific CGWB station and
    calculates hydrological features (Net Water Balance, Cumulative Net Water Balance).
    """
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Dataset Excel file not found at: {EXCEL_PATH}")
    
    # Read the excel sheet
    df = pd.read_excel(EXCEL_PATH, sheet_name=station_id)
    
    # Ensure standard datetime and sorting
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    
    # Hydro-feature engineering:
    # 1. Net Water Balance = Rainfall - Evaporation
    df['net_water_balance'] = df['rainfall (mm)'] - df['evaporation_mm']
    
    # 2. Cumulative Net Water Balance (proxy for groundwater recharge/deficit trends)
    df['cumulative_net_water_balance'] = df['net_water_balance'].cumsum()
    
    # 3. Rolling 30-day rainfall (for monsoon severity indicator)
    df['rainfall_rolling_30'] = df['rainfall (mm)'].rolling(window=30, min_periods=1).sum()
    
    # 4. Temperature range
    df['temp_range'] = df['tmax (C)'] - df['tmin (C)']
    
    return df

def load_all_stations() -> dict:
    """
    Loads all stations into a dictionary where keys are station_ids
    and values are their corresponding engineered dataframes.
    """
    if not EXCEL_PATH.exists():
        raise FileNotFoundError(f"Dataset Excel file not found at: {EXCEL_PATH}")
    
    xl = pd.ExcelFile(EXCEL_PATH)
    all_data = {}
    for sheet_name in xl.sheet_names:
        if sheet_name in STATION_METADATA:
            all_data[sheet_name] = load_station_data(sheet_name)
    return all_data

def get_station_summary(all_data: dict) -> pd.DataFrame:
    """
    Generates a summary DataFrame of total rainfall, total evaporation,
    min/max temp, and ending cumulative water balance for all stations.
    """
    summary_list = []
    for sid, df in all_data.items():
        meta = STATION_METADATA.get(sid, {'name': sid, 'lat': 0.0, 'lon': 0.0})
        summary_list.append({
            'station_id': sid,
            'name': meta['name'],
            'latitude': meta['lat'],
            'longitude': meta['lon'],
            'total_rainfall_mm': df['rainfall (mm)'].sum(),
            'total_evaporation_mm': df['evaporation_mm'].sum(),
            'average_tmax_C': df['tmax (C)'].mean(),
            'average_tmin_C': df['tmin (C)'].mean(),
            'net_balance_ending_mm': df['cumulative_net_water_balance'].iloc[-1],
            'records_count': len(df)
        })
    return pd.DataFrame(summary_list)

if __name__ == "__main__":
    print("Testing data loader...")
    try:
        data = load_all_stations()
        print(f"Loaded {len(data)} stations successfully.")
        summary = get_station_summary(data)
        print("\nStation Summaries:")
        print(summary.to_string(index=False))
    except Exception as e:
        print(f"Error: {e}")
