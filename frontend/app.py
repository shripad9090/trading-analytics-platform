"""
Streamlit frontend application
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
from datetime import datetime, timedelta
import time

# Configure page
st.set_page_config(
    page_title="Trading Analytics Platform",
    page_icon="📈",
    layout="wide"
)

# API base URL
API_BASE = "http://localhost:5000/api"

# ==================== SIDEBAR CONTROLS ====================

st.sidebar.title("⚙️ Controls")

# Symbol selection
try:
    symbols_response = requests.get(f"{API_BASE}/symbols", timeout=2)
    available_symbols = symbols_response.json().get('symbols', [])
except:
    available_symbols = ["BTCUSDT", "ETHUSDT"]  # Fallback
    st.sidebar.warning("⚠️ API not connected. Using default symbols.")

selected_symbol = st.sidebar.selectbox(
    "Select Symbol",
    options=available_symbols,
    index=0
)

# Timeframe selection (FIXED: Changed from select_slider to selectbox)
timeframe = st.sidebar.selectbox(
    "Timeframe",
    options=["1s", "1m", "5m"],
    index=1  # Default to "1m"
)

# Rolling window
rolling_window = st.sidebar.slider(
    "Rolling Window",
    min_value=10,
    max_value=200,
    value=50
)

# ==================== MAIN DASHBOARD ====================

st.title("📊 Real-Time Trading Analytics Platform")

# Metrics row
col1, col2, col3, col4 = st.columns(4)

# Fetch statistics
try:
    stats_response = requests.get(
        f"{API_BASE}/statistics/{selected_symbol}",
        params={'timeframe': timeframe},
        timeout=5
    )

    if stats_response.status_code == 200:
        stats_data = stats_response.json()
        price_stats = stats_data.get('price_stats', {})
        
        with col1:
            st.metric("Last Price", f"${price_stats.get('last', 0):.2f}")
        
        with col2:
            st.metric("Mean", f"${price_stats.get('mean', 0):.2f}")
        
        with col3:
            st.metric("Std Dev", f"${price_stats.get('std', 0):.4f}")
        
        with col4:
            st.metric("Range", f"${price_stats.get('range', 0):.2f}")
    else:
        st.warning("Unable to fetch statistics from API")
except requests.exceptions.RequestException as e:
    st.error(f"⚠️ Cannot connect to backend API. Make sure `python app.py` is running.")
    st.info("Start backend with: `python app.py`")

# Price chart
st.subheader("📈 Price Chart")

try:
    prices_response = requests.get(
        f"{API_BASE}/prices/{selected_symbol}",
        params={'timeframe': timeframe, 'limit': 200},
        timeout=5
    )

    if prices_response.status_code == 200:
        price_data = pd.DataFrame(prices_response.json()['data'])
        
        if not price_data.empty:
            price_data['timestamp'] = pd.to_datetime(price_data['timestamp'])
            
            fig = go.Figure(data=[go.Candlestick(
                x=price_data['timestamp'],
                open=price_data['open'],
                high=price_data['high'],
                low=price_data['low'],
                close=price_data['close']
            )])
            
            fig.update_layout(
                title=f'{selected_symbol} - {timeframe}',
                yaxis_title='Price (USD)',
                xaxis_title='Time',
                height=400,
                xaxis_rangeslider_visible=False
            )
            
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("📊 No price data available yet. Let the app collect data for a few minutes.")
    else:
        st.warning("Unable to fetch price data")
except requests.exceptions.RequestException:
    st.warning("⚠️ Cannot fetch price data. Backend not connected.")

# ==================== PAIRS TRADING SECTION ====================

st.subheader("🔄 Pairs Trading Analytics")

col_left, col_right = st.columns(2)

with col_left:
    symbol1 = st.selectbox("Symbol 1", available_symbols, index=0, key='s1')

with col_right:
    symbol2 = st.selectbox("Symbol 2", available_symbols, index=min(1, len(available_symbols)-1), key='s2')

if st.button("Calculate Regression & Z-Score"):
    try:
        # Make API call for regression
        reg_response = requests.post(
            f"{API_BASE}/regression",
            json={
                'symbol1': symbol1,
                'symbol2': symbol2,
                'timeframe': timeframe,
                'method': 'OLS'
            },
            timeout=10
        )
        
        if reg_response.status_code == 200:
            reg_data = reg_response.json()
            
            st.success("✅ Regression Results")
            col_r1, col_r2, col_r3 = st.columns(3)
            
            with col_r1:
                st.metric("Hedge Ratio", f"{reg_data.get('hedge_ratio', 0):.4f}")
            
            with col_r2:
                st.metric("R²", f"{reg_data.get('r_squared', 0):.4f}")
            
            with col_r3:
                st.metric("P-value", f"{reg_data.get('p_value', 0):.4e}")
        else:
            st.error("Failed to calculate regression")
    except requests.exceptions.RequestException:
        st.error("⚠️ Cannot connect to API for regression calculation")

# ==================== ALERT MANAGEMENT ====================

st.subheader("🔔 Alert Management")

with st.expander("Create New Alert"):
    alert_symbol = st.selectbox("Symbol", available_symbols, key='alert_sym')
    alert_metric = st.selectbox("Metric", ["zscore", "price", "volume"], key='alert_met')
    alert_condition = st.selectbox("Condition", [">", "<", ">=", "<="], key='alert_cond')
    alert_threshold = st.number_input("Threshold", value=2.0, key='alert_thresh')
    
    if st.button("Create Alert"):
        try:
            alert_response = requests.post(
                f"{API_BASE}/alerts",
                json={
                    'symbol': alert_symbol,
                    'metric_name': alert_metric,
                    'condition': alert_condition,
                    'threshold': alert_threshold
                },
                timeout=5
            )
            
            if alert_response.status_code == 200:
                st.success("✅ Alert created successfully!")
            else:
                st.error("Failed to create alert")
        except requests.exceptions.RequestException:
            st.error("⚠️ Cannot connect to API")

# Show active alerts
try:
    alerts_response = requests.get(f"{API_BASE}/alerts", timeout=5)
    if alerts_response.status_code == 200:
        alerts = alerts_response.json()
        if alerts:
            st.dataframe(pd.DataFrame(alerts))
        else:
            st.info("No active alerts")
except requests.exceptions.RequestException:
    st.warning("Cannot fetch alerts")

# ==================== DATA EXPORT ====================

st.subheader("💾 Export Data")

if st.button("Download CSV"):
    export_url = f"{API_BASE}/export/{selected_symbol}?timeframe={timeframe}"
    st.markdown(f"[📥 Download {selected_symbol} data]({export_url})")
    st.info("Click the link above to download the CSV file")

# ==================== STATUS INFO ====================

st.sidebar.markdown("---")
st.sidebar.subheader("📊 System Status")

try:
    health_response = requests.get(f"{API_BASE}/health", timeout=2)
    if health_response.status_code == 200:
        st.sidebar.success("✅ Backend Connected")
    else:
        st.sidebar.error("❌ Backend Error")
except:
    st.sidebar.error("❌ Backend Offline")
    st.sidebar.info("Run: `python app.py`")

# Auto-refresh toggle (FIXED: Using proper Streamlit rerun)
st.sidebar.markdown("---")
auto_refresh = st.sidebar.checkbox("🔄 Auto Refresh (every 5s)")

if auto_refresh:
    time.sleep(5)
    st.rerun()  # For Streamlit >= 1.27
    # If using older Streamlit, use: st.experimental_rerun()

# Footer
st.sidebar.markdown("---")
st.sidebar.caption("Trading Analytics Platform v1.0")