import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import timedelta
import requests

# Import custom modules
from data_loader import load_all_stations, get_station_summary, STATION_METADATA
from forecast_engine import TimesFMForecaster

@st.cache_data(ttl=3600)
def fetch_weather_forecast(lat: float, lon: float):
    """
    Queries the high-resolution ECMWF IFS 0.25° weather model via the
    Open-Meteo API for real-time 10-day forecasts.
    """
    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=precipitation_sum,temperature_2m_max,temperature_2m_min&models=ecmwf_ifs025&timezone=auto&forecast_days=10"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily", {})
        if not daily or "time" not in daily:
            return None
            
        df_forecast = pd.DataFrame({
            "date": pd.to_datetime(daily["time"]),
            "precipitation_mm": daily["precipitation_sum"],
            "tmax": daily["temperature_2m_max"],
            "tmin": daily["temperature_2m_min"]
        })
        return df_forecast
    except Exception as e:
        return None


# Page config
st.set_page_config(
    page_title="HydroPredict Hyderabad | TimesFM 2.5",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Premium Glassmorphism and Styling
st.markdown("""
<style>
    /* Google Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Global glassmorphism container styling */
    .glass-card {
        background: rgba(22, 29, 48, 0.7);
        border-radius: 12px;
        padding: 24px;
        border: 1px solid rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        margin-bottom: 20px;
    }
    
    .metric-value {
        font-size: 28px;
        font-weight: 700;
        color: #00F2FE;
        margin-top: 4px;
    }
    
    .metric-label {
        font-size: 14px;
        color: #94A3B8;
        font-weight: 500;
    }

    /* Subtitle styles */
    .section-title {
        font-size: 20px;
        font-weight: 600;
        color: #FFFFFF;
        border-bottom: 2px solid #00F2FE;
        padding-bottom: 8px;
        margin-bottom: 16px;
    }
</style>
""", unsafe_allow_html=True)

# ----------------- SESSION STATE & MODEL CACHING -----------------

@st.cache_resource
def get_forecaster():
    """
    Caches the TimesFMForecaster instance so the 200M parameter model
    is loaded into memory only once.
    """
    return TimesFMForecaster()

# Load dataset once
@st.cache_data
def get_dataset():
    all_data = load_all_stations()
    summary = get_station_summary(all_data)
    return all_data, summary

# Load data
try:
    all_data, summary = get_dataset()
except Exception as e:
    st.error(f"Error loading station dataset: {e}")
    st.stop()

# ----------------- SIDEBAR -----------------

st.sidebar.markdown("<h2 style='color:#00F2FE; text-align:center;'>💧 HydroPredict</h2>", unsafe_allow_html=True)
st.sidebar.markdown("<p style='text-align:center; color:#94A3B8; font-size:14px; margin-top:-10px;'>Hyderabad Groundwater Forecasting</p>", unsafe_allow_html=True)
st.sidebar.divider()

# Station Selector
station_ids = list(all_data.keys())
selected_station_id = st.sidebar.selectbox(
    "Select Monitor Station",
    options=station_ids,
    format_func=lambda x: f"{x} - {STATION_METADATA[x]['name']}"
)

# Variable Selector
variable_options = {
    'rainfall (mm)': 'Precipitation / Rainfall (mm)',
    'evaporation_mm': 'Evaporation (mm)',
    'net_water_balance': 'Net Water Balance (Rainfall - Evaporation)',
    'tmax (C)': 'Maximum Temperature (°C)',
    'tmin (C)': 'Minimum Temperature (°C)'
}
selected_var_col = st.sidebar.selectbox(
    "Variable to Forecast",
    options=list(variable_options.keys()),
    format_func=lambda x: variable_options[x],
    index=2 # Default to net_water_balance
)

# Forecast settings
st.sidebar.markdown("<h4 style='color:#E2E8F0;'>Forecast Parameters</h4>", unsafe_allow_html=True)
forecast_horizon = st.sidebar.slider(
    "Prediction Horizon (Days)",
    min_value=30,
    max_value=120,
    value=90,
    step=10
)

context_length = st.sidebar.slider(
    "Historical Context Window (Days)",
    min_value=128,
    max_value=512,
    value=512,
    step=32
)

strategy_options = {
    'ensemble': 'Validation-weighted ensemble',
    'timesfm': 'TimesFM only',
    'auto_mae': 'Auto-select recent best MAE',
    'seasonal': 'Seasonal climatology baseline',
    'persistence': 'Persistence baseline'
}
forecast_strategy = st.sidebar.selectbox(
    "Forecast Strategy",
    options=list(strategy_options.keys()),
    format_func=lambda x: strategy_options[x],
    index=0
)

st.sidebar.divider()
st.sidebar.info(
    "**Forecasting Stack**\n\n"
    "TimesFM is compared with seasonal and persistence baselines on a recent holdout window. "
    "The ensemble strategy blends the candidates using recent validation accuracy."
)

# Fetch selected station's DataFrame and Metadata
df = all_data[selected_station_id]
station_meta = STATION_METADATA[selected_station_id]

# ----------------- MAIN TITLE & HEADER -----------------

st.markdown(
    f"<h1 style='margin-bottom:0px;'>Hyderabad Ground Water Hydro-Modeling</h1>"
    f"<p style='color:#94A3B8; font-size:16px; margin-top:-5px; margin-bottom:25px;'>"
    f"Powered by Google Research's <b>TimesFM 2.5</b> Time Series Foundation Model"
    f"</p>", 
    unsafe_allow_html=True
)

# ----------------- TABS SYSTEM -----------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📍 Overview & Geospatial Map", 
    "📈 Historical Hydrology & Storage", 
    "🔮 TimesFM 2.5 Zero-Shot Forecasting",
    "🌦️ ECMWF Weather Forecast",
    "💡 Hydrological Insights"
])

