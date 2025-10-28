"""
Configuration Validator and Parameter Manager

FIXED: Added missing bollinger_pos_roc_period_minutes and volume_roc_period_minutes fields
to prevent startup TypeError when loading trading_settings.json
"""

from typing import Dict, Any, List, Tuple
from dataclasses import dataclass
import logging


@dataclass
class TradingConfig:
    """Validated trading configuration with type-safe parameters"""
    
    # Window parameters (must be positive integers)
    buy_period_minutes: int
    bb_length_minutes: int
    rsi_length_minutes: int
    price_roc_period_minutes: int
    obv_roc_period_minutes: int
    bollinger_pos_roc_period_minutes: int  # FIX: Added missing field
    volume_roc_period_minutes: int  # FIX: Added missing field
    squeeze_lookback_minutes: int  # FIX: Added missing field
    rsi_period_minutes: int
    bb_period_minutes: int
    trend_period_minutes: int
    data_points: int
    spike_window: int
    backtest_trade_cooldown_minutes: int
    live_trade_cooldown_minutes: int
    mfi_period_minutes: int  # MFI calculation period
    mfi_roc_period_minutes: int  # MFI ROC period
    adx_period_minutes: int  # ADX calculation period
    vwap_period_minutes: int  # VWAP band calculation period
    
    # Threshold parameters (floats)
    required_spikes: float
    analysis_interval_minutes: float
    timeframe_minutes: float
    spike_price_roc_z_threshold: float
    spike_rsi_roc_z_threshold: float
    spike_obv_roc_z_threshold: float
    spike_bollinger_pos_roc_z_threshold: float  # Bollinger Position ROC z-score threshold
    spike_percent_b_roc_z_threshold: float  # %B ROC z-score threshold (FUNCTIONAL)
    spike_vwap_roc_z_threshold: float  # VWAP ROC z-score threshold (FUNCTIONAL)
    spike_volume_roc_z_threshold: float  # Volume ROC z-score threshold
    spike_mfi_roc_z_threshold: float  # MFI ROC z-score threshold
    spike_price_z_threshold: float
    spike_rsi_high_threshold: float
    spike_rsi_low_threshold: float
    spike_obv_z_threshold: float
    spike_volume_z_threshold: float
    rsi_roc_threshold: float
    price_roc_threshold: float
    obv_roc_threshold: float
    equity_per_trade: float
    max_open_trades: float
    stop_loss_pct: float
    fibonacci_exit_level: float
    total_equity_available: float
    combo_signal_threshold: float
    high_prob_threshold: float
    medium_prob_threshold: float
    volume_spike_multiplier: float
    atr_spike_threshold: float
    spike_statistical_threshold: float
    spike_quality_threshold: float
    bb_mult: float
    adx_threshold: float  # ADX threshold level
    vwap_mult: float  # VWAP band multiplier (like bb_mult)
    spike_cooldown_stddev_threshold: float  # Standard deviation threshold for cooldown override
    buy_spike_min_quality: float  # Minimum quality score for buy spike detection
    buy_spike_min_magnitude: float  # Minimum magnitude for buy spike detection
    live_slippage_pct: float  # Slippage for live trading (default 0.1%)
    
    # Integer parameters for spike analysis
    spike_reuse_cooldown_minutes: int  # Cooldown period for spike reuse
    
    # Boolean flags
    day_trading_mode: bool  # Enable day trading optimizations
    require_spike_quality: bool
    require_buy_spike: bool  # Require buy spike detection for trade entry
    require_rsi_condition: bool
    require_price_condition: bool
    require_obv_condition: bool
    require_bollinger_condition: bool  # FIX: Added missing field
    require_volume_spike: bool
    require_atr_spike: bool
    enable_price_roc_spike: bool
    enable_rsi_roc_spike: bool
    enable_obv_roc_spike: bool
    enable_percent_b_roc_spike: bool  # %B spike detection toggle (FUNCTIONAL)
    enable_vwap_roc_spike: bool  # VWAP spike detection toggle (FUNCTIONAL)
    enable_mfi_roc_spike: bool  # MFI spike detection toggle
    enable_adx_indicator: bool  # ADX indicator toggle
    enable_percent_vwap_indicator: bool  # %VWAP indicator toggle
    use_ml_spikes: bool
    enable_cooldowns: bool  # Global cooldown enable/disable toggle


