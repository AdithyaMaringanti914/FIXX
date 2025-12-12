# plugin_config_example.py
"""
Example configuration and usage of the Transformers plugin system for FixMate AI
"""

import logging
logging.basicConfig(level=logging.INFO)

# Configuration examples for different use cases

# 1. Fast and efficient configuration (recommended for most users)
FAST_CONFIG = {
    'model_key': 'minilm',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 256  # Shorter for speed
}

# 2. High quality configuration (best accuracy)
QUALITY_CONFIG = {
    'model_key': 'mpnet',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 512
}

# 3. Balanced configuration
BALANCED_CONFIG = {
    'model_key': 'distilbert',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 384
}

# 4. Multilingual configuration
MULTILINGUAL_CONFIG = {
    'model_key': 'xlm-roberta',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 512
}

# 5. Custom advanced configuration
CUSTOM_CONFIG = {
    'model_key': 'roberta',
    'pooling_strategy': 'cls',  # Use CLS token instead of mean pooling
    'normalize_embeddings': False,
    'max_length': 512
}


def demo_transformers_plugin():
    """Demonstrate the Transformers plugin functionality"""
    from transformers_plugin import (
        TransformersEmbeddingPlugin,
        MultilingualTransformersPlugin,
        list_available_models
    )
    
    print("=" * 60)
    print("FixMate AI - Transformers Plugin Demo")
    print("=" * 60)
    
    # List available models
    print("\n📋 Available Models:")
    print("-" * 60)
    models = list_available_models()
    for model_id, info in models.items():
        print(f"  {model_id}:")
        print(f"    Name: {info['name']}")
        print(f"    Dimension: {info['dimension']}")
        print(f"    Description: {info['description']}")
        print(f"    Type: {info['type']}")
        print()
    
    # Test with a standard model
    print("\n🚀 Testing Standard Transformers Plugin (MiniLM)...")
    print("-" * 60)
    
    plugin = TransformersEmbeddingPlugin(model_key='minilm')
    
    if plugin.is_available():
        print("✓ Dependencies available")
        
        if plugin.initialize(FAST_CONFIG):
            print(f"✓ Plugin initialized: {plugin.get_name()}")
            print(f"  Embedding dimension: {plugin.get_embedding_dimension()}")
            
            # Test embedding generation
            test_texts = [
                "My computer is running very slow",
                "WiFi connection keeps dropping",
                "Blue screen error on startup",
                "Windows update failed to install"
            ]
            
            print("\n📝 Generating embeddings for test texts...")
            for i, text in enumerate(test_texts, 1):
                try:
                    embedding = plugin.get_embedding(text)
                    print(f"  {i}. '{text}'")
                    print(f"     Shape: {embedding.shape}, Norm: {np.linalg.norm(embedding):.4f}")
                except Exception as e:
                    print(f"  {i}. Error: {e}")
            
            # Test batch processing
            print("\n⚡ Testing batch embedding generation...")
            try:
                batch_embeddings = plugin.get_batch_embeddings(test_texts, batch_size=2)
                print(f"  Batch shape: {batch_embeddings.shape}")
                print(f"  ✓ Batch processing successful")
            except Exception as e:
                print(f"  ✗ Batch processing failed: {e}")
        else:
            print("✗ Plugin initialization failed")
    else:
        print("✗ Dependencies not available")
        print("  Install with: pip install transformers torch")
    
    # Test multilingual plugin
    print("\n🌍 Testing Multilingual Plugin...")
    print("-" * 60)
    
    multilingual_plugin = MultilingualTransformersPlugin(model_key='xlm-roberta')
    
    if multilingual_plugin.is_available():
        print("✓ Dependencies available")
        
        if multilingual_plugin.initialize(MULTILINGUAL_CONFIG):
            print(f"✓ Plugin initialized: {multilingual_plugin.get_name()}")
            
            multilingual_texts = [
                "My computer is slow",  # English
                "Mon ordinateur est lent",  # French
                "Mi computadora está lenta",  # Spanish
                "Mein Computer ist langsam"  # German
            ]
            
            print("\n📝 Testing multilingual embeddings...")
            for i, text in enumerate(multilingual_texts, 1):
                try:
                    embedding = multilingual_plugin.get_embedding(text)
                    print(f"  {i}. '{text}' - Shape: {embedding.shape}")
                except Exception as e:
                    print(f"  {i}. Error: {e}")
        else:
            print("✗ Plugin initialization failed")
    else:
        print("✗ Dependencies not available")
    
    print("\n" + "=" * 60)
    print("Demo completed!")
    print("=" * 60)


