# Transformers Plugin Documentation

## Overview

The **Transformers Plugin** for FixMate AI provides advanced embedding generation using Hugging Face's Transformers library. This plugin offers:

- 🚀 **Multiple Model Support**: Choose from 8+ pre-configured transformer models
- 🌍 **Multilingual Capabilities**: Support for 100+ languages
- ⚡ **Flexible Configuration**: Customize pooling strategies, normalization, and more
- 📦 **Batch Processing**: Efficient batch embedding generation
- 🔄 **Automatic Fallback**: Graceful degradation if dependencies aren't available

## Installation

### Basic Installation

```bash
pip install -r requirements_transformers.txt
```

### GPU Support (Optional)

For CUDA 11.8:
```bash
pip install torch==2.0.0+cu118 --extra-index-url https://download.pytorch.org/whl/cu118
```

For CUDA 12.1:
```bash
pip install torch==2.0.0+cu121 --extra-index-url https://download.pytorch.org/whl/cu121
```

## Quick Start

### Basic Usage

```python
from transformers_plugin import TransformersEmbeddingPlugin

# Create plugin instance
plugin = TransformersEmbeddingPlugin(model_key='minilm')

# Initialize
config = {
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 256
}
plugin.initialize(config)

# Generate embedding
text = "My computer is running slow"
embedding = plugin.get_embedding(text)
print(f"Embedding shape: {embedding.shape}")  # (1, 384)
```

### Integration with Plugin Manager

```python
from plugin_manager import initialize_plugin_system

# Initialize with Transformers plugin
config = {'model_key': 'minilm'}
manager = initialize_plugin_system(config)

# Use the active plugin
embedding = manager.get_embedding("Windows update error")
```

## Available Models

### Standard Models

| Model Key | Model Name | Dimension | Speed | Quality | Use Case |
|-----------|------------|-----------|-------|---------|----------|
| `minilm` | all-MiniLM-L6-v2 | 384 | ⚡⚡⚡ | ⭐⭐⭐ | Fast, general purpose |
| `minilm-l12` | all-MiniLM-L12-v2 | 384 | ⚡⚡ | ⭐⭐⭐⭐ | Better quality |
| `mpnet` | all-mpnet-base-v2 | 768 | ⚡ | ⭐⭐⭐⭐⭐ | Best quality |
| `distilbert` | distilbert-base-uncased | 768 | ⚡⚡ | ⭐⭐⭐⭐ | Balanced |
| `bert-base` | bert-base-uncased | 768 | ⚡ | ⭐⭐⭐⭐ | Classic BERT |
| `roberta` | roberta-base | 768 | ⚡ | ⭐⭐⭐⭐ | Optimized BERT |
| `electra-small` | electra-small-discriminator | 256 | ⚡⚡⚡ | ⭐⭐⭐ | Very fast |
| `microsoft-mpnet` | microsoft/mpnet-base | 768 | ⚡ | ⭐⭐⭐⭐⭐ | High quality |

### Multilingual Models

| Model Key | Model Name | Dimension | Languages | Use Case |
|-----------|------------|-----------|-----------|----------|
| `xlm-roberta` | xlm-roberta-base | 768 | 100+ | General multilingual |
| `distilbert-multilingual` | distilbert-base-multilingual-cased | 768 | 104 | Fast multilingual |
| `labse` | LaBSE | 768 | 109 | Language-agnostic |

## Configuration Options

### Model Selection

```python
config = {
    'model_key': 'minilm',  # Choose from available models
}
```

### Pooling Strategies

```python
config = {
    'pooling_strategy': 'mean',  # Options: 'mean', 'cls', 'max'
}
```

- **mean**: Average all token embeddings (recommended)
- **cls**: Use only the [CLS] token embedding
- **max**: Max pooling across all tokens

### Normalization

```python
config = {
    'normalize_embeddings': True,  # L2 normalization
}
```

### Sequence Length

```python
config = {
    'max_length': 512,  # Maximum tokens (default: 512)
}
```

## Advanced Usage

### Batch Processing

```python
texts = [
    "Computer won't start",
    "WiFi keeps disconnecting",
    "Blue screen error",
    "Slow performance"
]

# Process in batches
embeddings = plugin.get_batch_embeddings(texts, batch_size=32)
print(f"Batch embeddings shape: {embeddings.shape}")  # (4, 384)
```

### Multilingual Support