class ConfigValidator:
    """Validates and sanitizes trading configuration parameters"""
    
    # Parameters that must be positive integers
    INTEGER_PARAMS = [
        'buy_period_minutes', 'bb_length_minutes', 'rsi_length_minutes',
        'price_roc_period_minutes', 'obv_roc_period_minutes',
        'bollinger_pos_roc_period_minutes', 'volume_roc_period_minutes',  # FIX: Added missing fields
        'squeeze_lookback_minutes',  # FIX: Added missing field
        'rsi_period_minutes', 'bb_period_minutes',
        'trend_period_minutes', 'data_points', 'spike_window',
        'backtest_trade_cooldown_minutes', 'live_trade_cooldown_minutes',
        'mfi_period_minutes', 'mfi_roc_period_minutes',
        'adx_period_minutes', 'vwap_period_minutes',
        'spike_reuse_cooldown_minutes'  # FIX: Added missing field
    ]
    
    # Parameters that can legitimately be negative
    ALLOW_NEGATIVE = [
        'rsi_roc_threshold'
    ]
    
    # Valid ranges for parameters (min, max)
    PARAMETER_RANGES = {
        'buy_period_minutes': (1, 500),
        'bb_length_minutes': (1, 1440),
        'rsi_length_minutes': (1, 1440),
        'price_roc_period_minutes': (1, 500),
        'obv_roc_period_minutes': (1, 500),
        'bollinger_pos_roc_period_minutes': (1, 500),  # FIX: Added range
        'volume_roc_period_minutes': (1, 500),  # FIX: Added range
        'squeeze_lookback_minutes': (1, 2880),  # FIX: Added range (up to 2 days)
        'rsi_period_minutes': (1, 100),
        'bb_period_minutes': (1, 100),
        'trend_period_minutes': (1, 200),
        'data_points': (1, 1000),
        'spike_window': (1, 100),
        'backtest_trade_cooldown_minutes': (1, 60),
        'live_trade_cooldown_minutes': (1, 60),
        'mfi_period_minutes': (1, 100),
        'mfi_roc_period_minutes': (1, 100),
        'adx_period_minutes': (1, 100),
        'vwap_period_minutes': (1, 100),
    }
    
    # Valid ranges for threshold parameters (min, max)
    RATIO_THRESHOLD_RANGES = {
        'atr_spike_threshold': (0.1, 5.0),
        'spike_cooldown_stddev_threshold': (0.5, 10.0),  # Standard deviation threshold for cooldown override
    }
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.validation_warnings: List[str] = []
    
    def validate_config(self, params: Dict[str, Any]) -> bool:
        """
        Simple validation wrapper for diagnostics and testing.
        
        Args:
            params: Raw parameter dictionary
            
        Returns:
            True if config is valid, False otherwise
        """
        try:
            _, warnings = self.validate_and_convert(params)
            return True
        except Exception:
            return False
    
    def validate_and_convert(self, params: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """
        Validate and convert parameters to correct types.
        
        Args:
            params: Raw parameter dictionary (can be partial - missing fields filled with defaults)
            
        Returns:
            (TradingConfig, List of validation warnings)
        """
        self.validation_warnings = []
        
        # Start with complete defaults
        default_params = self._get_default_params()
        
        # Merge provided params over defaults
        converted_params = default_params.copy()
        converted_params.update(params)
        
        # MIGRATION: Remove legacy Stochastic parameters for backward compatibility
        if 'require_stoch_condition' in converted_params:
            stoch_was_enabled = converted_params['require_stoch_condition']
            converted_params['enable_adx_indicator'] = stoch_was_enabled
            converted_params['enable_percent_vwap_indicator'] = stoch_was_enabled
            self.validation_warnings.append(
                f"Migrated legacy 'require_stoch_condition' ({stoch_was_enabled}) to 'enable_adx_indicator' and 'enable_percent_vwap_indicator'"
            )
            del converted_params['require_stoch_condition']
        
        # Remove other legacy Stochastic parameters
        legacy_stoch_params = [
            'stoch_k_period_minutes', 'stoch_d_period_minutes',
            'stoch_k_min', 'stoch_d_min',
            'stoch_k_period', 'stoch_d_period'
        ]
        for legacy_param in legacy_stoch_params:
            if legacy_param in converted_params:
                self.validation_warnings.append(
                    f"Removed legacy Stochastic parameter: {legacy_param} (Stochastic indicator has been replaced with ADX and %VWAP)"
                )
                del converted_params[legacy_param]
        
        # MIGRATION: Rename root_spike parameters to buy_spike parameters
        # Only migrate if user actually provided legacy keys (check original params, not merged converted_params)
        legacy_to_new_mapping = {
            'require_root_spike': 'require_buy_spike',
            'root_spike_min_quality': 'buy_spike_min_quality',
            'root_spike_min_magnitude': 'buy_spike_min_magnitude'
        }
        
        for legacy_key, new_key in legacy_to_new_mapping.items():
            if legacy_key in params:  # Check user-supplied params, not merged defaults
                # Only migrate if the new key doesn't already exist (user hasn't updated yet)
                if new_key not in params:
                    converted_params[new_key] = params[legacy_key]
                    self.validation_warnings.append(
                        f"Migrated legacy '{legacy_key}' to '{new_key}' (value: {params[legacy_key]})"
                    )
                # Remove the legacy key from the converted params
                if legacy_key in converted_params:
                    del converted_params[legacy_key]
        
        # Convert and validate integer parameters
        for param_name in self.INTEGER_PARAMS:
            if param_name in converted_params:
                converted_params[param_name] = self._validate_integer_param(
                    param_name, converted_params[param_name]
                )
        
        # Validate float parameters (only check positivity for params that shouldn't be negative)
        for key, value in converted_params.items():
            if key not in self.INTEGER_PARAMS and isinstance(value, (int, float)):
                # Check ratio threshold ranges (0.1 - 5.0)
                if key in self.RATIO_THRESHOLD_RANGES:
                    min_val, max_val = self.RATIO_THRESHOLD_RANGES[key]
                    if value < min_val:
                        self.validation_warnings.append(
                            f"⚠️ {key} below minimum ({value} < {min_val}), set to {min_val}"
                        )
                        converted_params[key] = min_val
                    elif value > max_val:
                        self.validation_warnings.append(
                            f"⚠️ {key} above maximum ({value} > {max_val}), set to {max_val}"
                        )
                        converted_params[key] = max_val
                # Allow negative values for specific parameters
                elif value < 0 and key not in self.ALLOW_NEGATIVE:
                    self.validation_warnings.append(
                        f"⚠️ {key} was negative ({value}), set to 0"
                    )
                    converted_params[key] = 0.0
        
        # Validate percentage parameters (0-100 range)
        if 'stop_loss_pct' in converted_params:
            if not (0.1 <= converted_params['stop_loss_pct'] <= 50):
                self.validation_warnings.append("stop_loss_pct should be 0.1-50%")
                converted_params['stop_loss_pct'] = max(0.1, min(50, converted_params['stop_loss_pct']))
        
        # Validate cooldown logic
        if converted_params.get('live_trade_cooldown_minutes', 0) < 1:
            self.validation_warnings.append("live_trade_cooldown_minutes must be >= 1")
            converted_params['live_trade_cooldown_minutes'] = 1
        
        # Remove any legacy/backwards compatibility parameters before validation
        legacy_params_to_remove = ['require_root_spike', 'root_spike_min_quality', 'root_spike_min_magnitude']
        for legacy_param in legacy_params_to_remove:
            if legacy_param in converted_params:
                del converted_params[legacy_param]
        
        try:
            # Validate by creating TradingConfig object
            config = TradingConfig(**converted_params)
            # Return as dict for compatibility with main.py
            return converted_params, self.validation_warnings
        except Exception as e:
            self.logger.error(f"Configuration validation failed: {e}")
            raise ValueError(f"Invalid configuration: {e}")
    
    def _validate_integer_param(self, param_name: str, value: Any) -> int:
        """
        Validate and convert a parameter to a positive integer.
        
        Args:
            param_name: Parameter name
            value: Parameter value
            
        Returns:
            Validated integer value
        """
        # Convert to int
        try:
            int_value = int(float(value))
        except (ValueError, TypeError):
            self.validation_warnings.append(
                f"⚠️ {param_name} has invalid type ({type(value)}), defaulting to 1"
            )
            return 1
        
        # Ensure positive
        if int_value <= 0:
            self.validation_warnings.append(
                f"⚠️ {param_name} must be > 0 (was {int_value}), set to 1"
            )
            int_value = 1
        
        # Check range if defined
        if param_name in self.PARAMETER_RANGES:
            min_val, max_val = self.PARAMETER_RANGES[param_name]
            if int_value < min_val:
                self.validation_warnings.append(
                    f"⚠️ {param_name} below minimum ({int_value} < {min_val}), set to {min_val}"
                )
                int_value = min_val
            elif int_value > max_val:
                self.validation_warnings.append(
                    f"⚠️ {param_name} above maximum ({int_value} > {max_val}), set to {max_val}"
                )
                int_value = max_val
        
        return int_value
    
    def _get_default_params(self) -> Dict[str, Any]:
        """Get default parameter dictionary"""
        return {
            'buy_period_minutes': 60,
            'bb_length_minutes': 360,
            'rsi_length_minutes': 360,
            'price_roc_period_minutes': 60,
            'obv_roc_period_minutes': 60,
            'bollinger_pos_roc_period_minutes': 60,  # FIX: Added default
            'volume_roc_period_minutes': 60,  # FIX: Added default
            'squeeze_lookback_minutes': 1440,  # FIX: Added default (24 hours)
            'rsi_period_minutes': 3,
            'bb_period_minutes': 3,
            'trend_period_minutes': 20,
            'required_spikes': 2.0,
            'analysis_interval_minutes': 1.0,
            'timeframe_minutes': 1.0,
            'data_points': 16,
            'spike_price_roc_z_threshold': 2.0,
            'spike_rsi_roc_z_threshold': 2.0,
            'spike_obv_roc_z_threshold': 2.0,
            'spike_bollinger_pos_roc_z_threshold': 2.0,  # Bollinger Position ROC
            'spike_percent_b_roc_z_threshold': 2.0,  # %B ROC z-score threshold (FUNCTIONAL)
            'spike_vwap_roc_z_threshold': 2.0,  # VWAP ROC z-score threshold (FUNCTIONAL)
            'spike_volume_roc_z_threshold': 2.0,  # FIX: Added default
            'spike_mfi_roc_z_threshold': 2.0,  # MFI ROC z-score threshold
            'spike_price_z_threshold': 2.0,
            'spike_rsi_high_threshold': 70.0,
            'spike_rsi_low_threshold': 30.0,
            'spike_obv_z_threshold': 2.0,
            'spike_volume_z_threshold': 2.0,
            'rsi_roc_threshold': -0.5,
            'price_roc_threshold': 0.5,
            'obv_roc_threshold': 0.3,
            'equity_per_trade': 100.0,
            'max_open_trades': 2.0,
            'stop_loss_pct': 1.8,
            'fibonacci_exit_level': 5.0,  # Profit target percentage (whole number, e.g., 5 = 5%)
            'total_equity_available': 10000.0,
            'combo_signal_threshold': 0.7,
            'high_prob_threshold': 0.6,
            'medium_prob_threshold': 0.4,
            'volume_spike_multiplier': 1.5,
            'require_spike_quality': True,
            'require_buy_spike': False,  # Require buy spike detection (comprehensive buy decision)
            'require_rsi_condition': True,
            # Backwards compatibility
            'require_root_spike': False,
            'require_price_condition': True,
            'require_obv_condition': True,
            'require_bollinger_condition': True,  # FIX: Added default
            'require_volume_spike': True,
            'require_atr_spike': False,
            'atr_spike_threshold': 1.3,
            'enable_price_roc_spike': True,
            'enable_rsi_roc_spike': True,
            'enable_obv_roc_spike': True,
            'enable_percent_b_roc_spike': True,  # %B spike detection enabled (FUNCTIONAL)
            'enable_vwap_roc_spike': True,  # VWAP spike detection enabled (FUNCTIONAL)
            'enable_mfi_roc_spike': True,  # MFI spike detection enabled
            'spike_statistical_threshold': 2.0,
            'spike_quality_threshold': 0.6,
            'spike_window': 5,
            'use_ml_spikes': False,
            'bb_mult': 1.75,
            'backtest_trade_cooldown_minutes': 5,
            'live_trade_cooldown_minutes': 5,
            'mfi_period_minutes': 14,  # MFI period (standard is 14)
            'mfi_roc_period_minutes': 5,  # MFI ROC period
            'adx_period_minutes': 14,  # ADX period (standard is 14)
            'vwap_period_minutes': 20,  # VWAP band period
            'adx_threshold': 25.0,  # ADX threshold level
            'vwap_mult': 2.0,  # VWAP band multiplier (like bb_mult)
            'spike_cooldown_stddev_threshold': 2.0,  # Standard deviations higher required to override cooldown
            'buy_spike_min_quality': 0.7,  # Minimum quality score for buy spike detection
            'buy_spike_min_magnitude': 2.5,  # Minimum magnitude for buy spike detection
            'spike_reuse_cooldown_minutes': 10,  # Cooldown period for spike reuse
            'live_slippage_pct': 0.1,  # Slippage for live trading (0.1%)
            'day_trading_mode': False,  # Day trading optimizations disabled by default
            # Backwards compatibility
            'root_spike_min_quality': 0.7,
            'root_spike_min_magnitude': 2.5,
            'enable_adx_indicator': True,  # ADX indicator enabled by default
            'enable_percent_vwap_indicator': True,  # %VWAP indicator enabled by default
            'enable_cooldowns': True  # Cooldowns enabled by default
        }
    
    def apply_day_trading_mode(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Apply day trading optimizations to parameters"""
        day_trading_overrides = {
            'timeframe_minutes': 1,
            'buy_period_minutes': 15,
            'bb_length_minutes': 20,
            'rsi_length_minutes': 14,
            'price_roc_period_minutes': 3,
            'obv_roc_period_minutes': 5,
            'squeeze_lookback_minutes': 30,
            'spike_window': 10,
            'spike_price_roc_z_threshold': 1.5,
            'spike_rsi_roc_z_threshold': 1.5,
            'spike_obv_roc_z_threshold': 1.5,
            'spike_percent_b_roc_z_threshold': 1.5,
            'spike_vwap_roc_z_threshold': 1.5,
            'spike_quality_threshold': 0.5,
            'buy_spike_min_quality': 0.6,
            'buy_spike_min_magnitude': 2.0,
            'stop_loss_pct': 1.0,
            'fibonacci_exit_level': 2.5,
            'equity_per_trade': 500.0,
            'max_open_trades': 1,
            'backtest_trade_cooldown_minutes': 2,
            'live_trade_cooldown_minutes': 3,
            'spike_reuse_cooldown_minutes': 5,
            'rsi_roc_threshold': -0.3,
            'price_roc_threshold': 0.3,
            'obv_roc_threshold': 0.2,
            'require_spike_quality': True,
            'require_rsi_condition': True,
            'require_price_condition': True,
            'require_obv_condition': False,
            'require_bollinger_condition': False,
            'require_volume_spike': True,
            'enable_adx_indicator': False,
            'enable_percent_vwap_indicator': True,
            'require_atr_spike': False,
            'atr_spike_threshold': 1.2,
        }
        updated_params = params.copy()
        updated_params.update(day_trading_overrides)
        return updated_params
    
    def get_default_config(self) -> TradingConfig:
        """Get default configuration with safe values"""
        default_params = self._get_default_params()
        config, _ = self.validate_and_convert(default_params)
        return config


if __name__ == '__main__':
    validator = ConfigValidator()
    
    # Test with problematic parameters
    test_params = {
        'spike_window': 5.0,  # Float instead of int
        'data_points': 16.0,  # Float instead of int
        'rsi_period_minutes': 0,  # Invalid (must be > 0)
        'buy_period_minutes': -5,  # Negative
        'bb_length_minutes': 360.0,
        'require_spike_quality': True
    }
    
    print("Testing configuration validator...")
    try:
        config, warnings = validator.validate_and_convert(test_params)
        print(f"✓ Configuration validated successfully")
        print(f"  spike_window: {config['spike_window']} (type: {type(config['spike_window'])})")
        print(f"  data_points: {config['data_points']} (type: {type(config['data_points'])})")
        
        if warnings:
            print(f"\n⚠️ Validation warnings:")
            for warning in warnings:
                print(f"  {warning}")
    except Exception as e:
        print(f"✗ Validation failed: {e}")
