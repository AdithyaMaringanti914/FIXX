# FixMate AI - System Issue Resolver

## Overview

FixMate AI is a Flask-based web application that helps users resolve common computer system issues through intelligent semantic matching. The application takes user-described problems and matches them against a knowledge base of common tech support solutions using AI-powered text embeddings. It provides command-line solutions for Windows system issues with detailed descriptions and explanations.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Web Framework**: Flask with Jinja2 templating
- **UI Framework**: Bootstrap 5.3.0 for responsive design with custom CSS styling
- **Design Pattern**: Single-page application with AJAX interactions
- **Styling**: Gradient backgrounds with glassmorphism effects using backdrop filters

### Backend Architecture
- **Framework**: Flask (Python) with RESTful API design
- **AI Components**: Hugging Face Transformers with sentence-transformers/all-MiniLM-L6-v2 model
- **Embedding Strategy**: Dual approach with intelligent fallback
  - Primary: Transformer-based semantic embeddings using PyTorch
  - Fallback: Enhanced TF-IDF-like approach when transformers unavailable
- **Similarity Matching**: Cosine similarity using scikit-learn for finding best solutions

### Data Storage
- **Knowledge Base**: JSON file-based storage (issues.json)
- **Schema**: Simple structure with problem descriptions, solutions, and explanations
- **Session Management**: Flask sessions with configurable secret key

### AI/ML Pipeline
- **Text Processing**: Automatic tokenization and encoding with 512 token limit
- **Embedding Generation**: Mean pooling of transformer outputs for semantic representation
- **Similarity Scoring**: Cosine similarity calculation between user queries and knowledge base
- **Graceful Degradation**: Fallback mechanisms when AI components unavailable

## External Dependencies

### Core Python Packages
- **Flask**: Web framework and routing
- **NumPy**: Numerical computations for embeddings
- **scikit-learn**: Cosine similarity calculations

### AI/ML Libraries
- **Hugging Face Transformers**: Pre-trained language models
- **PyTorch**: Deep learning framework for model inference
- **sentence-transformers**: Specialized embedding models

### Frontend Libraries
- **Bootstrap 5.3.0**: CSS framework via CDN
- **Font Awesome 6.4.0**: Icon library via CDN

### System Integration
- **subprocess**: Command execution capabilities
- **os/sys**: Environment variable and system interaction