"""
Configuration file for Trading Analytics Platform
"""
import os
from pathlib import Path

# ==================== PATHS ====================
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
UPLOADS_DIR = DATA_DIR / "uploads"

# Create directories if they don't exist
for directory in [DATA_DIR, LOGS_DIR, UPLOADS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# ==================== DATABASE ====================
DATABASE_URL = f"sqlite:///{DATA_DIR / 'trading_analytics.db'}"

# Data retention policies
TICK_DATA_RETENTION_HOURS = 24
OHLC_DATA_RETENTION_DAYS = 30

# ==================== WEBSOCKET ====================
BINANCE_WS_URL = "wss://stream.binance.com:9443/stream"
WEBSOCKET_TIMEOUT = 10
MAX_RECONNECT_ATTEMPTS = 5
RECONNECT_DELAY = 5  # seconds

# Default symbols to track
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]

# ==================== DATA INGESTION ====================
QUEUE_MAX_SIZE = 10000
BATCH_SIZE = 100  # Number of ticks to batch before DB insert

# ==================== RESAMPLING ====================
# Timeframes in seconds
TIMEFRAMES = {
    "1s": 1,
    "1m": 60,
    "5m": 300,
}

# ==================== API SERVER ====================
API_HOST = "0.0.0.0"
API_PORT = 5000
CORS_ORIGINS = ["*"]  # In production, specify exact origins

# ==================== FRONTEND ====================
FRONTEND_PORT = 8501

# ==================== LOGGING ====================
LOG_FILE = LOGS_DIR / "app.log"
LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
LOG_LEVEL = "INFO"

# ==================== ANALYTICS ====================
DEFAULT_ROLLING_WINDOW = 50
DEFAULT_ZSCORE_WINDOW = 20
ADF_SIGNIFICANCE_LEVEL = 0.05

# ==================== ALERTS ====================
ALERT_CHECK_INTERVAL = 5  # seconds