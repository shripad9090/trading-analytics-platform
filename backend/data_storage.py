"""
Data storage layer using SQLAlchemy with SQLite
"""
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime, Boolean, Index, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from loguru import logger
import pandas as pd
import config

Base = declarative_base()


# Database Models
class TickData(Base):
    """Raw tick data from WebSocket"""
    __tablename__ = 'tick_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    price = Column(Float, nullable=False)
    quantity = Column(Float, nullable=False)
    trade_id = Column(Integer)
    is_buyer_maker = Column(Boolean)
    
    __table_args__ = (
        Index('idx_symbol_timestamp', 'symbol', 'timestamp'),
    )


class OHLCData(Base):
    """Resampled OHLC data"""
    __tablename__ = 'ohlc_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    timeframe = Column(String(5), nullable=False)  # '1s', '1m', '5m'
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    trade_count = Column(Integer)
    
    __table_args__ = (
        Index('idx_symbol_timeframe_timestamp', 'symbol', 'timeframe', 'timestamp'),
    )


class AnalyticsResult(Base):
    """Computed analytics results"""
    __tablename__ = 'analytics_results'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    timeframe = Column(String(5), nullable=False)
    metric_name = Column(String(50), nullable=False)
    metric_value = Column(Float)
    extra_data = Column(Text)  # FIXED: Changed from 'metadata' to 'extra_data' - JSON string for additional data
    
    __table_args__ = (
        Index('idx_symbol_metric', 'symbol', 'metric_name'),
    )


class Alert(Base):
    """User-defined alerts"""
    __tablename__ = 'alerts'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), nullable=False)
    metric_name = Column(String(50), nullable=False)
    condition = Column(String(10), nullable=False)  # '>', '<', '>=', '<=', '=='
    threshold = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_triggered = Column(DateTime)


