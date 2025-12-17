"""
Flask REST API and WebSocket server
"""
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import pandas as pd
from datetime import datetime, timedelta
import io
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
from backend.data_storage import DatabaseManager

# Initialize Flask app
app = Flask(__name__)
CORS(app, origins=config.CORS_ORIGINS)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global database instance
db = DatabaseManager()

# ==================== HEALTH CHECK ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Check if API is running"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'database': 'connected'
    })

# ==================== SYMBOLS ====================

@app.route('/api/symbols', methods=['GET'])
def get_symbols():
    """Get list of available symbols"""
    return jsonify({
        'symbols': config.DEFAULT_SYMBOLS,
        'count': len(config.DEFAULT_SYMBOLS)
    })

# ==================== PRICE DATA ====================

@app.route('/api/prices/<symbol>', methods=['GET'])
def get_prices(symbol):
    """Get OHLC price data for a symbol"""
    try:
        timeframe = request.args.get('timeframe', '1m')
        limit = int(request.args.get('limit', 100))
        
        df = db.get_ohlc(
            symbol=symbol.upper(), 
            timeframe=timeframe, 
            limit=limit
        )
        
        if df.empty:
            return jsonify({
                'symbol': symbol,
                'timeframe': timeframe,
                'data': [],
                'message': 'No data available yet. Backend is collecting data...'
            }), 200
        
        # Convert timestamp to string for JSON serialization
        df['timestamp'] = df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        return jsonify({
            'symbol': symbol,
            'timeframe': timeframe,
            'data': df.to_dict('records'),
            'count': len(df)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== TICK DATA ====================

@app.route('/api/ticks/<symbol>', methods=['GET'])
def get_ticks(symbol):
    """Get raw tick data for a symbol"""
    try:
        limit = int(request.args.get('limit', 100))
        
        df = db.get_ticks(
            symbol=symbol.upper(),
            limit=limit
        )
        
        if df.empty:
            return jsonify({
                'symbol': symbol,
                'data': [],
                'message': 'No tick data available yet'
            }), 200
        
        df['timestamp'] = df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        return jsonify({
            'symbol': symbol,
            'data': df.to_dict('records'),
            'count': len(df)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== STATISTICS ====================

@app.route('/api/statistics/<symbol>', methods=['GET'])
def get_statistics(symbol):
    """Get statistical metrics for a symbol"""
    try:
        from backend.analytics.statistics import StatisticsCalculator
        
        timeframe = request.args.get('timeframe', '1m')
        df = db.get_ohlc(symbol=symbol.upper(), timeframe=timeframe, limit=200)
        
        if df.empty:
            return jsonify({
                'error': 'No data available',
                'message': 'Waiting for data collection...'
            }), 404
        
        calc = StatisticsCalculator()
        price_stats = calc.calculate_basic_stats(df, 'close')
        vol_stats = calc.calculate_volume_stats(df) if 'volume' in df.columns else {}
        
        return jsonify({
            'symbol': symbol,
            'timeframe': timeframe,
            'price_stats': price_stats,
            'volume_stats': vol_stats,
            'data_points': len(df)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== REGRESSION ====================

@app.route('/api/regression', methods=['POST'])
def calculate_regression():
    """Calculate regression between two symbols"""
    try:
        from backend.analytics.regression import RegressionAnalyzer
        
        data = request.json
        symbol1 = data.get('symbol1', '').upper()
        symbol2 = data.get('symbol2', '').upper()
        timeframe = data.get('timeframe', '1m')
        method = data.get('method', 'OLS')
        
        if not symbol1 or not symbol2:
            return jsonify({'error': 'Both symbols required'}), 400
        
        # Fetch data
        df1 = db.get_ohlc(symbol1, timeframe, limit=200)
        df2 = db.get_ohlc(symbol2, timeframe, limit=200)
        
        if df1.empty or df2.empty:
            return jsonify({
                'error': 'Insufficient data',
                'message': f'Need data for both {symbol1} and {symbol2}'
            }), 400
        
        # Merge dataframes
        merged = pd.merge(
            df1[['timestamp', 'close']],
            df2[['timestamp', 'close']],
            on='timestamp',
            suffixes=('_1', '_2')
        )
        
        if len(merged) < 10:
            return jsonify({
                'error': 'Insufficient overlapping data points',
                'count': len(merged)
            }), 400
        
        analyzer = RegressionAnalyzer()
        
        # Run regression based on method
        if method == 'OLS':
            result = analyzer.ols_regression(merged['close_1'], merged['close_2'])
        elif method == 'Huber':
            result = analyzer.huber_regression(merged['close_1'], merged['close_2'])
        elif method == 'TheilSen':
            result = analyzer.theil_sen_regression(merged['close_1'], merged['close_2'])
        else:
            return jsonify({'error': f'Invalid method: {method}'}), 400
        
        # Remove residuals array (too large for JSON)
        result_clean = {k: v for k, v in result.items() if k != 'residuals'}
        
        return jsonify({
            'symbol1': symbol1,
            'symbol2': symbol2,
            'method': method,
            'results': result_clean
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== Z-SCORE ====================

@app.route('/api/zscore', methods=['POST'])
def calculate_zscore():
    """Calculate z-score for spread between two symbols"""
    try:
        from backend.analytics.spread_zscore import SpreadZScoreAnalyzer
        
        data = request.json
        symbol1 = data.get('symbol1', '').upper()
        symbol2 = data.get('symbol2', '').upper()
        timeframe = data.get('timeframe', '1m')
        window = int(data.get('window', 20))
        hedge_ratio = float(data.get('hedge_ratio', 1.0))
        
        # Fetch data
        df1 = db.get_ohlc(symbol1, timeframe, limit=200)
        df2 = db.get_ohlc(symbol2, timeframe, limit=200)
        
        if df1.empty or df2.empty:
            return jsonify({'error': 'Insufficient data'}), 400
        
        # Merge
        merged = pd.merge(
            df1[['timestamp', 'close']],
            df2[['timestamp', 'close']],
            on='timestamp',
            suffixes=('_1', '_2')
        )
        
        analyzer = SpreadZScoreAnalyzer()
        
        # Calculate spread and z-score
        spread = analyzer.calculate_spread(
            merged['close_1'],
            merged['close_2'],
            hedge_ratio=hedge_ratio
        )
        
        zscore = analyzer.calculate_zscore(spread, window=window)
        
        # Get statistics
        spread_stats = analyzer.calculate_spread_stats(spread, window)
        zscore_stats = analyzer.calculate_zscore_stats(zscore)
        
        return jsonify({
            'symbol1': symbol1,
            'symbol2': symbol2,
            'hedge_ratio': hedge_ratio,
            'window': window,
            'spread_stats': spread_stats,
            'zscore_stats': zscore_stats
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== ALERTS ====================

@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    """Get all active alerts"""
    try:
        alerts = db.get_active_alerts()
        return jsonify({
            'alerts': [{
                'id': a.id,
                'symbol': a.symbol,
                'metric_name': a.metric_name,
                'condition': a.condition,
                'threshold': a.threshold,
                'is_active': a.is_active,
                'created_at': a.created_at.isoformat() if a.created_at else None,
                'last_triggered': a.last_triggered.isoformat() if a.last_triggered else None
            } for a in alerts],
            'count': len(alerts)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/alerts', methods=['POST'])
def create_alert():
    """Create a new alert"""
    try:
        data = request.json
        
        required_fields = ['symbol', 'metric_name', 'condition', 'threshold']
        if not all(field in data for field in required_fields):
            return jsonify({'error': 'Missing required fields'}), 400
        
        alert_id = db.create_alert({
            'symbol': data['symbol'].upper(),
            'metric_name': data['metric_name'],
            'condition': data['condition'],
            'threshold': float(data['threshold']),
            'is_active': True
        })
        
        return jsonify({
            'alert_id': alert_id,
            'status': 'created',
            'message': 'Alert created successfully'
        }), 201
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== DATA EXPORT ====================

@app.route('/api/export/<symbol>', methods=['GET'])
def export_data(symbol):
    """Export OHLC data to CSV"""
    try:
        timeframe = request.args.get('timeframe', '1m')
        df = db.get_ohlc(symbol.upper(), timeframe, limit=10000)
        
        if df.empty:
            return jsonify({'error': 'No data available'}), 404
        
        # Convert to CSV
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        return send_file(
            io.BytesIO(csv_buffer.getvalue().encode()),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'{symbol}_{timeframe}_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ==================== WEBSOCKET HANDLERS ====================

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print(f'Client connected: {request.sid}')
    emit('connection_status', {
        'status': 'connected',
        'timestamp': datetime.utcnow().isoformat()
    })

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print(f'Client disconnected: {request.sid}')

@socketio.on('subscribe')
def handle_subscribe(data):
    """Subscribe to real-time updates for a symbol"""
    symbol = data.get('symbol', '').upper()
    print(f'Client {request.sid} subscribed to {symbol}')
    emit('subscribed', {
        'symbol': symbol,
        'timestamp': datetime.utcnow().isoformat()
    })

# ==================== ROOT ENDPOINT ====================

@app.route('/')
def index():
    """Root endpoint"""
    return jsonify({
        'name': 'Trading Analytics Platform API',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': {
            'health': '/api/health',
            'symbols': '/api/symbols',
            'prices': '/api/prices/<symbol>',
            'ticks': '/api/ticks/<symbol>',
            'statistics': '/api/statistics/<symbol>',
            'regression': '/api/regression [POST]',
            'zscore': '/api/zscore [POST]',
            'alerts': '/api/alerts',
            'export': '/api/export/<symbol>'
        }
    })

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)