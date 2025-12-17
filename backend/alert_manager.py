"""
Alert management system
"""
import asyncio
from typing import Dict, List, Callable
from datetime import datetime
from loguru import logger
import config
from backend.data_storage import DatabaseManager

class AlertManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.is_running = False
        self.callbacks = []  # WebSocket callbacks to notify
        
    async def check_alerts(self, current_data: Dict):
        """
        Check if any alerts should be triggered
        
        current_data: {
            'symbol': str,
            'metrics': {
                'zscore': float,
                'price': float,
                ...
            }
        }
        """
        active_alerts = self.db.get_active_alerts()
        
        for alert in active_alerts:
            if alert.symbol != current_data['symbol']:
                continue
            
            metric_value = current_data['metrics'].get(alert.metric_name)
            if metric_value is None:
                continue
            
            # Check condition
            triggered = self._evaluate_condition(
                metric_value,
                alert.condition,
                alert.threshold
            )
            
            if triggered:
                await self._trigger_alert(alert, metric_value)
    
    def _evaluate_condition(self, value: float, condition: str,
                          threshold: float) -> bool:
        """Evaluate alert condition"""
        if condition == '>':
            return value > threshold
        elif condition == '<':
            return value < threshold
        elif condition == '>=':
            return value >= threshold
        elif condition == '<=':
            return value <= threshold
        elif condition == '==':
            return abs(value - threshold) < 0.0001
        return False
    
    async def _trigger_alert(self, alert, current_value: float):
        """Trigger alert and notify"""
        logger.warning(
            f"ALERT TRIGGERED: {alert.symbol} {alert.metric_name} "
            f"{alert.condition} {alert.threshold} (current: {current_value})"
        )
        
        # Update database
        self.db.update_alert_trigger(alert.id)
        
        # Notify via callbacks (WebSocket)
        notification = {
            'alert_id': alert.id,
            'symbol': alert.symbol,
            'metric': alert.metric_name,
            'condition': alert.condition,
            'threshold': alert.threshold,
            'current_value': current_value,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        for callback in self.callbacks:
            await callback(notification)
    
    def add_callback(self, callback: Callable):
        """Add WebSocket callback for alert notifications"""
        self.callbacks.append(callback)