class DatabaseManager:
    """Manages database operations"""
    
    def __init__(self, database_url: str = None):
        """Initialize database connection"""
        self.database_url = database_url or config.DATABASE_URL
        self.engine = create_engine(self.database_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self._create_tables()
        logger.info(f"Database initialized: {self.database_url}")
    
    def _create_tables(self):
        """Create all tables if they don't exist"""
        Base.metadata.create_all(self.engine)
    
    def get_session(self) -> Session:
        """Get a new database session"""
        return self.SessionLocal()
    
    # ==================== TICK DATA OPERATIONS ====================
    
    def insert_tick(self, tick: Dict, session: Session = None):
        """Insert a single tick"""
        close_session = False
        if session is None:
            session = self.get_session()
            close_session = True
        
        try:
            tick_obj = TickData(**tick)
            session.add(tick_obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting tick: {e}")
        finally:
            if close_session:
                session.close()
    
    def insert_ticks_batch(self, ticks: List[Dict]):
        """Insert multiple ticks in a batch"""
        session = self.get_session()
        try:
            tick_objects = [TickData(**tick) for tick in ticks]
            session.bulk_save_objects(tick_objects)
            session.commit()
            logger.debug(f"Inserted {len(ticks)} ticks")
        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting batch: {e}")
        finally:
            session.close()
    
    def get_ticks(self, symbol: str, start_time: datetime = None, 
                  end_time: datetime = None, limit: int = 1000) -> pd.DataFrame:
        """Retrieve tick data as DataFrame"""
        session = self.get_session()
        try:
            query = session.query(TickData).filter(TickData.symbol == symbol)
            
            if start_time:
                query = query.filter(TickData.timestamp >= start_time)
            if end_time:
                query = query.filter(TickData.timestamp <= end_time)
            
            query = query.order_by(TickData.timestamp.desc()).limit(limit)
            
            results = query.all()
            
            if not results:
                return pd.DataFrame()
            
            df = pd.DataFrame([{
                'timestamp': r.timestamp,
                'symbol': r.symbol,
                'price': r.price,
                'quantity': r.quantity,
                'trade_id': r.trade_id,
                'is_buyer_maker': r.is_buyer_maker
            } for r in results])
            
            return df.sort_values('timestamp')
            
        finally:
            session.close()
    
    # ==================== OHLC DATA OPERATIONS ====================
    
    def insert_ohlc(self, ohlc: Dict):
        """Insert OHLC data"""
        session = self.get_session()
        try:
            ohlc_obj = OHLCData(**ohlc)
            session.add(ohlc_obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting OHLC: {e}")
        finally:
            session.close()
    
    def get_ohlc(self, symbol: str, timeframe: str, 
                 start_time: datetime = None, limit: int = 1000) -> pd.DataFrame:
        """Retrieve OHLC data"""
        session = self.get_session()
        try:
            query = session.query(OHLCData).filter(
                OHLCData.symbol == symbol,
                OHLCData.timeframe == timeframe
            )
            
            if start_time:
                query = query.filter(OHLCData.timestamp >= start_time)
            
            query = query.order_by(OHLCData.timestamp.desc()).limit(limit)
            results = query.all()
            
            if not results:
                return pd.DataFrame()
            
            df = pd.DataFrame([{
                'timestamp': r.timestamp,
                'open': r.open,
                'high': r.high,
                'low': r.low,
                'close': r.close,
                'volume': r.volume,
                'trade_count': r.trade_count
            } for r in results])
            
            return df.sort_values('timestamp')
            
        finally:
            session.close()
    
    # ==================== ANALYTICS OPERATIONS ====================
    
    def insert_analytics(self, result: Dict):
        """Insert analytics result"""
        session = self.get_session()
        try:
            analytics_obj = AnalyticsResult(**result)
            session.add(analytics_obj)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting analytics: {e}")
        finally:
            session.close()
    
    def get_analytics(self, symbol: str, metric_name: str, 
                      limit: int = 100) -> pd.DataFrame:
        """Retrieve analytics results"""
        session = self.get_session()
        try:
            query = session.query(AnalyticsResult).filter(
                AnalyticsResult.symbol == symbol,
                AnalyticsResult.metric_name == metric_name
            ).order_by(AnalyticsResult.timestamp.desc()).limit(limit)
            
            results = query.all()
            
            if not results:
                return pd.DataFrame()
            
            df = pd.DataFrame([{
                'timestamp': r.timestamp,
                'value': r.metric_value,
                'extra_data': r.extra_data  # FIXED: Changed from 'metadata' to 'extra_data'
            } for r in results])
            
            return df.sort_values('timestamp')
            
        finally:
            session.close()
    
    # ==================== ALERT OPERATIONS ====================
    
    def create_alert(self, alert_config: Dict) -> int:
        """Create a new alert"""
        session = self.get_session()
        try:
            alert = Alert(**alert_config)
            session.add(alert)
            session.commit()
            alert_id = alert.id
            logger.info(f"Created alert {alert_id}")
            return alert_id
        finally:
            session.close()
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        session = self.get_session()
        try:
            return session.query(Alert).filter(Alert.is_active == True).all()
        finally:
            session.close()
    
    def update_alert_trigger(self, alert_id: int):
        """Update alert last triggered time"""
        session = self.get_session()
        try:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if alert:
                alert.last_triggered = datetime.utcnow()
                session.commit()
        finally:
            session.close()
    
    # ==================== CLEANUP OPERATIONS ====================
    
    def cleanup_old_data(self):
        """Remove old data based on retention policy"""
        session = self.get_session()
        try:
            # Clean old tick data
            tick_cutoff = datetime.utcnow() - timedelta(hours=config.TICK_DATA_RETENTION_HOURS)
            session.query(TickData).filter(TickData.timestamp < tick_cutoff).delete()
            
            # Clean old OHLC data
            ohlc_cutoff = datetime.utcnow() - timedelta(days=config.OHLC_DATA_RETENTION_DAYS)
            session.query(OHLCData).filter(OHLCData.timestamp < ohlc_cutoff).delete()
            
            session.commit()
            logger.info("Old data cleaned up")
        except Exception as e:
            session.rollback()
            logger.error(f"Error during cleanup: {e}")
        finally:
            session.close()