"""
Rolling correlation analysis for multiple assets
"""
import pandas as pd
import numpy as np
from typing import Dict, List

class CorrelationAnalyzer:
    @staticmethod
    def calculate_rolling_correlation(df1: pd.DataFrame, df2: pd.DataFrame,
                                     price_col: str = 'close',
                                     window: int = 50) -> pd.Series:
        """Calculate rolling correlation between two price series"""
        # Merge dataframes on timestamp
        merged = pd.merge(df1[['timestamp', price_col]],
                         df2[['timestamp', price_col]],
                         on='timestamp', suffixes=('_1', '_2'))
        
        corr = merged[f'{price_col}_1'].rolling(window=window).corr(
            merged[f'{price_col}_2']
        )
        corr.index = merged['timestamp']
        return corr
    
    @staticmethod
    def correlation_matrix(dfs: Dict[str, pd.DataFrame],
                          price_col: str = 'close') -> pd.DataFrame:
        """Create correlation matrix for multiple assets"""
        # Combine all price series
        combined = pd.DataFrame()
        for symbol, df in dfs.items():
            combined[symbol] = df.set_index('timestamp')[price_col]
        
        return combined.corr()