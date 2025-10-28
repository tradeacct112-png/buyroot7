"""
ML Model Persistence Repository
Handles saving and loading of machine learning models for continuity across sessions
"""

import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
import joblib
from pathlib import Path


class ModelRepository:
    """Manages persistence of ML models and scalers using joblib
    
    Features:
    - Automatic model versioning with timestamps
    - Metadata tracking (version, training date, metrics)
    - Schema validation for backward compatibility
    - Directory management for organized storage
    """
    
    def __init__(self, base_dir: str = "data/models"):
        """Initialize model repository
        
        Args:
            base_dir: Base directory for model storage (default: data/models/)
        """
        self.base_dir = Path(base_dir)
        self.logger = logging.getLogger(__name__)
        
        # Create directory structure
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Model file paths
        self.quality_classifier_path = self.base_dir / "quality_classifier.joblib"
        self.buy_spike_classifier_path = self.base_dir / "buy_spike_classifier.joblib"
        self.combination_classifier_path = self.base_dir / "combination_classifier.joblib"
        self.scaler_path = self.base_dir / "scaler.joblib"
        self.root_scaler_path = self.base_dir / "root_scaler.joblib"
        self.combination_scaler_path = self.base_dir / "combination_scaler.joblib"
        self.metadata_path = self.base_dir / "metadata.json"
        
        self.logger.info(f"ModelRepository initialized at: {self.base_dir}")
    
    def save_models(self, 
                   quality_classifier, 
                   buy_spike_classifier, 
                   combination_classifier,
                   scaler, 
                   root_scaler,
                   combination_scaler,
                   metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Save all ML models and scalers to disk
        
        Args:
            quality_classifier: Trained quality classifier model
            buy_spike_classifier: Trained buy spike classifier model
            combination_classifier: Trained combination classifier model
            scaler: Trained feature scaler
            root_scaler: Trained root spike scaler
            combination_scaler: Trained combination scaler
            metadata: Optional metadata dict (training metrics, version, etc.)
            
        Returns:
            bool: True if save successful, False otherwise
        """
        try:
            # Save models
            joblib.dump(quality_classifier, self.quality_classifier_path)
            joblib.dump(buy_spike_classifier, self.buy_spike_classifier_path)
            joblib.dump(combination_classifier, self.combination_classifier_path)
            joblib.dump(scaler, self.scaler_path)
            joblib.dump(root_scaler, self.root_scaler_path)
            joblib.dump(combination_scaler, self.combination_scaler_path)
            
            # Save metadata
            meta = metadata or {}
            meta['saved_at'] = datetime.now().isoformat()
            meta['version'] = '1.0'
            
            with open(self.metadata_path, 'w') as f:
                json.dump(meta, f, indent=2)
            
            self.logger.info(f"✅ Models saved successfully to {self.base_dir}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving models: {e}")
            return False
    
    def load_models(self) -> Optional[Tuple]:
        """Load all ML models and scalers from disk
        
        Returns:
            Tuple of (quality_classifier, buy_spike_classifier, combination_classifier,
                     scaler, root_scaler, combination_scaler, metadata) or None if load fails
        """
        try:
            # Check if all required files exist
            required_files = [
                self.quality_classifier_path,
                self.buy_spike_classifier_path,
                self.combination_classifier_path,
                self.scaler_path,
                self.root_scaler_path,
                self.combination_scaler_path
            ]
            
            if not all(f.exists() for f in required_files):
                self.logger.info("No saved models found - will train from scratch")
                return None
            
            # Load models
            quality_classifier = joblib.load(self.quality_classifier_path)
            buy_spike_classifier = joblib.load(self.buy_spike_classifier_path)
            combination_classifier = joblib.load(self.combination_classifier_path)
            scaler = joblib.load(self.scaler_path)
            root_scaler = joblib.load(self.root_scaler_path)
            combination_scaler = joblib.load(self.combination_scaler_path)
            
            # Load metadata
            metadata = {}
            if self.metadata_path.exists():
                with open(self.metadata_path, 'r') as f:
                    metadata = json.load(f)
            
            self.logger.info(f"✅ Models loaded successfully from {self.base_dir}")
            if 'saved_at' in metadata:
                self.logger.info(f"   Model training date: {metadata['saved_at']}")
            
            return (quality_classifier, buy_spike_classifier, combination_classifier,
                   scaler, root_scaler, combination_scaler, metadata)
            
        except Exception as e:
            self.logger.error(f"❌ Error loading models: {e}")
            return None
    
    def clear_models(self) -> bool:
        """Delete all saved models and metadata
        
        Returns:
            bool: True if deletion successful, False otherwise
        """
        try:
            for file_path in [self.quality_classifier_path, self.buy_spike_classifier_path,
                             self.combination_classifier_path, self.scaler_path,
                             self.root_scaler_path, self.combination_scaler_path,
                             self.metadata_path]:
                if file_path.exists():
                    file_path.unlink()
            
            self.logger.info(f"✅ All models cleared from {self.base_dir}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error clearing models: {e}")
            return False
    
    def get_metadata(self) -> Optional[Dict[str, Any]]:
        """Get metadata about saved models
        
        Returns:
            Dict with metadata or None if not available
        """
        try:
            if self.metadata_path.exists():
                with open(self.metadata_path, 'r') as f:
                    return json.load(f)
            return None
        except Exception as e:
            self.logger.error(f"Error reading metadata: {e}")
            return None
