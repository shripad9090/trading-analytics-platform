"""
Statistical analytics for price data
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from loguru import logger


class StatisticsCalculator:
    """Calculates various statistical metrics for price data"""
    
    @staticmethod
    def calculate_basic_stats(df: pd.DataFrame, price_col: str = 'close') -> Dict:
        """
        Calculate basic statistical metrics
        
        Args:
            df: DataFrame with price data
            price_col: Column name for price
        
        Returns:
            Dictionary with statistics
        """
        if df.empty or price_col not in df.columns:
            return {}
        
        prices = df[price_col].dropna()
        
        if len(prices) < 2:
            return {}
        
        stats = {
            'mean': float(prices.mean()),
            'median': float(prices.median()),
            'std': float(prices.std()),
            'min': float(prices.min()),
            'max': float(prices.max()),
            'range': float(prices.max() - prices.min()),
            'count': int(len(prices)),
            'last': float(prices.iloc[-1]),
            'first': float(prices.iloc[0]),
        }
        
        # Percentiles
        stats['q25'] = float(prices.quantile(0.25))
        stats['q75'] = float(prices.quantile(0.75))
        stats['iqr'] = stats['q75'] - stats['q25']
        
        # Coefficient of variation
        if stats['mean'] != 0:
            stats['cv'] = stats['std'] / stats['mean']
        
        return stats
    
    @staticmethod
    def calculate_returns(df: pd.DataFrame, price_col: str = 'close', 
                         periods: int = 1) -> pd.Series:
        """
        Calculate percentage returns
        
        Args:
            df: DataFrame with price data
            price_col: Column name for price
            periods: Number of periods for return calculation
        
        Returns:
            Series with returns
        """
        if df.empty or price_col not in df.columns:
            return pd.Series()
        
        prices = df[price_col]
        returns = prices.pct_change(periods=periods)
        
        return returns
    
    @staticmethod
    def calculate_log_returns(df: pd.DataFrame, price_col: str = 'close',
                             periods: int = 1) -> pd.Series:
        """Calculate logarithmic returns"""
        if df.empty or price_col not in df.columns:
            return pd.Series()
        
        prices = df[price_col]
        log_returns = np.log(prices / prices.shift(periods))
        
        return log_returns
    
    @staticmethod
    def calculate_volatility(df: pd.DataFrame, price_col: str = 'close',
                            window: int = 20, annualize: bool = True) -> pd.Series:
        """
        Calculate rolling volatility
        
        Args:
            df: DataFrame with price data
            price_col: Column name for price
            window: Rolling window size
            annualize: Whether to annualize volatility (assumes daily data)
        
        Returns:
            Series with volatility
        """
        returns = StatisticsCalculator.calculate_returns(df, price_col)
        
        if returns.empty:
            return pd.Series()
        
        volatility = returns.rolling(window=window).std()
        
        if annualize:
            # Annualization factor (sqrt of trading periods per year)
            # Assuming 252 trading days for daily data
            volatility = volatility * np.sqrt(252)
        
        return volatility
    
    @staticmethod
    def calculate_rolling_stats(df: pd.DataFrame, price_col: str = 'close',
                               window: int = 20) -> pd.DataFrame:
        """
        Calculate rolling statistics
        
        Returns DataFrame with:
        - rolling_mean
        - rolling_std
        - rolling_min
        - rolling_max
        - upper_band (mean + 2*std)
        - lower_band (mean - 2*std)
        """
        if df.empty or price_col not in df.columns:
            return pd.DataFrame()
        
        prices = df[price_col]
        
        result = pd.DataFrame(index=df.index)
        result['rolling_mean'] = prices.rolling(window=window).mean()
        result['rolling_std'] = prices.rolling(window=window).std()
        result['rolling_min'] = prices.rolling(window=window).min()
        result['rolling_max'] = prices.rolling(window=window).max()
        
        # Bollinger Bands
        result['upper_band'] = result['rolling_mean'] + 2 * result['rolling_std']
        result['lower_band'] = result['rolling_mean'] - 2 * result['rolling_std']
        
        return result
    
    @staticmethod
    def calculate_volume_stats(df: pd.DataFrame, volume_col: str = 'volume',
                              window: int = 20) -> Dict:
        """
        Calculate volume statistics
        
        Returns dictionary with:
        - avg_volume: Average volume
        - volume_std: Volume standard deviation
        - current_volume: Latest volume
        - volume_ratio: Current volume / average volume
        """
        if df.empty or volume_col not in df.columns:
            return {}
        
        volume = df[volume_col].dropna()
        
        if len(volume) < 2:
            return {}
        
        avg_volume = volume.rolling(window=min(window, len(volume))).mean().iloc[-1]
        current_volume = volume.iloc[-1]
        
        stats = {
            'avg_volume': float(avg_volume),
            'volume_std': float(volume.std()),
            'current_volume': float(current_volume),
            'volume_ratio': float(current_volume / avg_volume) if avg_volume > 0 else 0,
            'total_volume': float(volume.sum()),
        }
        
        return stats