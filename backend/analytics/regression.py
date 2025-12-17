"""
Regression analytics for pairs trading and hedge ratio calculation
"""
import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
from scipy import stats
from sklearn.linear_model import LinearRegression, HuberRegressor, TheilSenRegressor
from loguru import logger


class RegressionAnalyzer:
    """Performs regression analysis for pairs trading"""
    
    @staticmethod
    def ols_regression(x: pd.Series, y: pd.Series) -> Dict:
        """
        Perform Ordinary Least Squares regression
        
        Args:
            x: Independent variable (e.g., price of stock A)
            y: Dependent variable (e.g., price of stock B)
        
        Returns:
            Dictionary containing regression results
        """
        # Remove NaN values
        valid_idx = ~(x.isna() | y.isna())
        x_clean = x[valid_idx].values.reshape(-1, 1)
        y_clean = y[valid_idx].values
        
        if len(x_clean) < 2:
            return {}
        
        # Fit OLS model
        model = LinearRegression()
        model.fit(x_clean, y_clean)
        
        # Predictions and residuals
        y_pred = model.predict(x_clean)
        residuals = y_clean - y_pred
        
        # R-squared
        ss_res = np.sum(residuals ** 2)
        ss_tot = np.sum((y_clean - np.mean(y_clean)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        # Standard error and t-statistic
        n = len(x_clean)
        dof = n - 2  # degrees of freedom
        
        if dof > 0:
            mse = ss_res / dof
            var_beta = mse / np.sum((x_clean - np.mean(x_clean)) ** 2)
            std_error = np.sqrt(var_beta)
            t_stat = model.coef_[0] / std_error if std_error != 0 else 0
            p_value = 2 * (1 - stats.t.cdf(abs(t_stat), dof))
        else:
            std_error = 0
            p_value = 1
        
        return {
            'hedge_ratio': float(model.coef_[0]),
            'intercept': float(model.intercept_),
            'r_squared': float(r_squared),
            'p_value': float(p_value),
            'std_error': float(std_error),
            'n_observations': int(n),
            'residuals': residuals
        }
    
    @staticmethod
    def huber_regression(x: pd.Series, y: pd.Series, epsilon: float = 1.35) -> Dict:
        """Perform Huber robust regression"""
        valid_idx = ~(x.isna() | y.isna())
        x_clean = x[valid_idx].values.reshape(-1, 1)
        y_clean = y[valid_idx].values
        
        if len(x_clean) < 2:
            return {}
        
        model = HuberRegressor(epsilon=epsilon, max_iter=1000)
        model.fit(x_clean, y_clean)
        
        y_pred = model.predict(x_clean)
        residuals = y_clean - y_pred
        
        ss_res = np.sum(residuals ** 2)
        ss_tot = np.sum((y_clean - np.mean(y_clean)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        return {
            'hedge_ratio': float(model.coef_[0]),
            'intercept': float(model.intercept_),
            'r_squared': float(r_squared),
            'n_observations': int(len(x_clean)),
            'method': 'Huber',
            'residuals': residuals
        }
    
    @staticmethod
    def theil_sen_regression(x: pd.Series, y: pd.Series) -> Dict:
        """Perform Theil-Sen robust regression"""
        valid_idx = ~(x.isna() | y.isna())
        x_clean = x[valid_idx].values.reshape(-1, 1)
        y_clean = y[valid_idx].values
        
        if len(x_clean) < 2:
            return {}
        
        model = TheilSenRegressor(random_state=42)
        model.fit(x_clean, y_clean)
        
        y_pred = model.predict(x_clean)
        residuals = y_clean - y_pred
        
        ss_res = np.sum(residuals ** 2)
        ss_tot = np.sum((y_clean - np.mean(y_clean)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        return {
            'hedge_ratio': float(model.coef_[0]),
            'intercept': float(model.intercept_),
            'r_squared': float(r_squared),
            'n_observations': int(len(x_clean)),
            'method': 'TheilSen',
            'residuals': residuals
        }