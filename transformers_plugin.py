# transformers_plugin.py
"""
Hugging Face Transformers Plugin for FixMate AI
Provides flexible embedding generation using various transformer models
"""

import logging
import numpy as np
from typing import Dict, Any, Optional, List
from abc import ABC

try:
    from plugin_manager import EmbeddingPlugin
except ImportError:
    # Fallback if plugin_manager is not in path
    class EmbeddingPlugin(ABC):
        pass


class TransformersEmbeddingPlugin(EmbeddingPlugin):
    """
    Advanced embedding plugin using Hugging Face Transformers library.
    Supports multiple model architectures and pooling strategies.
    """
    
    # Supported models with their configurations
    SUPPORTED_MODELS = {
        'bert-base': {
            'name': 'bert-base-uncased',
            'dimension': 768,
            'description': 'BERT Base - Good general purpose model'
        },
        'distilbert': {
            'name': 'distilbert-base-uncased',
            'dimension': 768,
            'description': 'DistilBERT - Faster, lighter version of BERT'
        },
        'roberta': {
            'name': 'roberta-base',
            'dimension': 768,
            'description': 'RoBERTa - Optimized BERT variant'
        },
        'mpnet': {
            'name': 'sentence-transformers/all-mpnet-base-v2',
            'dimension': 768,
            'description': 'MPNet - Best quality sentence embeddings'
        },
        'minilm': {
            'name': 'sentence-transformers/all-MiniLM-L6-v2',
            'dimension': 384,
            'description': 'MiniLM - Fast and efficient'
        },
        'minilm-l12': {
            'name': 'sentence-transformers/all-MiniLM-L12-v2',
            'dimension': 384,
            'description': 'MiniLM L12 - Better quality than L6'
        },
        'electra-small': {
            'name': 'google/electra-small-discriminator',
            'dimension': 256,
            'description': 'ELECTRA Small - Very fast'
        },
        'microsoft-mpnet': {
            'name': 'microsoft/mpnet-base',
            'dimension': 768,
            'description': 'Microsoft MPNet - High quality'
        }
    }
    
    def __init__(self, model_key: str = 'minilm'):
        """
        Initialize the Transformers plugin.
        
        Args:
            model_key: Key from SUPPORTED_MODELS dict
        """
        self.model = None
        self.tokenizer = None
        self.device = None
        self.model_key = model_key
        self.model_config = self.SUPPORTED_MODELS.get(model_key, self.SUPPORTED_MODELS['minilm'])
        self.pooling_strategy = 'mean'  # 'mean', 'cls', 'max'
        self.normalize_embeddings = True
        
    def get_name(self) -> str:
        return f"Transformers ({self.model_config['description']})"
    
    def get_version(self) -> str:
        return "2.0.0"
    
    def is_available(self) -> bool:
        """Check if transformers and torch are available"""
        try:
            import torch
            import transformers
            return True
        except ImportError:
            return False
    
    def initialize(self, config: Dict[str, Any]) -> bool:
        """
        Initialize the transformer model.
        
        Config options:
            - model_key: str - Key from SUPPORTED_MODELS
            - pooling_strategy: str - 'mean', 'cls', or 'max'
            - normalize_embeddings: bool - Whether to L2 normalize
            - max_length: int - Maximum sequence length (default: 512)
        """
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
            
            # Update configuration from config dict
            self.model_key = config.get('model_key', self.model_key)
            self.model_config = self.SUPPORTED_MODELS.get(
                self.model_key, 
                self.SUPPORTED_MODELS['minilm']
            )
            self.pooling_strategy = config.get('pooling_strategy', 'mean')
            self.normalize_embeddings = config.get('normalize_embeddings', True)
            self.max_length = config.get('max_length', 512)
            
            # Set device
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
            
            # Load model and tokenizer
            model_name = self.model_config['name']
            logging.info(f"Loading transformer model: {model_name}")
            
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModel.from_pretrained(model_name)
            self.model.to(self.device)
            self.model.eval()  # Set to evaluation mode
            
            logging.info(
                f"Transformers plugin initialized: {model_name} on {self.device} "
                f"(pooling: {self.pooling_strategy}, normalize: {self.normalize_embeddings})"
            )
            return True
            
        except ImportError as e:
            logging.warning(f"Transformers dependencies not available: {e}")
            return False
        except Exception as e:
            logging.error(f"Transformers plugin initialization failed: {e}")
            return False
    
    def get_embedding(self, text: str) -> np.ndarray:
        """
        Generate embedding for the given text.
        
        Args:
            text: Input text string
            
        Returns:
            numpy array of shape (1, embedding_dim)
        """
        if self.model is None or self.tokenizer is None:
            raise RuntimeError("Plugin not initialized")
        
        try:
            import torch
            
            # Tokenize
            inputs = self.tokenizer(
                text,
                return_tensors='pt',
                truncation=True,
                padding=True,
                max_length=self.max_length
            )
            
            # Move to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Generate embeddings
            with torch.no_grad():
                outputs = self.model(**inputs)
            
            # Apply pooling strategy
            embedding = self._pool_embeddings(
                outputs.last_hidden_state,
                inputs['attention_mask']
            )
            
            # Normalize if requested
            if self.normalize_embeddings:
                embedding = torch.nn.functional.normalize(embedding, p=2, dim=1)
            
            # Convert to numpy
            embedding_np = embedding.cpu().numpy()
            
            return embedding_np
            
        except Exception as e:
            logging.error(f"Transformers embedding generation failed: {e}")
            raise
    
    def _pool_embeddings(self, hidden_states: 'torch.Tensor', attention_mask: 'torch.Tensor') -> 'torch.Tensor':
        """
        Apply pooling strategy to hidden states.
        
        Args:
            hidden_states: Tensor of shape (batch_size, seq_len, hidden_dim)
            attention_mask: Tensor of shape (batch_size, seq_len)
            
        Returns:
            Pooled tensor of shape (batch_size, hidden_dim)
        """
        import torch
        
        if self.pooling_strategy == 'cls':
            # Use [CLS] token (first token)
            return hidden_states[:, 0, :]
        
        elif self.pooling_strategy == 'max':
            # Max pooling
            return torch.max(hidden_states, dim=1)[0]
        
        elif self.pooling_strategy == 'mean':
            # Mean pooling with attention mask
            input_mask_expanded = attention_mask.unsqueeze(-1).expand(hidden_states.size()).float()
            sum_embeddings = torch.sum(hidden_states * input_mask_expanded, dim=1)
            sum_mask = torch.clamp(input_mask_expanded.sum(dim=1), min=1e-9)
            return sum_embeddings / sum_mask
        
        else:
            raise ValueError(f"Unknown pooling strategy: {self.pooling_strategy}")
    
    def get_embedding_dimension(self) -> int:
        """Return the embedding dimension"""
        return self.model_config['dimension']
    
    def get_batch_embeddings(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of text strings
            batch_size: Batch size for processing
            
        Returns:
            numpy array of shape (len(texts), embedding_dim)
        """
        if self.model is None or self.tokenizer is None:
            raise RuntimeError("Plugin not initialized")
        
        try:
            import torch
            
            all_embeddings = []
            
            for i in range(0, len(texts), batch_size):
                batch_texts = texts[i:i + batch_size]
                
                # Tokenize batch
                inputs = self.tokenizer(
                    batch_texts,
                    return_tensors='pt',
                    truncation=True,
                    padding=True,
                    max_length=self.max_length
                )
                
                # Move to device
                inputs = {k: v.to(self.device) for k, v in inputs.items()}
                
                # Generate embeddings
                with torch.no_grad():
                    outputs = self.model(**inputs)
                
                # Pool embeddings
                embeddings = self._pool_embeddings(
                    outputs.last_hidden_state,
                    inputs['attention_mask']
                )
                
                # Normalize if requested
                if self.normalize_embeddings:
                    embeddings = torch.nn.functional.normalize(embeddings, p=2, dim=1)
                
                all_embeddings.append(embeddings.cpu().numpy())
            
            return np.vstack(all_embeddings)
            
        except Exception as e:
            logging.error(f"Batch embedding generation failed: {e}")
            raise


class MultilingualTransformersPlugin(TransformersEmbeddingPlugin):
    """
    Multilingual variant supporting multiple languages.
    """
    
    MULTILINGUAL_MODELS = {
        'xlm-roberta': {
            'name': 'xlm-roberta-base',
            'dimension': 768,
            'description': 'XLM-RoBERTa - Multilingual (100+ languages)'
        },
        'distilbert-multilingual': {
            'name': 'distilbert-base-multilingual-cased',
            'dimension': 768,
            'description': 'Multilingual DistilBERT'
        },
        'labse': {
            'name': 'sentence-transformers/LaBSE',
            'dimension': 768,
            'description': 'LaBSE - Language-agnostic BERT'
        }
    }
    
    def __init__(self, model_key: str = 'xlm-roberta'):
        super().__init__(model_key)
        # Override with multilingual models
        self.SUPPORTED_MODELS = self.MULTILINGUAL_MODELS
        self.model_config = self.MULTILINGUAL_MODELS.get(
            model_key,
            self.MULTILINGUAL_MODELS['xlm-roberta']
        )
    
    def get_name(self) -> str:
        return f"Multilingual Transformers ({self.model_config['description']})"


# Helper function to list all available models
def list_available_models() -> Dict[str, Dict[str, Any]]:
    """
    Get information about all available transformer models.
    
    Returns:
        Dictionary with model information
    """
    all_models = {}
    
    # Standard models
    for key, config in TransformersEmbeddingPlugin.SUPPORTED_MODELS.items():
        all_models[f"standard_{key}"] = {
            **config,
            'type': 'standard',
            'plugin_class': 'TransformersEmbeddingPlugin'
        }
    
    # Multilingual models
    for key, config in MultilingualTransformersPlugin.MULTILINGUAL_MODELS.items():
        all_models[f"multilingual_{key}"] = {
            **config,
            'type': 'multilingual',
            'plugin_class': 'MultilingualTransformersPlugin'
        }
    
    return all_models


# Integration function
def create_transformers_plugin(
    model_type: str = 'standard',
    model_key: str = 'minilm',
    **config
) -> EmbeddingPlugin:
    """
    Factory function to create a transformers plugin.
    
    Args:
        model_type: 'standard' or 'multilingual'
        model_key: Key from the respective SUPPORTED_MODELS dict
        **config: Additional configuration options
        
    Returns:
        Initialized EmbeddingPlugin instance
    """
    if model_type == 'multilingual':
        plugin = MultilingualTransformersPlugin(model_key)
    else:
        plugin = TransformersEmbeddingPlugin(model_key)
    
    if plugin.is_available():
        plugin.initialize(config)
    else:
        logging.warning(f"Transformers plugin dependencies not available")
    
    return plugin
