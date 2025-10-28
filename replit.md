# SpikeTrade - Sophisticated Spike Trading Application

## Overview
SpikeTrade is a machine learning-powered trading signal analysis system designed to identify and act on market spikes. Its core purpose is to generate intelligent trading signals by filtering out noise and preventing multiple trades from the same market event through a standard deviation-based cooldown override. The application aims to provide a robust, configurable, and performance-optimized platform for both day trading and swing trading strategies.

## Recent Changes (October 28, 2025)

### AI Optimizer Fixes - October 28, 2025
- **🐛 Fixed min_strength_increase_pct Error**: Removed obsolete `min_strength_increase_pct` parameter from all configuration files
  - This parameter was redundant (functionality covered by `spike_cooldown_stddev_threshold`)
  - Removed from: `trading_settings.json`, `settings_presets.json`, and `main.py`
  - Prevents configuration validation errors on startup
  
- **✅ Fixed GUI Slider Update Issue**: Fixed `apply_optimized_settings()` to properly refresh UI widgets
  - Changed from rounding format `f"{value:.2f}"` to full precision `str(value)` 
  - Preserves exact optimized parameters (e.g., 0.017 stays as 0.017, not rounded to 0.02)
  - Added `self.root.update_idletasks()` to force immediate GUI refresh
  - Sliders and entry fields now visually update when optimized settings are applied
  
- **📊 Added Comprehensive Logging**: End-to-end parameter tracing from AI Optimizer to Backtesting Engine
  - `apply_optimized_settings()` logs 7 steps: params update, GUI widgets, signal rules, strategy calculator, spike analyzer, GUI refresh, settings save
  - `BacktestEngine.run_backtest()` logs all critical parameters received for validation
  - Enables debugging of optimization loop to verify parameters flow correctly
  - Sample parameters logged for verification
  
- **✅ All Validation Tests Pass**: Dependencies, modules, and MFI calculation verified

## User Preferences
- Conservative approach to spike filtering (avoid false positives)
- Comprehensive logging for debugging and analysis
- Configuration-driven behavior (avoid hard-coded values)
- Machine learning enhanced when training data available

## System Architecture

### UI/UX Decisions
The application features a Tkinter GUI with a modern popup-style interface for the Analytics tab. Metrics are clickable, leading to detailed dialogs. Data is presented in TreeViews with color-coding (e.g., green for high-quality spikes, red for low). UI components like buttons are minimalist for performance. GUI performance has been optimized by reducing update frequencies, simplifying styling, and throttling chart updates.

### Technical Implementations
- **ML Model Persistence**: The `ModelRepository` class handles saving and loading trained RandomForest classifiers and StandardScaler models using `joblib` for efficient serialization. Models are stored in `data/models/` and auto-load on startup and auto-save after training.
- **AI Integration Layer**: A `GeminiAdvisor` service stub is in place for future integration with the Google Gemini API (Firebase AI Logic) to facilitate AI-powered settings optimization.
- **Performance Optimizations**: Reduced GUI update frequencies, optimized chart rendering (max 100 data points, `draw_idle()`, static grid/legend), migrated data structures to NumPy-backed `CircularBuffer` for time-series data, and implemented incremental TreeView updates.
- **Day Trading Mode**: Provides aggressive intraday settings with adaptive `spike_window`, reduced warmup, 1-min candles, tight risk management, short cooldowns, relaxed spike thresholds, and focused indicators.
- **Spike Detection & Filtering**:
    - **Root Spike Detection**: Requires positive price momentum (`price_roc > 0`) and utilizes RandomForest ML models for quality, root spike, and combination detection.
    - **Buy Spike Configuration**: Configurable parameters for minimum quality and magnitude.
    - **Piggyback Prevention**: Configurable `spike_reuse_cooldown_minutes` and `spike_cooldown_stddev_threshold` prevent re-trading the same spike.
    - **Spike Cooldown Override**: Requires new spikes to exceed previous ones by a configurable standard deviation threshold (z-score comparison) to prevent duplicate trades.
    - **Prototypical Spike System**: Maintains rolling statistics (mean, stddev of last 100 spikes) for each symbol/spike_type pair.
- **AI-Powered Settings Optimizer**: A comprehensive ML-based parameter optimization system that uses backtest results as the primary data source. It captures complete parameter snapshots for ML training, utilizes Random Forest for parameter importance, Bayesian Optimization for efficient parameter space exploration, and Association Rule Mining for discovering winning Signal Rules combinations. It considers multiple objectives (profit, win rate, risk), includes overfitting protection, and features an adaptive learning mode for performance drift detection. A dedicated GUI tab ("🤖 AI Optimizer") displays confidence scores, expected improvement, and allows one-click application of optimized settings.
- **Configuration System**: A centralized `config_validator.py` handles validation, type safety, range validation, and legacy parameter migration for all trading parameters, externalized in `trading_settings.json`.

### Feature Specifications
- **Trading Signal Analysis**: Uses machine learning to analyze market spikes for trading signals.
- **Intelligent Spike Filtering**: Prevents over-trading on market spikes.
- **Day/Swing Trading Modes**: Supports different trading styles with optimized parameter sets.
- **Comprehensive Notifications**: Provides detailed signal information including all 8 ROC metrics (Price, RSI, OBV, MFI, Bollinger Position, Percent B, VWAP, Volume) and raw indicator values in Windows toast notifications.
- **Intra-Day Backtesting**: Allows backtesting within a single day using near-real-time data including extended hours trading.

### System Design Choices
- **Modularity**: Core components include `config_validator`, `spike_analyzer`, `questrade_client`, `spike_labeler`, and `trade_tracker`.
- **Configuration-Driven**: All critical trading parameters are externalized in `trading_settings.json`.
- **ML Integration**: RandomForest classifiers are used for spike detection and quality gating.
- **Windows Desktop Application**: Designed to run locally on Windows with Python 3.11+ using Tkinter for the GUI.

## External Dependencies
- **Python Libraries**: `numpy`, `pandas`, `scikit-learn`, `matplotlib`, `requests`, `yfinance`, `Pillow`, `joblib`, `bayesian-optimization`, `scikit-optimize`, `mlxtend`
- **Package Manager**: `uv` for Python dependency management
- **Broker API**: Questrade (`questrade_client.py`)
- **Future Integrations**: Google Gemini API / Firebase AI Logic (placeholder ready in `src/gemini_advisor.py`)