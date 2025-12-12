# plugin_manager.py
import importlib
import inspect
import json
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
import numpy as np

# Base plugin interface
class EmbeddingPlugin(ABC):
    """Base class for embedding plugins"""
    
    @abstractmethod
    def get_name(self) -> str:
        """Return plugin name"""
        pass
    
    @abstractmethod
    def get_version(self) -> str:
        """Return plugin version"""
        pass
    
    @abstractmethod
    def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize the plugin with configuration"""
        pass
    
    @abstractmethod
    def get_embedding(self, text: str) -> np.ndarray:
        """Generate embedding for given text"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if plugin dependencies are available"""
        pass
    
    @abstractmethod
    def get_embedding_dimension(self) -> int:
        """Return the dimension of embeddings produced"""
        pass

# PyTorch Plugin Implementation
class PyTorchEmbeddingPlugin(EmbeddingPlugin):
    """PyTorch-based embedding plugin using sentence transformers"""
    
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.device = None
        self.model_name = "sentence-transformers/all-MiniLM-L6-v2"
        
    def get_name(self) -> str:
        return "PyTorch Sentence Transformers"
    
    def get_version(self) -> str:
        return "1.0.0"
    
    def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize PyTorch model"""
        try:
            import torch
            from sentence_transformers import SentenceTransformer
            
            # Set device
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
            
            # Load model
            model_name = config.get('model_name', self.model_name)
            self.model = SentenceTransformer(model_name)
            self.model.to(self.device)
            
            logging.info(f"PyTorch plugin initialized with model: {model_name} on {self.device}")
            return True
            
        except ImportError as e:
            logging.warning(f"PyTorch dependencies not available: {e}")
            return False
        except Exception as e:
            logging.error(f"PyTorch plugin initialization failed: {e}")
            return False
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Generate embedding using PyTorch model"""
        if self.model is None:
            raise RuntimeError("Plugin not initialized")
        
        try:
            # Generate embedding
            embedding = self.model.encode([text], convert_to_tensor=False)
            return embedding[0].reshape(1, -1)
        except Exception as e:
            logging.error(f"PyTorch embedding generation failed: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if PyTorch dependencies are available"""
        try:
            import torch
            import sentence_transformers
            return True
        except ImportError:
            return False
    
    def get_embedding_dimension(self) -> int:
        return 384  # all-MiniLM-L6-v2 dimension

# TensorFlow Plugin Implementation
class TensorFlowEmbeddingPlugin(EmbeddingPlugin):
    """TensorFlow-based embedding plugin using Universal Sentence Encoder"""
    
    def __init__(self):
        self.model = None
        self.model_url = "https://tfhub.dev/google/universal-sentence-encoder/4"
        
    def get_name(self) -> str:
        return "TensorFlow Universal Sentence Encoder"
    
    def get_version(self) -> str:
        return "1.0.0"
    
    def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize TensorFlow model"""
        try:
            import tensorflow as tf
            import tensorflow_hub as hub
            
            # Suppress TF warnings
            tf.get_logger().setLevel('ERROR')
            
            # Load Universal Sentence Encoder
            model_url = config.get('model_url', self.model_url)
            self.model = hub.load(model_url)
            
            logging.info(f"TensorFlow plugin initialized with model: {model_url}")
            return True
            
        except ImportError as e:
            logging.warning(f"TensorFlow dependencies not available: {e}")
            return False
        except Exception as e:
            logging.error(f"TensorFlow plugin initialization failed: {e}")
            return False
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Generate embedding using TensorFlow model"""
        if self.model is None:
            raise RuntimeError("Plugin not initialized")
        
        try:
            # Generate embedding
            embeddings = self.model([text])
            return embeddings.numpy().reshape(1, -1)
        except Exception as e:
            logging.error(f"TensorFlow embedding generation failed: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if TensorFlow dependencies are available"""
        try:
            import tensorflow as tf
            import tensorflow_hub as hub
            return True
        except ImportError:
            return False
    
    def get_embedding_dimension(self) -> int:
        return 512  # Universal Sentence Encoder dimension

# Enhanced Hybrid Plugin (combines multiple approaches)
class HybridEmbeddingPlugin(EmbeddingPlugin):
    """Hybrid plugin that combines TF-IDF with neural embeddings"""
    
    def __init__(self):
        self.neural_plugin = None
        self.tfidf_weight = 0.3
        self.neural_weight = 0.7
        
    def get_name(self) -> str:
        return "Hybrid TF-IDF + Neural"
    
    def get_version(self) -> str:
        return "1.0.0"
    
    def initialize(self, config: Dict[str, Any]) -> bool:
        """Initialize hybrid approach"""
        try:
            self.tfidf_weight = config.get('tfidf_weight', 0.3)
            self.neural_weight = config.get('neural_weight', 0.7)
            
            # Try to initialize PyTorch first, then TensorFlow
            self.neural_plugin = PyTorchEmbeddingPlugin()
            if not self.neural_plugin.initialize(config):
                self.neural_plugin = TensorFlowEmbeddingPlugin()
                if not self.neural_plugin.initialize(config):
                    self.neural_plugin = None
            
            logging.info(f"Hybrid plugin initialized with neural: {self.neural_plugin is not None}")
            return True
            
        except Exception as e:
            logging.error(f"Hybrid plugin initialization failed: {e}")
            return False
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Generate hybrid embedding"""
        # Always generate TF-IDF embedding (fallback)
        tfidf_embedding = self._get_tfidf_embedding(text)
        
        if self.neural_plugin is None:
            return tfidf_embedding
        
        try:
            # Get neural embedding
            neural_embedding = self.neural_plugin.get_embedding(text)
            
            # Normalize both embeddings
            tfidf_norm = tfidf_embedding / (np.linalg.norm(tfidf_embedding) + 1e-8)
            neural_norm = neural_embedding / (np.linalg.norm(neural_embedding) + 1e-8)
            
            # Combine embeddings (simple concatenation)
            combined = np.concatenate([
                tfidf_norm * self.tfidf_weight,
                neural_norm * self.neural_weight
            ], axis=1)
            
            return combined
            
        except Exception as e:
            logging.warning(f"Neural embedding failed, using TF-IDF: {e}")
            return tfidf_embedding
    
    def _get_tfidf_embedding(self, text: str, vector_size: int = 50) -> np.ndarray:
        """Generate TF-IDF-like embedding (from your original code)"""
        import re
        from collections import Counter
        
        text = text.lower()
        text = re.sub(r'[^a-zA-Z0-9\s]', ' ', text)
        words = text.split()
        
        if not words:
            return np.zeros((1, vector_size))
        
        word_counts = Counter(words)
        tech_keywords = {
            'screen', 'flickering', 'display', 'wifi', 'internet', 'connection', 
            'network', 'boot', 'startup', 'slow', 'performance', 'blue', 'screen',
            'bsod', 'crash', 'error', 'issue', 'problem', 'windows', 'computer',
            'system', 'file', 'disk', 'memory', 'cpu', 'process', 'service',
            'audio', 'sound', 'speaker', 'headphone', 'usb', 'port', 'printer',
            'keyboard', 'mouse', 'touchpad', 'update', 'permission', 'access',
            'registry', 'search', 'taskbar', 'menu', 'defender', 'firewall',
            'cache', 'clear', 'clean', 'temporary', 'temp'
        }
        
        features = []
        for keyword in sorted(tech_keywords)[:25]:
            features.append(1 if keyword in word_counts else 0)
        
        total_words = len(words)
        common_words = word_counts.most_common(15)
        for i in range(15):
            if i < len(common_words):
                word, count = common_words[i]
                boost = 2.0 if word in tech_keywords else 1.0
                features.append((count / total_words) * boost)
            else:
                features.append(0.0)
        
        # Add semantic features (from your original implementation)
        features.extend([
            len(words) / 20.0,
            len(set(words)) / max(len(words), 1),
            sum(1 for w in words if w in tech_keywords) / max(len(words), 1),
            1 if 'not' in words or 'won\'t' in words or 'can\'t' in words else 0,
            1 if any(x in text for x in ['slow', 'hang', 'freeze', 'lag']) else 0,
            1 if any(x in text for x in ['error', 'fail', 'crash', 'problem']) else 0,
            1 if any(x in text for x in ['network', 'wifi', 'internet', 'connection']) else 0,
            1 if any(x in text for x in ['screen', 'display', 'monitor', 'visual']) else 0,
        ])
        
        features = features[:vector_size]
        while len(features) < vector_size:
            features.append(0.0)
        
        feature_array = np.array(features)
        norm = np.linalg.norm(feature_array)
        if norm > 0:
            feature_array = feature_array / norm
        
        return feature_array.reshape(1, -1)
    
    def is_available(self) -> bool:
        return True  # Always available due to fallback
    
    def get_embedding_dimension(self) -> int:
        base_dim = 50  # TF-IDF dimension
        if self.neural_plugin:
            return base_dim + self.neural_plugin.get_embedding_dimension()
        return base_dim

# Plugin Manager
class PluginManager:
    """Manages embedding plugins with automatic fallback"""
    
    def __init__(self):
        self.plugins: Dict[str, EmbeddingPlugin] = {}
        self.active_plugin: Optional[EmbeddingPlugin] = None
        self.config = {}
        
    def register_plugin(self, plugin: EmbeddingPlugin, config: Dict[str, Any] = None):
        """Register a plugin"""
        if config is None:
            config = {}
            
        plugin_name = plugin.get_name()
        
        if plugin.is_available():
            if plugin.initialize(config):
                self.plugins[plugin_name] = plugin
                logging.info(f"Plugin registered: {plugin_name} v{plugin.get_version()}")
                return True
            else:
                logging.warning(f"Plugin registration failed: {plugin_name}")
                return False
        else:
            logging.warning(f"Plugin dependencies not available: {plugin_name}")
            return False
    
    def set_active_plugin(self, plugin_name: str) -> bool:
        """Set the active plugin"""
        if plugin_name in self.plugins:
            self.active_plugin = self.plugins[plugin_name]
            logging.info(f"Active plugin set to: {plugin_name}")
            return True
        else:
            logging.error(f"Plugin not found: {plugin_name}")
            return False
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Get embedding using active plugin"""
        if self.active_plugin is None:
            raise RuntimeError("No active plugin set")
        
        return self.active_plugin.get_embedding(text)
    
    def get_available_plugins(self) -> List[str]:
        """Get list of available plugins"""
        return list(self.plugins.keys())
    
    def get_plugin_info(self) -> Dict[str, Dict[str, Any]]:
        """Get information about all plugins"""
        info = {}
        for name, plugin in self.plugins.items():
            info[name] = {
                'name': plugin.get_name(),
                'version': plugin.get_version(),
                'dimension': plugin.get_embedding_dimension(),
                'is_active': plugin == self.active_plugin
            }
        return info
    
    def auto_select_best_plugin(self) -> str:
        """Automatically select the best available plugin"""
        # Priority order: Hybrid -> PyTorch -> TensorFlow -> (fallback to original)
        priority = [
            "Hybrid TF-IDF + Neural",
            "PyTorch Sentence Transformers", 
            "TensorFlow Universal Sentence Encoder"
        ]
        
        for plugin_name in priority:
            if plugin_name in self.plugins:
                self.set_active_plugin(plugin_name)
                return plugin_name
        
        raise RuntimeError("No plugins available")

# Integration function for your main app
def initialize_plugin_system(config: Dict[str, Any] = None) -> PluginManager:
    """Initialize the plugin system with all available plugins"""
    if config is None:
        config = {}
    
    manager = PluginManager()
    
    # Try to import and register Transformers plugins
    try:
        from transformers_plugin import (
            TransformersEmbeddingPlugin,
            MultilingualTransformersPlugin
        )
        
        # Register Transformers plugins with different model configurations
        transformers_configs = [
            ('minilm', 'Fast and efficient model'),
            ('mpnet', 'Best quality embeddings'),
            ('distilbert', 'Balanced speed and quality')
        ]
        
        for model_key, desc in transformers_configs:
            try:
                plugin = TransformersEmbeddingPlugin(model_key=model_key)
                manager.register_plugin(plugin, config)
                logging.info(f"Registered Transformers plugin: {desc}")
            except Exception as e:
                logging.warning(f"Could not register Transformers plugin ({model_key}): {e}")
        
        # Register multilingual plugin
        try:
            multilingual_plugin = MultilingualTransformersPlugin(model_key='xlm-roberta')
            manager.register_plugin(multilingual_plugin, config)
            logging.info("Registered Multilingual Transformers plugin")
        except Exception as e:
            logging.warning(f"Could not register Multilingual plugin: {e}")
            
    except ImportError:
        logging.info("Transformers plugin not available, using fallback plugins")
    
    # Register fallback plugins
    plugins_to_try = [
        HybridEmbeddingPlugin(),
        PyTorchEmbeddingPlugin(), 
        TensorFlowEmbeddingPlugin()
    ]
    
    for plugin in plugins_to_try:
        try:
            manager.register_plugin(plugin, config)
        except Exception as e:
            logging.warning(f"Could not register plugin {plugin.get_name()}: {e}")
    
    # Auto-select best plugin
    try:
        best_plugin = manager.auto_select_best_plugin()
        logging.info(f"Plugin system initialized with: {best_plugin}")
    except RuntimeError:
        logging.error("No plugins could be initialized")
    
    return manager