```python
from transformers_plugin import MultilingualTransformersPlugin

# Create multilingual plugin
plugin = MultilingualTransformersPlugin(model_key='xlm-roberta')
plugin.initialize({})

# Process multiple languages
texts = [
    "My computer is slow",  # English
    "Mon ordinateur est lent",  # French
    "Mi computadora está lenta",  # Spanish
]

for text in texts:
    embedding = plugin.get_embedding(text)
    print(f"{text}: {embedding.shape}")
```

### Custom Model Configuration

```python
# Use a specific Hugging Face model
config = {
    'model_key': 'roberta',
    'pooling_strategy': 'cls',
    'normalize_embeddings': False,
    'max_length': 384
}

plugin = TransformersEmbeddingPlugin(model_key='roberta')
plugin.initialize(config)
```

## Performance Optimization

### GPU Acceleration

The plugin automatically uses GPU if available:

```python
import torch

# Check GPU availability
if torch.cuda.is_available():
    print(f"Using GPU: {torch.cuda.get_device_name(0)}")
else:
    print("Using CPU")
```

### Model Caching

Models are automatically cached by Hugging Face:

```python
# Default cache location: ~/.cache/huggingface/
# Set custom cache:
import os
os.environ['TRANSFORMERS_CACHE'] = '/path/to/cache'
```

### Batch Size Tuning

Adjust batch size based on available memory:

```python
# For CPU or limited GPU memory
embeddings = plugin.get_batch_embeddings(texts, batch_size=8)

# For high-end GPU
embeddings = plugin.get_batch_embeddings(texts, batch_size=64)
```

## Use Cases

### 1. Issue Classification

```python
# Classify user issues
issues = [
    "Blue screen on startup",
    "WiFi not connecting",
    "Slow boot time"
]

# Generate embeddings
issue_embeddings = plugin.get_batch_embeddings(issues)

# Use for similarity search or classification
```

### 2. Semantic Search

```python
# Find similar issues
query = "Computer crashes randomly"
query_embedding = plugin.get_embedding(query)

# Compare with database of known issues
# (using cosine similarity)
```

### 3. Multilingual Support

```python
# Support international users
multilingual_plugin = MultilingualTransformersPlugin()
multilingual_plugin.initialize({})

user_issues = {
    'en': "Screen flickering",
    'fr': "L'écran clignote",
    'es': "La pantalla parpadea"
}

for lang, text in user_issues.items():
    embedding = multilingual_plugin.get_embedding(text)
    # All embeddings in same space for comparison
```

## Troubleshooting

### Import Errors

```python
# Check if dependencies are available
from transformers_plugin import TransformersEmbeddingPlugin

plugin = TransformersEmbeddingPlugin()
if not plugin.is_available():
    print("Install dependencies: pip install transformers torch")
```

### Memory Issues

```python
# Reduce max_length
config = {'max_length': 128}  # Instead of 512

# Use smaller model
plugin = TransformersEmbeddingPlugin(model_key='electra-small')

# Process in smaller batches
embeddings = plugin.get_batch_embeddings(texts, batch_size=4)
```

### Slow Performance

```python
# Use faster model
plugin = TransformersEmbeddingPlugin(model_key='minilm')

# Enable GPU
# Install: pip install torch==2.0.0+cu118

# Reduce sequence length
config = {'max_length': 256}
```

## API Reference

### TransformersEmbeddingPlugin

#### Constructor

```python
TransformersEmbeddingPlugin(model_key: str = 'minilm')
```

#### Methods

- `initialize(config: Dict) -> bool`: Initialize the plugin
- `get_embedding(text: str) -> np.ndarray`: Generate single embedding
- `get_batch_embeddings(texts: List[str], batch_size: int) -> np.ndarray`: Batch processing
- `is_available() -> bool`: Check if dependencies are available
- `get_embedding_dimension() -> int`: Get embedding dimension
- `get_name() -> str`: Get plugin name
- `get_version() -> str`: Get plugin version

### MultilingualTransformersPlugin

Inherits from `TransformersEmbeddingPlugin` with multilingual model support.

```python
MultilingualTransformersPlugin(model_key: str = 'xlm-roberta')
```

## Examples

See `plugin_config_example.py` for comprehensive examples:

```bash
python plugin_config_example.py
```

## Contributing

To add a new model:

1. Add model configuration to `SUPPORTED_MODELS` in `transformers_plugin.py`
2. Test with the demo script
3. Update documentation

## License

Same as FixMate AI main project.

## Support

For issues or questions:
- Check the troubleshooting section
- Review example configurations
- Check Hugging Face model documentation
