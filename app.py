import os
import json
import subprocess
import sys
import numpy as np
from flask import Flask, render_template, request, jsonify
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.secret_key = os.environ.get('SESSION_SECRET', 'dev-secret-key')

# Global variables for AI components (will be initialized when packages are available)
model = None
tokenizer = None

def initialize_ai_components():
    """Initialize Hugging Face transformers components if available"""
    global model, tokenizer
    try:
        from transformers import AutoTokenizer, AutoModel
        import torch
        
        model_name = "sentence-transformers/all-MiniLM-L6-v2"
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModel.from_pretrained(model_name)
        print("AI components initialized successfully")
        return True
    except ImportError as e:
        print(f"Transformers not available yet: {e}")
        return False
    except Exception as e:
        print(f"Error initializing AI components: {e}")
        return False

def get_embedding(text):
    """Get embedding for text using enhanced semantic matching"""
    if model is None or tokenizer is None:
        # Enhanced fallback with TF-IDF-like approach using available packages
        return get_enhanced_embedding(text)
    
    try:
        from transformers import AutoTokenizer, AutoModel
        import torch
        
        # Tokenize and encode
        inputs = tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
        
        with torch.no_grad():
            outputs = model(**inputs)
            # Use mean pooling
            embeddings = outputs.last_hidden_state.mean(dim=1)
            
        return embeddings.numpy()
    except Exception as e:
        print(f"Error getting embedding: {e}")
        # Enhanced fallback method
        return get_enhanced_embedding(text)

def get_enhanced_embedding(text, vector_size=50):
    """Enhanced semantic embedding using TF-IDF-like approach with available packages"""
    import re
    from collections import Counter
    
    # Clean and tokenize text
    text = text.lower()
    # Remove special characters but keep spaces
    text = re.sub(r'[^a-zA-Z0-9\s]', ' ', text)
    words = text.split()
    
    if not words:
        return np.zeros((1, vector_size))
    
    # Create word frequency vector
    word_counts = Counter(words)
    
    # Common technical/error keywords with higher weights
    tech_keywords = {
        'screen', 'flickering', 'display', 'wifi', 'internet', 'connection', 
        'network', 'boot', 'startup', 'slow', 'performance', 'blue', 'screen',
        'bsod', 'crash', 'error', 'issue', 'problem', 'windows', 'computer',
        'system', 'file', 'disk', 'memory', 'cpu', 'process', 'service'
    }
    
    # Build enhanced feature vector
    features = []
    
    # 1. Keyword presence features (0-20)
    for keyword in sorted(tech_keywords)[:20]:
        features.append(1 if keyword in word_counts else 0)
    
    # 2. Word frequency features (20-35) 
    total_words = len(words)
    common_words = word_counts.most_common(15)
    for i in range(15):
        if i < len(common_words):
            word, count = common_words[i]
            # TF-IDF like score with tech keyword boost
            boost = 2.0 if word in tech_keywords else 1.0
            features.append((count / total_words) * boost)
        else:
            features.append(0.0)
    
    # 3. Text characteristics (35-45)
    features.extend([
        len(words) / 20.0,  # Length normalized
        len(set(words)) / max(len(words), 1),  # Diversity ratio
        sum(1 for w in words if w in tech_keywords) / max(len(words), 1),  # Tech keyword density
        1 if 'not' in words or 'won\'t' in words or 'can\'t' in words else 0,  # Negation
        1 if any(x in text for x in ['slow', 'hang', 'freeze', 'lag']) else 0,  # Performance issue
        1 if any(x in text for x in ['error', 'fail', 'crash', 'problem']) else 0,  # Error keywords
        1 if any(x in text for x in ['network', 'wifi', 'internet', 'connection']) else 0,  # Network
        1 if any(x in text for x in ['screen', 'display', 'monitor', 'visual']) else 0,  # Display  
        1 if any(x in text for x in ['boot', 'start', 'startup', 'turn']) else 0,  # Boot issues
        1 if any(x in text for x in ['blue', 'bsod', 'crash', 'restart']) else 0  # System crash
    ])
    
    # 4. Character n-gram features (45-50)
    char_ngrams = []
    clean_text = ''.join(words)
    for i in range(len(clean_text) - 2):
        char_ngrams.append(clean_text[i:i+3])
    
    ngram_counts = Counter(char_ngrams)
    top_ngrams = ngram_counts.most_common(5)
    for i in range(5):
        if i < len(top_ngrams):
            features.append(top_ngrams[i][1] / max(len(char_ngrams), 1))
        else:
            features.append(0.0)
    
    # Ensure exactly vector_size features
    features = features[:vector_size]
    while len(features) < vector_size:
        features.append(0.0)
    
    # Normalize the vector
    feature_array = np.array(features)
    norm = np.linalg.norm(feature_array)
    if norm > 0:
        feature_array = feature_array / norm
    
    return feature_array.reshape(1, -1)