# ================= TAB 1: OVERVIEW & MAP =================
with tab1:
    col_map, col_metrics = st.columns([2, 1.2])
    
    with col_map:
        st.markdown("<div class='section-title'>Hyderabad Monitoring Station Map</div>", unsafe_allow_html=True)
        # Create map using Plotly Express map traces
        fig_map = px.scatter_map(
            summary,
            lat="latitude",
            lon="longitude",
            hover_name="name",
            hover_data=["total_rainfall_mm", "total_evaporation_mm", "net_balance_ending_mm"],
            color="net_balance_ending_mm",
            color_continuous_scale="RdBu",
            size=np.abs(summary["net_balance_ending_mm"]) + 500, # Make size represent recharge magnitude
            zoom=8.5,
            height=500,
            map_style="open-street-map"
        )
        # Apply standard open street map template
        fig_map.update_layout(
            margin={"r":0,"t":0,"l":0,"b":0},
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            coloraxis_colorbar=dict(title="Net Water Balance (mm)")
        )
        st.plotly_chart(fig_map, width="stretch")
        
    with col_metrics:
        st.markdown("<div class='section-title'>Station Metrics Summary</div>", unsafe_allow_html=True)
        st.markdown(f"<h4>{station_meta['name']}</h4>", unsafe_allow_html=True)
        st.caption(f"Coordinates: Lat {station_meta['lat']:.4f}, Lon {station_meta['lon']:.4f}")
        
        # Display custom styled cards for key parameters
        cols_cards = st.columns(2)
        with cols_cards[0]:
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Total Rainfall</div>"
                f"<div class='metric-value'>{df['rainfall (mm)'].sum():,.1f} mm</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Avg Temp (Max)</div>"
                f"<div class='metric-value'>{df['tmax (C)'].mean():.1f}°C</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with cols_cards[1]:
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Total Evaporation</div>"
                f"<div class='metric-value'>{df['evaporation_mm'].sum():,.1f} mm</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Net Aquifer Recharge Proxy</div>"
                f"<div class='metric-value' style='color:{'#10B981' if df['cumulative_net_water_balance'].iloc[-1] >= 0 else '#EF4444'};'>"
                f"{df['cumulative_net_water_balance'].iloc[-1]:+,.1f} mm"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True
            )

    st.markdown("<div class='section-title'>Network Overview Table</div>", unsafe_allow_html=True)
    summary_styled = summary.rename(columns={
        'station_id': 'Station ID',
        'name': 'Location Name',
        'total_rainfall_mm': 'Total Rainfall (mm)',
        'total_evaporation_mm': 'Total Evaporation (mm)',
        'average_tmax_C': 'Avg Tmax (°C)',
        'average_tmin_C': 'Avg Tmin (°C)',
        'net_balance_ending_mm': 'Net Water Balance (mm)'
    })
    st.dataframe(
        summary_styled[['Station ID', 'Location Name', 'Total Rainfall (mm)', 'Total Evaporation (mm)', 'Avg Tmax (°C)', 'Avg Tmin (°C)', 'Net Water Balance (mm)']].style.format({
            'Total Rainfall (mm)': '{:,.1f}',
            'Total Evaporation (mm)': '{:,.1f}',
            'Avg Tmax (°C)': '{:.2f}',
            'Avg Tmin (°C)': '{:.2f}',
            'Net Water Balance (mm)': '{:+,.1f}'
        }),
        width="stretch"
    )

