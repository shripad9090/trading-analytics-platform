"""
ADF test for stationarity
"""
from statsmodels.tsa.stattools import adfuller
import pandas as pd

class StationarityTester:
    @staticmethod
    def adf_test(series: pd.Series, significance_level: float = 0.05) -> Dict:
        """
        Perform Augmented Dickey-Fuller test
        
        Null Hypothesis: Series has unit root (non-stationary)
        Alternative: Series is stationary
        """
        result = adfuller(series.dropna(), autolag='AIC')
        
        return {
            'adf_statistic': result[0],
            'p_value': result[1],
            'used_lag': result[2],
            'n_observations': result[3],
            'critical_values': result[4],
            'is_stationary': result[1] < significance_level,
            'interpretation': (
                'Series is stationary' if result[1] < significance_level
                else 'Series is non-stationary'
            )
        }