def load_issues_database():
    """Load issues from JSON file"""
    try:
        with open('issues.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        # Return default issues if file doesn't exist
        return [
            {
                "problem": "screen flickering Windows display",
                "solution": "taskkill /F /IM explorer.exe && start explorer.exe",
                "description": "Restarts Windows Explorer, which often fixes screen flickering issues and display problems."
            },
            {
                "problem": "wifi internet connection not working",
                "solution": "netsh winsock reset && ipconfig /release && ipconfig /renew",
                "description": "Resets network stack and renews IP address to fix internet connectivity issues."
            },
            {
                "problem": "computer won't boot startup issue",
                "solution": "sfc /scannow",
                "description": "Runs System File Checker to repair corrupted system files that prevent booting."
            },
            {
                "problem": "slow performance computer running slow",
                "solution": "tasklist /svc && taskkill /F /IM chrome.exe",
                "description": "Lists running processes and kills Chrome which often uses excessive memory."
            },
            {
                "problem": "blue screen BSOD crash",
                "solution": "chkdsk /f C:",
                "description": "Runs disk check to fix file system errors that cause blue screen crashes."
            }
        ]

def find_best_match(user_error, issues):
    """Find the best matching issue using AI embeddings"""
    if not user_error.strip():
        return None, 0.0
    
    user_embedding = get_embedding(user_error)
    best_match = None
    best_score = 0.0
    
    for issue in issues:
        issue_embedding = get_embedding(issue['problem'])
        try:
            similarity = cosine_similarity(user_embedding, issue_embedding)[0][0]
        except:
            # Fallback similarity calculation
            similarity = 0.0
        
        if similarity > best_score:
            best_score = similarity
            best_match = issue
    
    return best_match, best_score

def get_confidence_display(confidence):
    """Convert confidence score to user-friendly display"""
    if confidence >= 0.9:
        return "> 90%"
    elif confidence >= 0.8:
        return "> 80%"
    elif confidence >= 0.7:
        return "> 70%"
    elif confidence >= 0.6:
        return "> 60%"
    elif confidence >= 0.5:
        return "> 50%"
    else:
        return "Low Confidence"

@app.route('/')
def index():
    """Homepage with error input form"""
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze_error():
    """Analyze user error and find best matching solution"""
    try:
        data = request.get_json()
        user_error = data.get('error', '').strip()
        
        if not user_error:
            return jsonify({'error': 'No error message provided'}), 400
        
        # Load issues database
        issues = load_issues_database()
        
        # Find best match
        best_match, confidence = find_best_match(user_error, issues)
        
        if best_match is None or confidence < 0.1:
            return jsonify({'error': 'No matching solution found'}), 404
        
        # Store the command in session for execution but don't expose it
        from flask import session
        session['pending_command'] = best_match['solution']
        session['pending_description'] = best_match['description']
        
        return jsonify({
            'success': True,
            'problem': best_match['problem'],
            'description': best_match['description'],
            'confidence_display': get_confidence_display(confidence),
            'user_error': user_error,
            'solution_available': True
        })
        
    except Exception as e:
        return jsonify({'error': f'Analysis failed: {str(e)}'}), 500

@app.route('/execute', methods=['POST'])
def execute_command():
    """Simulate command execution safely - NEVER actually executes system commands"""
    try:
        from flask import session
        
        # Get the command from session instead of user input
        command = session.get('pending_command', '')
        description = session.get('pending_description', '')
        
        if not command:
            return jsonify({'error': 'No pending command found. Please analyze an issue first.'}), 400
        
        # Log the command for debugging purposes only
        print(f"Command simulation requested: {command}")
        
        # SECURITY: Always simulate - never execute actual system commands
        # This prevents command injection vulnerabilities
        simulated_outputs = {
            'taskkill /F /IM explorer.exe && start explorer.exe': 'SUCCESS: Terminated process "explorer.exe".\nSUCCESS: Started process "explorer.exe".',
            'netsh winsock reset && ipconfig /release && ipconfig /renew': 'Successfully reset the Winsock Catalog.\nWindows IP Configuration\nNo operation can be performed on Local Area Connection while it has its media disconnected.\nWindows IP Configuration\nIP Address successfully renewed.',
            'sfc /scannow': 'Beginning system scan. This process will take some time.\nWindows Resource Protection found corrupt files and successfully repaired them.',
            'tasklist /svc && taskkill /F /IM chrome.exe': 'Image Name                     PID Services\nchrome.exe                    1234 N/A\nSUCCESS: Terminated process "chrome.exe".',
            'chkdsk /f C:': 'The type of the file system is NTFS.\nVolume label is Windows.\nWindows will now check the disk.\nFile system verification is complete.'
        }
        
        # Generate appropriate simulated output
        if command in simulated_outputs:
            output = simulated_outputs[command]
        else:
            output = f'[SIMULATED] Command "{command}" executed successfully.\n\nNOTE: This is a secure demo environment. All commands are simulated for safety.\nIn a real deployment, this tool would provide instructions for manual execution.'
        
        return jsonify({
            'success': True,
            'output': output,
            'error': '',
            'return_code': 0,
            'command': command,
            'simulation_mode': True
        })
        
    except Exception as e:
        return jsonify({'error': f'Request processing failed: {str(e)}'}), 500

@app.route('/health')
def health_check():
    """Health check endpoint"""
    ai_status = "available" if model is not None else "fallback mode"
    return jsonify({
        'status': 'healthy',
        'ai_components': ai_status,
        'version': '1.0.0'
    })

if __name__ == '__main__':
    # Try to initialize AI components
    print("Starting FixMate AI...")
    ai_initialized = initialize_ai_components()
    if ai_initialized:
        print("AI components loaded successfully")
    else:
        print("Running in fallback mode without transformers")
    
    # Run the Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