# ================= TAB 2: HISTORICAL HYDROLOGY =================
with tab2:
    st.markdown("<div class='section-title'>Precipitation vs. Evaporation Balance</div>", unsafe_allow_html=True)
    
    # 1. Rainfall vs Evaporation chart
    fig_balance = go.Figure()
    fig_balance.add_trace(go.Scatter(
        x=df['date'], y=df['rainfall (mm)'].rolling(window=30).mean(),
        name='Rainfall (30d Rolling Avg)', line=dict(color='#00F2FE', width=2)
    ))
    fig_balance.add_trace(go.Scatter(
        x=df['date'], y=df['evaporation_mm'].rolling(window=30).mean(),
        name='Evaporation (30d Rolling Avg)', line=dict(color='#FFA07A', width=2)
    ))
    fig_balance.update_layout(
        template='plotly_dark',
        height=400,
        margin={"r":0,"t":20,"l":0,"b":0},
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        xaxis_title="Date",
        yaxis_title="Volume (mm)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_balance, width="stretch")

    # 2. Cumulative Net Water Balance (Groundwater recharge proxy)
    st.markdown("<div class='section-title'>Cumulative Net Water Balance (Groundwater Storage Trend Proxy)</div>", unsafe_allow_html=True)
    st.caption("A positive slope represents water infiltration and aquifer recharge (typically during monsoons), whereas a negative slope represents soil water deficits and drought depletion.")
    
    fig_cum = go.Figure()
    # Color area based on sign
    cum_values = df['cumulative_net_water_balance'].values
    fig_cum.add_trace(go.Scatter(
        x=df['date'], y=cum_values,
        name='Cumulative Water Balance',
        line=dict(color='#10B981', width=3),
        fill='tozeroy',
        fillcolor='rgba(16, 185, 129, 0.1)'
    ))
    fig_cum.update_layout(
        template='plotly_dark',
        height=400,
        margin={"r":0,"t":20,"l":0,"b":0},
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        xaxis_title="Date",
        yaxis_title="Net Water Storage Proxy (mm)"
    )
    st.plotly_chart(fig_cum, width="stretch")

# ================= TAB 3: TIMESFM FORECASTING =================
with tab3:
    st.markdown("<div class='section-title'>Forecasting With Recent Validation</div>", unsafe_allow_html=True)

    st.markdown(
        f"Predicting the future **{forecast_horizon} days** of **{variable_options[selected_var_col]}** at **{station_meta['name']}** "
        f"using **{strategy_options[forecast_strategy]}**. TimesFM and baseline methods are scored on recent history before the forecast is shown."
    )

    forecast_key = (selected_station_id, selected_var_col, forecast_horizon, context_length, forecast_strategy)
    if st.session_state.get("forecast_key") != forecast_key:
        st.session_state.pop("forecast_results", None)

    if st.button("Run Forecast & Backtest", type="primary"):
        history_data = df[selected_var_col].values
        try:
            with st.spinner("Loading Google TimesFM 2.5 weights... (This may take a moment on first launch)"):
                forecaster = get_forecaster()
            with st.spinner("Running forecast candidates and recent validation..."):
                st.session_state["forecast_results"] = forecaster.forecast_with_validation(
                    history=history_data,
                    history_dates=df['date'],
                    horizon=forecast_horizon,
                    context_len=context_length,
                    strategy=forecast_strategy
                )
                st.session_state["forecast_key"] = forecast_key
        except Exception as e:
            st.error(f"Forecasting Error: {e}")

    forecast_results = st.session_state.get("forecast_results")
    if forecast_results is None:
        st.info("Set the station, variable, and forecast strategy, then run the forecast and recent backtest.")
    else:
        # Format and visualize the forecast
        hist_ctx = forecast_results['historical_context']
        median_pred = forecast_results['median']
        lower_10 = forecast_results['lower_10']
        upper_90 = forecast_results['upper_90']
        
        # Create date indices
        last_date = df['date'].iloc[-1]
        history_dates = [last_date - timedelta(days=i) for i in range(len(hist_ctx)-1, -1, -1)]
        forecast_dates = [last_date + timedelta(days=i) for i in range(1, len(median_pred) + 1)]

        method_labels = {
            'timesfm': 'TimesFM 2.5',
            'seasonal': 'Seasonal climatology',
            'persistence': 'Persistence',
            'validation_weighted_ensemble': 'Validation-weighted ensemble'
        }
        selected_method = forecast_results.get('method', 'timesfm')
        best_recent_method = forecast_results.get('best_recent_method', 'timesfm')
        validation_horizon_days = forecast_results.get('validation_horizon', 30)

        col_method, col_best, col_window = st.columns(3)
        col_method.metric("Forecast Method", method_labels.get(selected_method, selected_method))
        col_best.metric("Best Recent MAE", method_labels.get(best_recent_method, best_recent_method))
        col_window.metric("Validation Window", f"{validation_horizon_days} days")

        if forecast_results.get('ensemble_weights'):
            weights_df = pd.DataFrame([
                {
                    'Method': method_labels.get(method, method),
                    'Weight': weight
                }
                for method, weight in forecast_results['ensemble_weights'].items()
            ])
            st.caption("Ensemble weights are based on inverse recent validation MAE.")
            st.dataframe(
                weights_df.style.format({'Weight': '{:.1%}'}),
                width="stretch",
                hide_index=True
            )
        
        fig_fc = go.Figure()
        
        fig_fc.add_trace(go.Scatter(
            x=history_dates, y=hist_ctx,
            name='Historical Context',
            line=dict(color='#94A3B8', width=2)
        ))
        
        fig_fc.add_trace(go.Scatter(
            x=forecast_dates, y=median_pred,
            name=f"{method_labels.get(selected_method, selected_method)} Forecast",
            line=dict(color='#00F2FE', width=3, dash='dash')
        ))
        
        fig_fc.add_trace(go.Scatter(
            x=forecast_dates + forecast_dates[::-1],
            y=upper_90 + lower_10[::-1],
            fill='toself',
            fillcolor='rgba(0, 242, 254, 0.1)',
            line=dict(color='rgba(255,255,255,0)'),
            hoverinfo="skip",
            name='10th-90th Percentile Band'
        ))
        
        fig_fc.update_layout(
            template='plotly_dark',
            height=500,
            margin={"r":0,"t":20,"l":0,"b":0},
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            xaxis_title="Date",
            yaxis_title=variable_options[selected_var_col],
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig_fc, width="stretch")

        if forecast_results.get('validation_metrics'):
            st.markdown("<div class='section-title'>Recent Backtest Comparison</div>", unsafe_allow_html=True)
            metrics_df = pd.DataFrame(forecast_results['validation_metrics'])
            metrics_df['method'] = metrics_df['method'].map(lambda x: method_labels.get(x, x))
            metrics_df = metrics_df.rename(columns={
                'method': 'Method',
                'mae': 'MAE',
                'rmse': 'RMSE',
                'bias': 'Bias',
                'sum_actual': 'Actual Horizon Sum',
                'sum_pred': 'Predicted Horizon Sum',
                'sum_abs_error': 'Horizon Sum Error'
            })
            st.dataframe(
                metrics_df[['Method', 'MAE', 'RMSE', 'Bias', 'Actual Horizon Sum', 'Predicted Horizon Sum', 'Horizon Sum Error']].style.format({
                    'MAE': '{:.3f}',
                    'RMSE': '{:.3f}',
                    'Bias': '{:+.3f}',
                    'Actual Horizon Sum': '{:.2f}',
                    'Predicted Horizon Sum': '{:.2f}',
                    'Horizon Sum Error': '{:.2f}'
                }),
                width="stretch",
                hide_index=True
            )
        
        st.markdown("<div class='section-title'>Forecast Data Table</div>", unsafe_allow_html=True)
        fc_df = pd.DataFrame({
            'Date': [d.strftime('%Y-%m-%d') for d in forecast_dates],
            'Method': method_labels.get(selected_method, selected_method),
            'Median Forecast': median_pred,
            'Lower Bound (10th percentile)': lower_10,
            'Upper Bound (90th percentile)': upper_90
        })
        st.dataframe(
            fc_df.style.format({
                'Median Forecast': '{:.3f}',
                'Lower Bound (10th percentile)': '{:.3f}',
                'Upper Bound (90th percentile)': '{:.3f}'
            }),
            width="stretch"
        )

# ================= TAB 4: ECMWF WEATHER FORECAST =================
with tab4:
    st.markdown("<div class='section-title'>Short-Term Weather: 10-Day ECMWF IFS Forecast</div>", unsafe_allow_html=True)
    st.markdown(
        f"Real-time precipitation and temperature forecast at **{station_meta['name']}** "
        f"(Lat: **{station_meta['lat']:.4f}**, Lon: **{station_meta['lon']:.4f}**) queried from the high-resolution ECMWF IFS 0.25° grid."
    )
    
    with st.spinner("Fetching live ECMWF weather forecast..."):
        df_w = fetch_weather_forecast(station_meta['lat'], station_meta['lon'])
        
    if df_w is not None:
        col_w_chart, col_w_stats = st.columns([2, 1])
        
        with col_w_chart:
            # Build beautiful dual axis chart
            fig_weather = go.Figure()

            # Precipitation bar chart
            fig_weather.add_trace(go.Bar(
                x=df_w['date'], y=df_w['precipitation_mm'],
                name='Expected Rainfall (mm)',
                marker_color='#00F2FE',
                opacity=0.8,
                yaxis='y'
            ))

            # Max Temperature line chart
            fig_weather.add_trace(go.Scatter(
                x=df_w['date'], y=df_w['tmax'],
                name='Max Temp (°C)',
                line=dict(color='#EF4444', width=3),
                mode='lines+markers',
                yaxis='y2'
            ))

            # Min Temperature line chart
            fig_weather.add_trace(go.Scatter(
                x=df_w['date'], y=df_w['tmin'],
                name='Min Temp (°C)',
                line=dict(color='#FFA07A', width=3, dash='dash'),
                mode='lines+markers',
                yaxis='y2'
            ))

            fig_weather.update_layout(
                template='plotly_dark',
                height=450,
                margin={"r":40,"t":20,"l":40,"b":40},
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                xaxis_title="Date",
                yaxis=dict(
                    title=dict(text="Precipitation (mm)", font=dict(color="#00F2FE")),
                    tickfont=dict(color="#00F2FE"),
                    gridcolor='rgba(255, 255, 255, 0.05)'
                ),
                yaxis2=dict(
                    title=dict(text="Temperature (°C)", font=dict(color="#EF4444")),
                    tickfont=dict(color="#EF4444"),
                    anchor="x",
                    overlaying="y",
                    side="right",
                    gridcolor='rgba(255, 255, 255, 0.00)'
                ),
                legend=dict(orientation="h", yanchor="bottom", y=1.05, xanchor="right", x=1)
            )
            st.plotly_chart(fig_weather, width="stretch")
            
        with col_w_stats:
            st.markdown("<h4>Forecast Summary</h4>", unsafe_allow_html=True)
            total_w_rain = df_w['precipitation_mm'].sum()
            avg_w_tmax = df_w['tmax'].mean()
            
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Cumulative Expected Rainfall</div>"
                f"<div class='metric-value'>{total_w_rain:.1f} mm</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            
            st.markdown(
                f"<div class='glass-card'>"
                f"<div class='metric-label'>Mean Expected Max Temp</div>"
                f"<div class='metric-value'>{avg_w_tmax:.1f}°C</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            
            # Simple assessment text
            if total_w_rain > 50:
                recharge_text = "🌧️ High potential for immediate shallow aquifer infiltration."
            elif total_w_rain > 10:
                recharge_text = "🌦️ Moderate soil moisture replenishment expected."
            else:
                recharge_text = "☀️ Dry spell active. High evapotranspiration leading to minor depletion."
                
            st.info(f"**Hydrological Outlook**: {recharge_text}")

        # Summary Table
        st.markdown("<div class='section-title'>10-Day Forecast Data</div>", unsafe_allow_html=True)
        df_w_display = df_w.copy()
        df_w_display['date'] = df_w_display['date'].dt.strftime('%Y-%m-%d')
        df_w_display = df_w_display.rename(columns={
            'date': 'Date',
            'precipitation_mm': 'Precipitation (mm)',
            'tmax': 'Max Temperature (°C)',
            'tmin': 'Min Temperature (°C)'
        })
        st.dataframe(
            df_w_display.style.format({
                'Precipitation (mm)': '{:.2f}',
                'Max Temperature (°C)': '{:.1f}',
                'Min Temperature (°C)': '{:.1f}'
            }),
            width="stretch"
        )
    else:
        st.error("Could not load the 10-day forecast. Please verify your internet connection or check the Open-Meteo API status.")

    st.markdown("""
    <div class='glass-card' style='background: rgba(30, 41, 59, 0.4); border: 1px solid rgba(0, 242, 254, 0.15); margin-top: 20px;'>
        <h3 style='color:#00F2FE; margin-top:0px;'>About the ECMWF IFS Forecast</h3>
        <p>
            The 10-day weather values above come from the <b>ECMWF Integrated Forecasting System (IFS)</b> 0.25° model served through Open-Meteo.
            It is an operational numerical weather prediction source, so the dashboard uses it as a short-range context layer alongside the local station history.
        </p>
        <ul>
            <li><b>Local extraction</b>: Open-Meteo interpolates the selected station coordinates onto the ECMWF IFS grid for precipitation and daily temperature estimates.</li>
            <li><b>Hydrology context</b>: Short-term rainfall totals help interpret near-term recharge potential, while the longer historical dataset drives the TimesFM station forecasts.</li>
            <li><b>Model boundary</b>: These values are not groundwater measurements and should be treated as weather inputs for planning context, not direct aquifer observations.</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

# ================= TAB 5: HYDROLOGICAL INSIGHTS =================
with tab5:
    st.markdown("<div class='section-title'>Hyderabad Hydrological Patterns Summary</div>", unsafe_allow_html=True)
    
    st.markdown("""
    ### 1. The Monsoonal Groundwater Recharge Mechanism
    Hyderabad is characterized by a semi-arid tropical climate with a highly seasonal precipitation pattern:
    *   **Monsoon Recharge Phase (June to October)**: The vast majority of the annual precipitation falls during these months. As observed in the **Cumulative Net Water Balance**, this is the only period where the slope rises sharply. The soil becomes saturated, and gravity-driven percolation feeds the local aquifers.
    *   **Drying Deficit Phase (November to May)**: Evaporation is high and rainfall is scarce. The Cumulative Net Water Balance drops steadily due to high evapotranspiration (specifically in the scorching summer months of March-May), indicating that the shallow groundwater table depletes naturally to support surface moisture.

    ### 2. Urbanization vs. Rural Aquifers (Spatial Story)
    A critical contrast is revealed across the station network:
    *   **Hyderabad East (CGWHYD0005)**: Possesses an **ending water balance deficit of -92.98 mm**. High surface temperatures, low vegetative cover, and concrete imperviousness enhance evaporation relative to infiltration, indicating highly strained groundwater conditions.
    *   **Hyderabad NW Rural (CGWHYD0239) & East Rural (CGWHYD0158)**: Display massive **surplus ending water balances exceeding +2,500 mm**. Lower urban density, higher recharge areas, and more favorable microclimates facilitate persistent recharge, creating sustainable local groundwater pockets.

    ### 3. TimesFM 2.5 Zero-Shot Value
    Traditional time-series models like ARIMA or Prophet require explicit retraining for each individual station and variable. 
    By contrast, **Google Research's TimesFM 2.5** is a time series foundation model trained on over 100 billion real-world time points:
    *   **Zero-shot prediction**: It automatically captures complex monsoon periodicity and temperature seasonality instantly without needing weight fine-tuning.
    *   **Probabilistic output**: Native support for quantile projections provides clear lower (10th) and upper (90th) limits, giving planners accurate risk boundaries for agricultural and municipal water allocation during crucial dry spells.
    """)
