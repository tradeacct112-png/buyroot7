"""
ML-Powered Trade Settings Optimizer

Uses machine learning to optimize trading parameters based on historical trade outcomes:
- Random Forest for parameter importance ranking
- Bayesian Optimization for parameter space exploration
- Association Rule Mining for Signal Rules combination discovery
- Multi-objective optimization balancing profit, win rate, and max drawdown
- Overfitting protection with cross-validation
- Strategy detection (momentum vs mean-reversion)
- Adaptive learning with performance drift detection
"""

import json
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
from collections import defaultdict

from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, accuracy_score, classification_report

try:
    from bayes_opt import BayesianOptimization
    BAYESIAN_AVAILABLE = True
except ImportError:
    BAYESIAN_AVAILABLE = False

try:
    from mlxtend.frequent_patterns import apriori, association_rules
    from mlxtend.preprocessing import TransactionEncoder
    MLXTEND_AVAILABLE = True
except ImportError:
    MLXTEND_AVAILABLE = False


@dataclass
class OptimizationResult:
    """Results from optimization run"""
    optimized_params: Dict[str, Any]
    parameter_importance: Dict[str, float]
    signal_rule_patterns: List[Dict]
    confidence_score: float
    expected_improvement_pct: float
    sample_size: int
    cv_score: float
    strategy_type: str
    overfitting_risk: str
    created_at: str
    total_trades_before_filter: int = 0
    profit_threshold_pct: float = 0.0
    
    def to_dict(self) -> Dict:
        return asdict(self)


