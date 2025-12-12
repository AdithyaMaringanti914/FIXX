# Quick Setup Guide - Transformers Plugin

## 🚀 5-Minute Setup

### Step 1: Install Dependencies

```bash
pip install -r requirements_transformers.txt
```

**Note**: This will download ~500MB of packages including PyTorch and Transformers.

### Step 2: Test Installation

```bash
python -c "from transformers_plugin import TransformersEmbeddingPlugin; print('✓ Installation successful!')"
```

### Step 3: Run Demo

```bash
python plugin_config_example.py
```

This will:
- List all available models
- Test embedding generation
- Show batch processing
- Demonstrate multilingual support

### Step 4: Use in Your Code

```python
from plugin_manager import initialize_plugin_system

# Initialize
manager = initialize_plugin_system({'model_key': 'minilm'})

# Generate embedding
embedding = manager.get_embedding("My computer is slow")
print(f"Embedding shape: {embedding.shape}")
```

## 🎯 Recommended Configurations

### For Production (Fast & Efficient)

```python
config = {
    'model_key': 'minilm',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 256
}
```

### For Best Quality

```python
config = {
    'model_key': 'mpnet',
    'pooling_strategy': 'mean',
    'normalize_embeddings': True,
    'max_length': 512
}
```

### For Multilingual Support

```python
from transformers_plugin import MultilingualTransformersPlugin

plugin = MultilingualTransformersPlugin(model_key='xlm-roberta')
plugin.initialize({})
```

## 📊 Model Selection Guide

| Use Case | Recommended Model | Why |
|----------|------------------|-----|
| **Production** | `minilm` | Fast, small, good quality |
| **High Quality** | `mpnet` | Best embeddings |
| **Multilingual** | `xlm-roberta` | 100+ languages |
| **Very Fast** | `electra-small` | Minimal latency |
| **Balanced** | `distilbert` | Good speed/quality trade-off |

## 🔧 GPU Setup (Optional but Recommended)

### For CUDA 11.8:

```bash
pip install torch==2.0.0+cu118 --extra-index-url https://download.pytorch.org/whl/cu118
```

### For CUDA 12.1:

```bash
pip install torch==2.0.0+cu121 --extra-index-url https://download.pytorch.org/whl/cu121
```

### Verify GPU:

```python
import torch
print(f"GPU Available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU Name: {torch.cuda.get_device_name(0)}")
```

## 🐛 Troubleshooting

### Issue: Import Error

**Solution:**
```bash
pip install --upgrade transformers torch
```

### Issue: Out of Memory

**Solution:**
```python
# Use smaller model
config = {'model_key': 'electra-small'}

# Or reduce max length
config = {'max_length': 128}
```

### Issue: Slow Performance

**Solution:**
1. Install GPU support (see above)
2. Use faster model: `minilm` or `electra-small`
3. Reduce batch size if using batch processing

## 📚 Documentation

- **Full Documentation**: See `TRANSFORMERS_PLUGIN_README.md`
- **Implementation Details**: See `TRANSFORMERS_IMPLEMENTATION_SUMMARY.md`
- **Code Examples**: See `plugin_config_example.py`

## ✅ Verification Checklist

After setup, verify:

- [ ] Dependencies installed successfully
- [ ] Demo script runs without errors
- [ ] Can generate embeddings
- [ ] GPU detected (if applicable)
- [ ] Models download correctly

## 🎓 Next Steps

1. **Read the full documentation** in `TRANSFORMERS_PLUGIN_README.md`
2. **Experiment with different models** using the demo script
3. **Integrate into FixMate AI** using the examples
4. **Optimize for your use case** (speed vs quality)

## 💡 Tips

- **First run is slow**: Models download on first use (~100-500MB per model)
- **Models are cached**: Subsequent runs are much faster
- **GPU is optional**: CPU works fine for most use cases
- **Start with MiniLM**: Good balance of speed and quality

## 🆘 Need Help?

1. Check `TRANSFORMERS_PLUGIN_README.md` for detailed troubleshooting
2. Review examples in `plugin_config_example.py`
3. Check Hugging Face documentation: https://huggingface.co/docs/transformers

## 🎉 You're Ready!

The Transformers plugin is now set up and ready to use. Start with the demo script and explore the different models to find what works best for your use case.

```bash
# Start exploring!
python plugin_config_example.py
```

Happy coding! 🚀
