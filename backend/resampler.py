"""
Resampler service - converts tick data to OHLC at different timeframes
FIXED: Corrected pandas resampling syntax
"""
import asyncio
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List
from loguru import logger
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
from backend.data_storage import DatabaseManager


class ResamplerService:
    """
    Resamples tick data into OHLC bars for multiple timeframes
    Runs as a background service
    """
    
    def __init__(self, db_manager: DatabaseManager, symbols: List[str]):
        """
        Initialize resampler
        
        Args:
            db_manager: Database manager instance
            symbols: List of symbols to resample
        """
        self.db = db_manager
        self.symbols = symbols
        self.timeframes = config.TIMEFRAMES
        self.is_running = False
        self.last_processed = {}  # Track last processed timestamp per symbol/timeframe
    
    def _resample_ticks_to_ohlc(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """
        Resample tick data to OHLC bars
        
        Args:
            df: DataFrame with tick data (columns: timestamp, price, quantity)
            timeframe: Timeframe string ('1s', '1m', '5m')
        
        Returns:
            DataFrame with OHLC data
        """
        if df.empty:
            return pd.DataFrame()
        
        try:
            # Make a copy to avoid modifying original
            df = df.copy()
            
            # Ensure timestamp is datetime
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Set timestamp as index
            df = df.set_index('timestamp').sort_index()
            
            # Determine resample rule
            timeframe_seconds = self.timeframes[timeframe]
            if timeframe_seconds < 60:
                resample_rule = f'{timeframe_seconds}s'  # Use lowercase 's'
            elif timeframe_seconds < 3600:
                resample_rule = f'{timeframe_seconds // 60}min'
            else:
                resample_rule = f'{timeframe_seconds // 3600}H'
            
            # Resample - FIXED: Use .agg() correctly
            resampled = df['price'].resample(resample_rule)
            
            ohlc = pd.DataFrame({
                'open': resampled.first(),
                'high': resampled.max(),
                'low': resampled.min(),
                'close': resampled.last()
            })
            
            # Add volume and trade count
            ohlc['volume'] = df['quantity'].resample(resample_rule).sum()
            ohlc['trade_count'] = df['price'].resample(resample_rule).count()
            
            # Remove rows with NaN (incomplete bars)
            ohlc = ohlc.dropna()
            
            # Reset index to get timestamp as column
            ohlc = ohlc.reset_index()
            
            return ohlc
            
        except Exception as e:
            logger.error(f"Error in _resample_ticks_to_ohlc: {e}")
            return pd.DataFrame()
    
    async def _process_symbol_timeframe(self, symbol: str, timeframe: str):
        """
        Process resampling for a specific symbol and timeframe
        """
        try:
            # Determine time range to fetch
            last_processed = self.last_processed.get(f"{symbol}_{timeframe}")
            
            if last_processed:
                start_time = last_processed
            else:
                # First run - get last hour of data
                start_time = datetime.utcnow() - timedelta(hours=1)
            
            end_time = datetime.utcnow()
            
            # Fetch tick data
            df = await asyncio.to_thread(
                self.db.get_ticks,
                symbol=symbol,
                start_time=start_time,
                end_time=end_time,
                limit=10000
            )
            
            if df.empty:
                return
            
            # Resample to OHLC
            ohlc_df = self._resample_ticks_to_ohlc(df, timeframe)
            
            if ohlc_df.empty:
                return
            
            # Store OHLC bars
            for _, row in ohlc_df.iterrows():
                ohlc_data = {
                    'timestamp': row['timestamp'],
                    'symbol': symbol,
                    'timeframe': timeframe,
                    'open': float(row['open']),
                    'high': float(row['high']),
                    'low': float(row['low']),
                    'close': float(row['close']),
                    'volume': float(row['volume']),
                    'trade_count': int(row['trade_count'])
                }
                
                await asyncio.to_thread(
                    self.db.insert_ohlc,
                    ohlc_data
                )
            
            # Update last processed timestamp
            self.last_processed[f"{symbol}_{timeframe}"] = ohlc_df['timestamp'].max()
            
            logger.debug(
                f"Resampled {len(ohlc_df)} bars for {symbol} @ {timeframe}"
            )
            
        except Exception as e:
            logger.error(f"Error resampling {symbol} @ {timeframe}: {e}")
    
    async def _resample_loop(self):
        """Main resampling loop"""
        logger.info("Starting resampler loop")
        
        while self.is_running:
            try:
                # Process each symbol and timeframe
                tasks = []
                for symbol in self.symbols:
                    for timeframe in self.timeframes.keys():
                        tasks.append(
                            self._process_symbol_timeframe(symbol, timeframe)
                        )
                
                # Run all resampling tasks concurrently
                await asyncio.gather(*tasks, return_exceptions=True)
                
                # Sleep based on smallest timeframe
                min_timeframe = min(self.timeframes.values())
                await asyncio.sleep(min_timeframe)
                
            except Exception as e:
                logger.error(f"Error in resample loop: {e}")
                await asyncio.sleep(5)
    
    async def start(self):
        """Start the resampler service"""
        logger.info("Starting resampler service")
        self.is_running = True
        await self._resample_loop()
    
    async def stop(self):
        """Stop the resampler service"""
        logger.info("Stopping resampler service")
        self.is_running = False
    
    def add_symbol(self, symbol: str):
        """Add a new symbol to resample"""
        if symbol not in self.symbols:
            self.symbols.append(symbol)
            logger.info(f"Added symbol to resampler: {symbol}")
    
    def remove_symbol(self, symbol: str):
        """Remove a symbol from resampling"""
        if symbol in self.symbols:
            self.symbols.remove(symbol)
            # Clean up tracking
            for timeframe in self.timeframes.keys():
                key = f"{symbol}_{timeframe}"
                if key in self.last_processed:
                    del self.last_processed[key]
            logger.info(f"Removed symbol from resampler: {symbol}")
    
    def get_ohlc_data(self, symbol: str, timeframe: str, 
                      lookback_minutes: int = 60) -> pd.DataFrame:
        """
        Get OHLC data for a symbol and timeframe
        
        Args:
            symbol: Trading symbol
            timeframe: Timeframe string
            lookback_minutes: How many minutes of data to retrieve
        
        Returns:
            DataFrame with OHLC data
        """
        start_time = datetime.utcnow() - timedelta(minutes=lookback_minutes)
        
        df = self.db.get_ohlc(
            symbol=symbol,
            timeframe=timeframe,
            start_time=start_time,
            limit=1000
        )
        
        return df


# Utility functions for manual resampling
def resample_dataframe(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """
    Utility function to resample any tick DataFrame
    Can be used for uploaded CSV data
    """
    if df.empty or 'timestamp' not in df.columns or 'price' not in df.columns:
        return pd.DataFrame()
    
    df = df.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp').sort_index()
    
    # Determine resample rule
    timeframe_map = {
        '1s': '1s', '1m': '1min', '5m': '5min',
        '15m': '15min', '1h': '1H', '4h': '4H', '1d': '1D'
    }
    
    rule = timeframe_map.get(timeframe, timeframe)
    
    # Resample
    resampled = df['price'].resample(rule)
    
    ohlc = pd.DataFrame({
        'open': resampled.first(),
        'high': resampled.max(),
        'low': resampled.min(),
        'close': resampled.last()
    })
    
    if 'quantity' in df.columns:
        ohlc['volume'] = df['quantity'].resample(rule).sum()
    
    ohlc['trade_count'] = df['price'].resample(rule).count()
    
    return ohlc.dropna().reset_index()


# Test runner
async def main():
    """Test the resampler"""
    db = DatabaseManager()
    resampler = ResamplerService(
        db_manager=db,
        symbols=config.DEFAULT_SYMBOLS
    )
    
    try:
        await resampler.start()
    except KeyboardInterrupt:
        await resampler.stop()


if __name__ == "__main__":
    asyncio.run(main())