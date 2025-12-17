"""
Spread and Z-Score analytics for pairs trading
"""
import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
from loguru import logger


class SpreadZScoreAnalyzer:
    """Analyzes spreads and calculates z-scores for pairs trading"""
    
    @staticmethod
    def calculate_spread(price1: pd.Series, price2: pd.Series,
                        hedge_ratio: float = 1.0, intercept: float = 0.0) -> pd.Series:
        """
        Calculate spread between two price series
        
        Spread = price2 - (hedge_ratio * price1 + intercept)
        
        Args:
            price1: First price series
            price2: Second price series
            hedge_ratio: Hedge ratio from regression (default 1.0)
            intercept: Intercept from regression (default 0.0)
        
        Returns:
            Series with spread values
        """
        spread = price2 - (hedge_ratio * price1 + intercept)
        return spread
    
    @staticmethod
    def calculate_zscore(spread: pd.Series, window: int = 20) -> pd.Series:
        """
        Calculate rolling z-score of spread
        
        Z-score = (spread - rolling_mean) / rolling_std
        
        Args:
            spread: Spread series
            window: Rolling window for mean and std calculation
        
        Returns:
            Series with z-score values
        """
        if spread.empty or len(spread) < window:
            return pd.Series()
        
        rolling_mean = spread.rolling(window=window).mean()
        rolling_std = spread.rolling(window=window).std()
        
        # Avoid division by zero
        zscore = (spread - rolling_mean) / rolling_std.replace(0, np.nan)
        
        return zscore
    
    @staticmethod
    def calculate_spread_stats(spread: pd.Series, window: int = 20) -> Dict:
        """
        Calculate statistics for spread
        
        Returns:
            Dictionary with spread statistics
        """
        if spread.empty:
            return {}
        
        recent_spread = spread.tail(window)
        
        stats = {
            'current': float(spread.iloc[-1]) if len(spread) > 0 else 0,
            'mean': float(recent_spread.mean()),
            'std': float(recent_spread.std()),
            'min': float(recent_spread.min()),
            'max': float(recent_spread.max()),
            'median': float(recent_spread.median()),
        }
        
        # Add percentiles
        stats['q25'] = float(recent_spread.quantile(0.25))
        stats['q75'] = float(recent_spread.quantile(0.75))
        
        return stats
    
    @staticmethod
    def calculate_zscore_stats(zscore: pd.Series) -> Dict:
        """
        Calculate statistics for z-score
        
        Returns:
            Dictionary with z-score statistics and signals
        """
        if zscore.empty:
            return {}
        
        current_zscore = zscore.iloc[-1] if not zscore.isna().iloc[-1] else 0
        
        stats = {
            'current': float(current_zscore),
            'mean': float(zscore.mean()),
            'std': float(zscore.std()),
            'min': float(zscore.min()),
            'max': float(zscore.max()),
        }
        
        # Trading signals based on z-score
        stats['signal'] = 'neutral'
        stats['signal_strength'] = abs(current_zscore)
        
        if current_zscore > 2:
            stats['signal'] = 'short_spread'  # Spread is too high
            stats['signal_description'] = f'Z-score {current_zscore:.2f} > 2: Consider shorting spread'
        elif current_zscore < -2:
            stats['signal'] = 'long_spread'   # Spread is too low
            stats['signal_description'] = f'Z-score {current_zscore:.2f} < -2: Consider longing spread'
        elif abs(current_zscore) < 0.5:
            stats['signal'] = 'exit'          # Near mean
            stats['signal_description'] = f'Z-score {current_zscore:.2f} near 0: Consider exiting'
        else:
            stats['signal_description'] = f'Z-score {current_zscore:.2f}: No strong signal'
        
        # Mean reversion indicators
        stats['is_extreme'] = abs(current_zscore) > 2
        stats['is_reverting'] = False
        
        if len(zscore) > 1:
            prev_zscore = zscore.iloc[-2]
            if not pd.isna(prev_zscore):
                # Check if moving toward mean
                stats['is_reverting'] = abs(current_zscore) < abs(prev_zscore)
        
        return stats
    
    @staticmethod
    def calculate_rolling_zscore_stats(spread: pd.Series, window: int = 20,
                                      lookback: int = 100) -> pd.DataFrame:
        """
        Calculate rolling z-score and related statistics
        
        Returns:
            DataFrame with timestamp, spread, zscore, and statistics
        """
        if spread.empty or len(spread) < window:
            return pd.DataFrame()
        
        # Limit to lookback period
        if len(spread) > lookback:
            spread = spread.tail(lookback)
        
        zscore = SpreadZScoreAnalyzer.calculate_zscore(spread, window)
        
        result = pd.DataFrame({
            'spread': spread,
            'zscore': zscore
        })
        
        # Add rolling mean and std of spread
        result['spread_mean'] = spread.rolling(window=window).mean()
        result['spread_std'] = spread.rolling(window=window).std()
        
        # Add upper and lower bands (±2 std)
        result['upper_band'] = result['spread_mean'] + 2 * result['spread_std']
        result['lower_band'] = result['spread_mean'] - 2 * result['spread_std']
        
        # Add signals
        result['signal'] = 'neutral'
        result.loc[result['zscore'] > 2, 'signal'] = 'short'
        result.loc[result['zscore'] < -2, 'signal'] = 'long'
        result.loc[result['zscore'].abs() < 0.5, 'signal'] = 'exit'
        
        return result
    
    @staticmethod
    def detect_mean_reversion_opportunities(zscore: pd.Series,
                                           entry_threshold: float = 2.0,
                                           exit_threshold: float = 0.5) -> pd.DataFrame:
        """
        Detect mean reversion trading opportunities based on z-score
        
        Args:
            zscore: Z-score series
            entry_threshold: Z-score threshold for entry (default ±2)
            exit_threshold: Z-score threshold for exit (default ±0.5)
        
        Returns:
            DataFrame with trade signals
        """
        if zscore.empty:
            return pd.DataFrame()
        
        signals = pd.DataFrame(index=zscore.index)
        signals['zscore'] = zscore
        signals['position'] = 0  # 0: flat, 1: long, -1: short
        
        current_position = 0
        positions = []
        
        for i, z in enumerate(zscore):
            if pd.isna(z):
                positions.append(current_position)
                continue
            
            # Entry signals
            if current_position == 0:
                if z > entry_threshold:
                    current_position = -1  # Short spread
                elif z < -entry_threshold:
                    current_position = 1   # Long spread
            
            # Exit signals
            elif current_position != 0:
                if abs(z) < exit_threshold:
                    current_position = 0   # Close position
            
            positions.append(current_position)
        
        signals['position'] = positions
        signals['entry'] = signals['position'].diff() != 0
        signals['exit'] = (signals['position'] == 0) & (signals['position'].shift(1) != 0)
        
        return signals
    
    @staticmethod
    def calculate_half_life(spread: pd.Series) -> Dict:
        """
        Calculate half-life of mean reversion
        Indicates how quickly spread reverts to mean
        
        Uses Ornstein-Uhlenbeck process:
        Δspread = θ(μ - spread) + noise
        
        Returns:
            Dictionary with half_life in bars and related metrics
        """
        if spread.empty or len(spread) < 10:
            return {}
        
        spread_lag = spread.shift(1)
        spread_diff = spread - spread_lag
        
        # Remove NaN values
        valid_idx = ~(spread_lag.isna() | spread_diff.isna())
        spread_lag_clean = spread_lag[valid_idx]
        spread_diff_clean = spread_diff[valid_idx]
        
        if len(spread_lag_clean) < 10:
            return {}
        
        # Regression: Δspread ~ spread_lag
        from sklearn.linear_model import LinearRegression
        model = LinearRegression()
        model.fit(spread_lag_clean.values.reshape(-1, 1), spread_diff_clean.values)
        
        theta = -model.coef_[0]  # Mean reversion speed
        
        if theta <= 0:
            return {
                'half_life': np.inf,
                'theta': float(theta),
                'interpretation': 'No mean reversion detected'
            }
        
        half_life = np.log(2) / theta
        
        return {
            'half_life': float(half_life),
            'theta': float(theta),
            'interpretation': f'Spread reverts to mean in ~{half_life:.1f} bars'
        }
    
    @staticmethod
    def generate_trading_summary(spread: pd.Series, zscore: pd.Series,
                                window: int = 20) -> Dict:
        """
        Generate comprehensive trading summary
        
        Returns:
            Dictionary with all relevant metrics for trading decision
        """
        summary = {}
        
        # Spread stats
        summary['spread'] = SpreadZScoreAnalyzer.calculate_spread_stats(spread, window)
        
        # Z-score stats
        summary['zscore'] = SpreadZScoreAnalyzer.calculate_zscore_stats(zscore)
        
        # Half-life
        summary['mean_reversion'] = SpreadZScoreAnalyzer.calculate_half_life(spread)
        
        # Recent volatility
        recent_spread = spread.tail(window)
        summary['volatility'] = {
            'recent_std': float(recent_spread.std()),
            'recent_range': float(recent_spread.max() - recent_spread.min()),
        }
        
        # Overall recommendation
        zscore_current = summary['zscore'].get('current', 0)
        half_life = summary['mean_reversion'].get('half_life', np.inf)
        
        if abs(zscore_current) > 2 and half_life < 100:
            summary['recommendation'] = 'strong_signal'
            summary['recommendation_text'] = (
                f"Strong mean reversion opportunity (|z|={abs(zscore_current):.2f}, "
                f"half-life={half_life:.1f})"
            )
        elif abs(zscore_current) > 1.5:
            summary['recommendation'] = 'moderate_signal'
            summary['recommendation_text'] = f"Moderate signal (|z|={abs(zscore_current):.2f})"
        else:
            summary['recommendation'] = 'no_signal'
            summary['recommendation_text'] = f"No strong signal (|z|={abs(zscore_current):.2f})"
        
        return summary


# Example usage
def example():
    """Example of spread and z-score analysis"""
    # Generate sample data
    np.random.seed(42)
    n = 200
    
    # Two cointegrated series
    x = np.random.randn(n).cumsum() + 50
    y = 1.5 * x + 10 + np.random.randn(n) * 5  # Mean-reverting spread
    
    price1 = pd.Series(x)
    price2 = pd.Series(y)
    
    analyzer = SpreadZScoreAnalyzer()
    
    # Calculate spread (using hedge ratio of 1.5)
    spread = analyzer.calculate_spread(price1, price2, hedge_ratio=1.5, intercept=10)
    
    # Calculate z-score
    zscore = analyzer.calculate_zscore(spread, window=20)
    
    # Get trading summary
    summary = analyzer.generate_trading_summary(spread, zscore)
    
    print("Trading Summary:")
    print(f"  Current Z-score: {summary['zscore']['current']:.2f}")
    print(f"  Signal: {summary['zscore']['signal']}")
    print(f"  Half-life: {summary['mean_reversion'].get('half_life', 'N/A'):.2f}")
    print(f"  Recommendation: {summary['recommendation_text']}")


if __name__ == "__main__":
    example()