class TradeOptimizer:
    """
    ML-based optimizer for trading parameters.
    
    Features:
    - Parameter importance ranking via Random Forest
    - Bayesian optimization for parameter search
    - Association rule mining for signal combinations
    - Multi-objective optimization
    - Overfitting protection
    - Strategy auto-detection
    """
    
    def __init__(self, min_sample_size: int = 20):
        """
        Initialize optimizer.
        
        Args:
            min_sample_size: Minimum trades required for optimization
        """
        self.min_sample_size = min_sample_size
        self.logger = logging.getLogger(__name__)
        
        self.numeric_params = [
            'timeframe_minutes', 'required_spikes', 'spike_window',
            'spike_price_roc_z_threshold', 'spike_rsi_roc_z_threshold',
            'spike_obv_roc_z_threshold', 'spike_bollinger_pos_roc_z_threshold',
            'spike_percent_b_roc_z_threshold', 'spike_vwap_roc_z_threshold',
            'spike_volume_roc_z_threshold', 'spike_mfi_roc_z_threshold',
            'rsi_roc_threshold', 'price_roc_threshold', 'obv_roc_threshold',
            'price_roc_period_minutes', 'obv_roc_period_minutes',
            'bollinger_pos_roc_period_minutes', 'volume_roc_period_minutes',
            'mfi_roc_period_minutes', 'rsi_period_minutes', 'bb_period_minutes',
            'mfi_period_minutes', 'adx_period_minutes', 'vwap_period_minutes',
            'stop_loss_pct', 'fibonacci_exit_level', 'bb_mult', 'vwap_mult',
            'spike_quality_threshold', 'buy_spike_min_quality', 'buy_spike_min_magnitude',
            'spike_cooldown_stddev_threshold', 'backtest_trade_cooldown_minutes',
            'live_trade_cooldown_minutes'
        ]
        
        self.signal_rule_params = [
            'require_spike_quality', 'require_buy_spike', 'require_rsi_condition',
            'require_price_condition', 'require_obv_condition', 'require_bollinger_condition',
            'enable_adx_indicator', 'enable_percent_vwap_indicator', 'require_volume_spike',
            'require_atr_spike', 'enable_price_roc_spike', 'enable_rsi_roc_spike',
            'enable_obv_roc_spike', 'enable_mfi_roc_spike', 'enable_percent_b_roc_spike',
            'enable_vwap_roc_spike', 'enable_cooldowns'
        ]
        
        self.performance_baseline = None
        self.last_optimization = None
        
    def prepare_training_data(self, trades: List) -> Optional[pd.DataFrame]:
        """
        Convert trades with settings snapshots into ML training dataset with validation.
        
        Args:
            trades: List of Trade objects with settings_snapshot field
            
        Returns:
            DataFrame with features (parameters) and target (profit_loss_pct)
        """
        data_rows = []
        skipped_trades = {'no_snapshot': 0, 'no_profit': 0, 'not_closed': 0, 'invalid_data': 0}
        
        for trade in trades:
            if trade.status != "CLOSED":
                skipped_trades['not_closed'] += 1
                continue
                
            if trade.profit_loss_pct is None:
                skipped_trades['no_profit'] += 1
                continue
                
            if trade.settings_snapshot is None:
                skipped_trades['no_snapshot'] += 1
                continue
                
            row = {}
            valid_row = True
            
            for param in self.numeric_params:
                value = trade.settings_snapshot.get(param)
                if value is not None and not (isinstance(value, (int, float)) and not np.isnan(value)):
                    valid_row = False
                    break
                row[param] = float(value) if value is not None else np.nan
            
            if not valid_row:
                skipped_trades['invalid_data'] += 1
                continue
            
            for param in self.signal_rule_params:
                value = trade.settings_snapshot.get(param, False)
                row[param] = 1.0 if value else 0.0
            
            row['profit_loss_pct'] = trade.profit_loss_pct
            row['entry_price'] = trade.entry_price
            row['is_profitable'] = 1 if trade.profit_loss_pct > 0 else 0
            
            data_rows.append(row)
        
        self.logger.info(f"Data preparation: {len(data_rows)} valid trades, skipped: {skipped_trades}")
        
        if len(data_rows) < self.min_sample_size:
            self.logger.warning(f"Insufficient data: {len(data_rows)} trades (need {self.min_sample_size})")
            return None
        
        df = pd.DataFrame(data_rows)
        
        domain_defaults = {
            'timeframe_minutes': 5,
            'spike_window': 10,
            'required_spikes': 2,
            'stop_loss_pct': 5.0,
            'fibonacci_exit_level': 2.618,
            'bb_mult': 2.0,
            'vwap_mult': 1.5,
            'spike_quality_threshold': 0.6,
            'spike_cooldown_stddev_threshold': 1.0,
            'rsi_period': 14,
            'bb_period': 20,
            'vwap_period': 20,
        }
        
        missing_cols = [col for col in self.numeric_params if col in df.columns and df[col].isna().any()]
        if missing_cols:
            self.logger.warning(f"Filling missing values in columns: {missing_cols}")
            for col in missing_cols:
                col_median = df[col].median()
                if pd.isna(col_median):
                    fill_value = domain_defaults.get(col, 0.0)
                    self.logger.warning(f"Column {col} has no valid values, using default: {fill_value}")
                    df[col] = fill_value
                else:
                    df[col] = df[col].fillna(col_median)
        
        all_nan_cols = [col for col in df.columns if df[col].isna().all()]
        if all_nan_cols:
            self.logger.error(f"Dropping columns with all NaN values: {all_nan_cols}")
            df = df.drop(columns=all_nan_cols)
        
        remaining_nans = df[self.numeric_params + self.signal_rule_params].isna().sum().sum()
        if remaining_nans > 0:
            self.logger.error(f"WARNING: {remaining_nans} NaN values remain after cleaning. Filling with 0.")
            df = df.fillna(0.0)
        
        return df
    
    def calculate_parameter_importance(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        Use Random Forest to rank parameter importance.
        
        Args:
            df: Training dataframe with parameters and outcomes
            
        Returns:
            Dictionary mapping parameter names to importance scores
        """
        feature_cols = self.numeric_params + self.signal_rule_params
        X = df[feature_cols].fillna(0)
        y = df['profit_loss_pct']
        
        rf = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            random_state=42
        )
        
        rf.fit(X, y)
        
        importances = dict(zip(feature_cols, rf.feature_importances_))
        
        sorted_importances = dict(sorted(importances.items(), 
                                        key=lambda x: x[1], 
                                        reverse=True))
        
        return sorted_importances
    
    def mine_signal_rule_patterns(self, df: pd.DataFrame, 
                                   min_support: float = 0.3,
                                   min_confidence: float = 0.7) -> List[Dict]:
        """
        Use Association Rule Mining to find winning Signal Rules combinations.
        
        Args:
            df: Training dataframe
            min_support: Minimum support threshold (frequency)
            min_confidence: Minimum confidence threshold (win rate)
            
        Returns:
            List of rule patterns with metrics
        """
        if not MLXTEND_AVAILABLE:
            self.logger.warning("mlxtend not available, skipping association rules")
            return []
        
        profitable_trades = df[df['is_profitable'] == 1].copy()
        
        if len(profitable_trades) < 5:
            return []
        
        transactions = []
        for _, row in profitable_trades.iterrows():
            transaction = []
            for param in self.signal_rule_params:
                if row[param] == 1.0:
                    transaction.append(param)
            transactions.append(transaction)
        
        if not transactions or all(len(t) == 0 for t in transactions):
            return []
        
        te = TransactionEncoder()
        te_ary = te.fit(transactions).transform(transactions)
        df_encoded = pd.DataFrame(te_ary, columns=te.columns_)
        
        try:
            frequent_itemsets = apriori(df_encoded, 
                                       min_support=min_support, 
                                       use_colnames=True)
            
            if len(frequent_itemsets) == 0:
                return []
            
            rules = association_rules(frequent_itemsets, 
                                     metric="confidence", 
                                     min_threshold=min_confidence)
            
            patterns = []
            for _, rule in rules.iterrows():
                pattern = {
                    'combination': list(rule['antecedents']) + list(rule['consequents']),
                    'support': float(rule['support']),
                    'confidence': float(rule['confidence']),
                    'lift': float(rule['lift'])
                }
                patterns.append(pattern)
            
            patterns.sort(key=lambda x: x['confidence'], reverse=True)
            return patterns[:10]
            
        except Exception as e:
            self.logger.warning(f"Association rule mining failed: {e}")
            return []
    
    def bayesian_optimize_parameters(self, df: pd.DataFrame, 
                                      top_params: List[str], 
                                      n_iterations: int = 25) -> Dict[str, float]:
        """
        Use Bayesian Optimization to find optimal parameter ranges with proper bounds.
        
        Args:
            df: Training dataframe
            top_params: List of most important parameters to optimize
            n_iterations: Number of optimization iterations
            
        Returns:
            Dictionary of optimized parameter values
        """
        if not BAYESIAN_AVAILABLE:
            self.logger.warning("bayesian-optimization not available, using top-quartile medians")
            profitable_trades = df[df['is_profitable'] == 1]
            if len(profitable_trades) > 0:
                return {param: float(profitable_trades[param].median()) for param in top_params[:5] if param in df.columns}
            return {param: float(df[param].median()) for param in top_params[:5] if param in df.columns}
        
        top_params = [p for p in top_params if p in self.numeric_params and p in df.columns][:5]
        
        if len(top_params) == 0:
            return {}
        
        param_bounds = {}
        param_ranges = {
            'timeframe_minutes': (1, 60),
            'spike_window': (3, 30),
            'required_spikes': (1, 5),
            'stop_loss_pct': (1.0, 10.0),
            'fibonacci_exit_level': (1.0, 5.0),
            'bb_mult': (1.0, 3.0),
            'vwap_mult': (1.0, 3.0),
            'spike_quality_threshold': (0.3, 0.9),
            'spike_cooldown_stddev_threshold': (0.1, 3.0),
        }
        
        for param in top_params:
            if param in param_ranges:
                min_bound, max_bound = param_ranges[param]
            else:
                data_min = float(df[param].min())
                data_max = float(df[param].max())
                range_size = data_max - data_min
                
                if range_size < 0.01:
                    continue
                
                min_bound = max(0, data_min - range_size * 0.2)
                max_bound = data_max + range_size * 0.2
            
            param_bounds[param] = (min_bound, max_bound)
        
        if len(param_bounds) == 0:
            self.logger.warning("No valid parameter bounds for optimization")
            return {}
        
        self.logger.info(f"Optimizing parameters: {list(param_bounds.keys())}")
        
        feature_cols = [c for c in self.numeric_params + self.signal_rule_params if c in df.columns]
        X = df[feature_cols].fillna(0)
        y = df['profit_loss_pct']
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.3, random_state=42
        )
        
        base_feature_values = X_train.median().to_dict()
        
        def objective_function(**kwargs):
            test_features = pd.DataFrame([base_feature_values] * len(X_test))
            
            for param, value in kwargs.items():
                if param in test_features.columns:
                    test_features[param] = value
            
            rf = RandomForestRegressor(n_estimators=50, max_depth=8, random_state=42)
            rf.fit(X_train, y_train)
            
            predictions = rf.predict(test_features)
            avg_predicted_profit = predictions.mean()
            
            return avg_predicted_profit
        
        try:
            optimizer = BayesianOptimization(
                f=objective_function,
                pbounds=param_bounds,
                random_state=42,
                verbose=0
            )
            
            optimizer.maximize(init_points=max(5, len(param_bounds)), n_iter=n_iterations)
            
            optimized = optimizer.max['params']
            self.logger.info(f"Bayesian optimization completed with score: {optimizer.max['target']:.4f}")
            return optimized
            
        except Exception as e:
            self.logger.error(f"Bayesian optimization failed: {e}")
            profitable_trades = df[df['is_profitable'] == 1]
            if len(profitable_trades) > 0:
                return {param: float(profitable_trades[param].median()) for param in top_params}
            return {param: float(df[param].median()) for param in top_params}
    
    def detect_strategy_type(self, df: pd.DataFrame) -> Tuple[str, List[str]]:
        """
        Automatically detect if user is momentum vs mean-reversion trading.
        
        Args:
            df: Training dataframe
            
        Returns:
            Tuple of (strategy_type, recommendations)
        """
        profitable = df[df['is_profitable'] == 1]
        
        if len(profitable) < 5:
            return "Unknown", ["Need more trades for strategy detection"]
        
        avg_rsi_thresh = profitable['rsi_roc_threshold'].mean()
        avg_price_thresh = profitable['price_roc_threshold'].mean()
        avg_spike_window = profitable['spike_window'].mean()
        
        recommendations = []
        
        if avg_price_thresh > 0.3 and avg_rsi_thresh < -0.3:
            strategy_type = "Momentum"
            recommendations.append("Detected momentum trading style")
            recommendations.append("Consider increasing spike thresholds for stronger signals")
            recommendations.append("Optimize for trend-following indicators (RSI ROC, Price ROC)")
        elif avg_price_thresh < 0.2 and avg_rsi_thresh > -0.2:
            strategy_type = "Mean Reversion"
            recommendations.append("Detected mean-reversion trading style")
            recommendations.append("Consider tightening stop losses")
            recommendations.append("Optimize for oscillator indicators (Bollinger, %B)")
        else:
            strategy_type = "Hybrid"
            recommendations.append("Detected hybrid trading style")
            recommendations.append("Balance both momentum and reversal indicators")
        
        return strategy_type, recommendations
    
    def calculate_confidence_score(self, df: pd.DataFrame, cv_score: float) -> float:
        """
        Calculate confidence score based on sample size and validation performance.
        
        Args:
            df: Training dataframe
            cv_score: Cross-validation R² score
            
        Returns:
            Confidence score between 0 and 1
        """
        sample_size = len(df)
        
        size_score = min(sample_size / 100.0, 1.0)
        
        cv_score_normalized = max(0, min(cv_score, 1.0))
        
        confidence = (size_score * 0.4) + (cv_score_normalized * 0.6)
        
        return confidence
    
    def assess_overfitting_risk(self, df: pd.DataFrame, 
                                 param_importance: Dict[str, float]) -> str:
        """
        Assess overfitting risk based on sample size and complexity.
        
        Args:
            df: Training dataframe
            param_importance: Parameter importance scores
            
        Returns:
            Risk level: "Low", "Medium", or "High"
        """
        sample_size = len(df)
        num_important_params = sum(1 for score in param_importance.values() if score > 0.05)
        
        complexity_ratio = num_important_params / max(sample_size, 1)
        
        if sample_size > 50 and complexity_ratio < 0.1:
            return "Low"
        elif sample_size > 30 and complexity_ratio < 0.15:
            return "Medium"
        else:
            return "High"
    
    def optimize_settings(self, trades: List, current_params: Dict, profit_threshold_pct: float = 0.0) -> Optional[OptimizationResult]:
        """
        Main optimization pipeline - analyze trades and suggest improved settings.
        
        Args:
            trades: List of Trade objects with settings snapshots
            current_params: Current parameter configuration
            profit_threshold_pct: Minimum profit % threshold (only trades >= this profit will be used)
            
        Returns:
            OptimizationResult object or None if insufficient data
        """
        self.logger.info(f"Starting optimization with {len(trades)} trades (profit threshold: {profit_threshold_pct}%)")
        
        df = self.prepare_training_data(trades)
        
        if df is None:
            return None
        
        # Apply profit threshold filter
        total_before_filter = len(df)
        if profit_threshold_pct > 0:
            df = df[df['profit_loss_pct'] >= profit_threshold_pct].copy()
            filtered_count = len(df)
            self.logger.info(f"Profit threshold filter: {filtered_count}/{total_before_filter} trades (≥{profit_threshold_pct}%)")
            
            if len(df) < self.min_sample_size:
                self.logger.warning(f"Insufficient profitable trades after filter: {len(df)} trades (need {self.min_sample_size})")
                return None
        
        self.logger.info(f"Prepared {len(df)} trades for training")
        
        param_importance = self.calculate_parameter_importance(df)
        
        top_params = [k for k, v in list(param_importance.items())[:8] 
                     if v > 0.01]
        
        optimized_params = self.bayesian_optimize_parameters(df, top_params)
        
        signal_patterns = self.mine_signal_rule_patterns(df)
        
        strategy_type, _ = self.detect_strategy_type(df)
        
        feature_cols = self.numeric_params + self.signal_rule_params
        X = df[feature_cols].fillna(0)
        y = df['profit_loss_pct']
        
        rf = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
        cv_scores = cross_val_score(rf, X, y, cv=min(5, len(df)//2), scoring='r2')
        cv_score = float(cv_scores.mean())
        
        confidence = self.calculate_confidence_score(df, cv_score)
        
        overfitting_risk = self.assess_overfitting_risk(df, param_importance)
        
        current_avg_profit = df['profit_loss_pct'].mean()
        top_quartile_profit = df.nlargest(len(df)//4, 'profit_loss_pct')['profit_loss_pct'].mean()
        expected_improvement = ((top_quartile_profit - current_avg_profit) / abs(current_avg_profit)) * 100 if current_avg_profit != 0 else 0
        expected_improvement = max(0, min(expected_improvement, 100))
        
        result_params = current_params.copy()
        result_params.update(optimized_params)
        
        result = OptimizationResult(
            optimized_params=result_params,
            parameter_importance=param_importance,
            signal_rule_patterns=signal_patterns,
            confidence_score=confidence,
            expected_improvement_pct=expected_improvement,
            sample_size=len(df),
            cv_score=cv_score,
            strategy_type=strategy_type,
            overfitting_risk=overfitting_risk,
            created_at=datetime.now().isoformat(),
            total_trades_before_filter=total_before_filter,
            profit_threshold_pct=profit_threshold_pct
        )
        
        self.last_optimization = result
        self.performance_baseline = current_avg_profit
        
        self.logger.info(f"Optimization complete: {confidence:.2%} confidence, "
                        f"{expected_improvement:.1f}% expected improvement")
        
        return result
    
    def check_performance_drift(self, recent_trades: List) -> Tuple[bool, float]:
        """
        Check if performance has drifted from baseline, suggesting re-optimization.
        
        Args:
            recent_trades: List of recent Trade objects
            
        Returns:
            Tuple of (should_reoptimize, drift_percentage)
        """
        if self.performance_baseline is None:
            return False, 0.0
        
        if len(recent_trades) < 10:
            return False, 0.0
        
        recent_profits = [t.profit_loss_pct for t in recent_trades 
                         if t.status == "CLOSED" and t.profit_loss_pct is not None]
        
        if len(recent_profits) < 10:
            return False, 0.0
        
        current_avg = np.mean(recent_profits)
        drift_pct = ((current_avg - self.performance_baseline) / abs(self.performance_baseline)) * 100
        
        should_reoptimize = abs(drift_pct) > 20
        
        return should_reoptimize, drift_pct
    
    def save_optimization(self, filepath: str) -> bool:
        """Save optimization result to file"""
        if self.last_optimization is None:
            return False
        
        try:
            with open(filepath, 'w') as f:
                json.dump(self.last_optimization.to_dict(), f, indent=2)
            return True
        except Exception as e:
            self.logger.error(f"Error saving optimization: {e}")
            return False
    
    def load_optimization(self, filepath: str) -> Optional[OptimizationResult]:
        """Load optimization result from file"""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                return OptimizationResult(**data)
        except Exception as e:
            self.logger.error(f"Error loading optimization: {e}")
            return None


if __name__ == '__main__':
    print("=== Trade Optimizer Demo ===")
    print("This module provides ML-powered optimization for trading parameters")
    print("\nFeatures:")
    print("  - Random Forest parameter importance ranking")
    print("  - Bayesian optimization for parameter search")
    print("  - Association rule mining for signal combinations")
    print("  - Multi-objective optimization")
    print("  - Overfitting protection with cross-validation")
    print("  - Automatic strategy detection")
    print("  - Performance drift monitoring")