def demo_plugin_manager_integration():
    """Demonstrate integration with the plugin manager"""
    from plugin_manager import initialize_plugin_system
    
    print("\n" + "=" * 60)
    print("Plugin Manager Integration Demo")
    print("=" * 60)
    
    # Initialize plugin system
    print("\n🔧 Initializing plugin system...")
    manager = initialize_plugin_system(FAST_CONFIG)
    
    # Show available plugins
    print("\n📦 Available Plugins:")
    print("-" * 60)
    plugins = manager.get_available_plugins()
    for plugin_name in plugins:
        print(f"  • {plugin_name}")
    
    # Show plugin info
    print("\n📊 Plugin Information:")
    print("-" * 60)
    plugin_info = manager.get_plugin_info()
    for name, info in plugin_info.items():
        active_marker = "✓" if info['is_active'] else " "
        print(f"  [{active_marker}] {name}")
        print(f"      Version: {info['version']}")
        print(f"      Dimension: {info['dimension']}")
    
    # Test embedding with active plugin
    print("\n🧪 Testing active plugin...")
    print("-" * 60)
    test_text = "Windows update error 0x80070002"
    try:
        embedding = manager.get_embedding(test_text)
        print(f"  Text: '{test_text}'")
        print(f"  Embedding shape: {embedding.shape}")
        print(f"  ✓ Embedding generated successfully")
    except Exception as e:
        print(f"  ✗ Error: {e}")
    
    print("\n" + "=" * 60)


def compare_pooling_strategies():
    """Compare different pooling strategies"""
    from transformers_plugin import TransformersEmbeddingPlugin
    import numpy as np
    
    print("\n" + "=" * 60)
    print("Pooling Strategy Comparison")
    print("=" * 60)
    
    test_text = "My computer has a blue screen error"
    pooling_strategies = ['mean', 'cls', 'max']
    
    for strategy in pooling_strategies:
        print(f"\n🔍 Testing {strategy.upper()} pooling...")
        print("-" * 60)
        
        config = {
            'model_key': 'minilm',
            'pooling_strategy': strategy,
            'normalize_embeddings': True
        }
        
        plugin = TransformersEmbeddingPlugin()
        if plugin.is_available() and plugin.initialize(config):
            try:
                embedding = plugin.get_embedding(test_text)
                print(f"  Shape: {embedding.shape}")
                print(f"  Norm: {np.linalg.norm(embedding):.4f}")
                print(f"  Mean: {np.mean(embedding):.4f}")
                print(f"  Std: {np.std(embedding):.4f}")
                print(f"  Min: {np.min(embedding):.4f}")
                print(f"  Max: {np.max(embedding):.4f}")
            except Exception as e:
                print(f"  ✗ Error: {e}")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    import numpy as np
    
    # Run demos
    try:
        demo_transformers_plugin()
    except Exception as e:
        print(f"Demo failed: {e}")
        import traceback
        traceback.print_exc()
    
    try:
        demo_plugin_manager_integration()
    except Exception as e:
        print(f"Plugin manager demo failed: {e}")
        import traceback
        traceback.print_exc()
    
    try:
        compare_pooling_strategies()
    except Exception as e:
        print(f"Pooling comparison failed: {e}")
        import traceback
        traceback.print_exc()
