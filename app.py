# import os
# import json
# import subprocess
# import sys
# import numpy as np
# from datetime import datetime
# from flask import Flask, render_template, request, jsonify
# from sklearn.metrics.pairwise import cosine_similarity
# import ctypes

# app = Flask(__name__)
# app.secret_key = os.environ.get('SESSION_SECRET', 'dev-secret-key')

# # Global variables for AI components (will be initialized when packages are available)
# model = None
# tokenizer = None

# # Execution log file path
# EXECUTION_LOG_FILE = 'execution_log.json'

# def is_admin():
#     """Check if script is running as administrator"""
#     try:
#         return ctypes.windll.shell32.IsUserAnAdmin()
#     except:
#         return False

# def initialize_ai_components():
#     """Initialize Hugging Face transformers components if available"""
#     global model, tokenizer
#     try:
#         from transformers import AutoTokenizer, AutoModel
#         import torch
        
#         model_name = "sentence-transformers/all-MiniLM-L6-v2"
#         tokenizer = AutoTokenizer.from_pretrained(model_name)
#         model = AutoModel.from_pretrained(model_name)
#         print("AI components initialized successfully")
#         return True
#     except ImportError as e:
#         print(f"Transformers not available yet: {e}")
#         return False
#     except Exception as e:
#         print(f"Error initializing AI components: {e}")
#         return False

# def load_execution_log():
#     """Load existing execution log or create empty list"""
#     try:
#         with open(EXECUTION_LOG_FILE, 'r') as f:
#             return json.load(f)
#     except FileNotFoundError:
#         return []
#     except json.JSONDecodeError:
#         print("Warning: Execution log file corrupted, starting fresh")
#         return []

# def save_execution_log(log_entries):
#     """Save execution log to file"""
#     try:
#         with open(EXECUTION_LOG_FILE, 'w') as f:
#             json.dump(log_entries, f, indent=2, ensure_ascii=False)
#     except Exception as e:
#         print(f"Error saving execution log: {e}")

# def log_execution(user_problem, matched_problem, solution_description, command, execution_result):
#     """Log an execution attempt to the JSON file"""
#     log_entries = load_execution_log()
    
#     log_entry = {
#         "timestamp": datetime.now().isoformat(),
#         "user_problem": user_problem,
#         "matched_problem": matched_problem,
#         "solution_description": solution_description,
#         "command_executed": command,
#         "execution_success": execution_result.get('success', False),
#         "return_code": execution_result.get('return_code', -1),
#         "output": execution_result.get('output', ''),
#         "error": execution_result.get('error', ''),
#         "simulation_mode": execution_result.get('simulation_mode', False),
#         "session_id": request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
#     }
    
#     log_entries.append(log_entry)
#     save_execution_log(log_entries)
    
#     print(f"Logged execution: {user_problem[:50]}... -> Success: {execution_result.get('success', False)}")

# def get_embedding(text):
#     """Get embedding for text using enhanced semantic matching"""
#     if model is None or tokenizer is None:
#         return get_enhanced_embedding(text)
    
#     try:
#         from transformers import AutoTokenizer, AutoModel
#         import torch
        
#         inputs = tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
#         with torch.no_grad():
#             outputs = model(**inputs)
#             embeddings = outputs.last_hidden_state.mean(dim=1)
#         return embeddings.numpy()
#     except Exception as e:
#         print(f"Error getting embedding: {e}")
#         return get_enhanced_embedding(text)

# def get_enhanced_embedding(text, vector_size=50):
#     """Enhanced semantic embedding using TF-IDF-like approach with available packages"""
#     import re
#     from collections import Counter
    
#     text = text.lower()
#     text = re.sub(r'[^a-zA-Z0-9\s]', ' ', text)
#     words = text.split()
    
#     if not words:
#         return np.zeros((1, vector_size))
    
#     word_counts = Counter(words)
#     tech_keywords = {
#         'screen', 'flickering', 'display', 'wifi', 'internet', 'connection', 
#         'network', 'boot', 'startup', 'slow', 'performance', 'blue', 'screen',
#         'bsod', 'crash', 'error', 'issue', 'problem', 'windows', 'computer',
#         'system', 'file', 'disk', 'memory', 'cpu', 'process', 'service',
#         'audio', 'sound', 'speaker', 'headphone', 'usb', 'port', 'printer',
#         'keyboard', 'mouse', 'touchpad', 'update', 'permission', 'access',
#         'registry', 'search', 'taskbar', 'menu', 'defender', 'firewall',
#         'cache', 'clear', 'clean', 'temporary', 'temp'
#     }
    
#     features = []
#     for keyword in sorted(tech_keywords)[:25]:
#         features.append(1 if keyword in word_counts else 0)
    
#     total_words = len(words)
#     common_words = word_counts.most_common(15)
#     for i in range(15):
#         if i < len(common_words):
#             word, count = common_words[i]
#             boost = 2.0 if word in tech_keywords else 1.0
#             features.append((count / total_words) * boost)
#         else:
#             features.append(0.0)
    
#     # Add semantic features
#     features.extend([
#         len(words) / 20.0,
#         len(set(words)) / max(len(words), 1),
#         sum(1 for w in words if w in tech_keywords) / max(len(words), 1),
#         1 if 'not' in words or 'won\'t' in words or 'can\'t' in words else 0,
#         1 if any(x in text for x in ['slow', 'hang', 'freeze', 'lag']) else 0,
#         1 if any(x in text for x in ['error', 'fail', 'crash', 'problem']) else 0,
#         1 if any(x in text for x in ['network', 'wifi', 'internet', 'connection']) else 0,
#         1 if any(x in text for x in ['screen', 'display', 'monitor', 'visual']) else 0,
#         1 if any(x in text for x in ['boot', 'start', 'startup', 'turn']) else 0,
#         1 if any(x in text for x in ['blue', 'bsod', 'crash', 'restart']) else 0,
#         1 if any(x in text for x in ['cache', 'clear', 'clean', 'temporary']) else 0
#     ])
    
#     features = features[:vector_size]
#     while len(features) < vector_size:
#         features.append(0.0)
    
#     feature_array = np.array(features)
#     norm = np.linalg.norm(feature_array)
#     if norm > 0:
#         feature_array = feature_array / norm
    
#     return feature_array.reshape(1, -1)

# def load_issues_database():
#     """Load issues from JSON file with the new structure"""
#     try:
#         with open('issues.json', 'r') as f:
#             return json.load(f)
#     except FileNotFoundError:
#         print("issues.json not found, using fallback data")
#         return [
#             {
#                 "problem": "screen flickering / display glitches",
#                 "solutions": [
#                     {
#                         "command": "taskkill /F /IM explorer.exe && start explorer.exe",
#                         "description": "Restart Windows Explorer, which often fixes flickering."
#                     }
#                 ]
#             },
#             {
#                 "problem": "clear cache / temporary files cleanup",
#                 "solutions": [
#                     {
#                         "command": "del /q /s \"%temp%\\*\" 2>nul",
#                         "description": "Clear temporary files from the system temp folder."
#                     },
#                     {
#                         "command": "cleanmgr /sagerun:1",
#                         "description": "Run Disk Cleanup to remove temporary files and system cache."
#                     },
#                     {
#                         "command": "ipconfig /flushdns",
#                         "description": "Clear DNS cache to resolve network issues."
#                     }
#                 ]
#             },
#             {
#                 "problem": "wifi internet connection not working",
#                 "solutions": [
#                     {
#                         "command": "netsh winsock reset",
#                         "description": "Reset network stack to fix connection issues."
#                     },
#                     {
#                         "command": "ipconfig /release && ipconfig /renew",
#                         "description": "Release and renew IP address configuration."
#                     }
#                 ]
#             },
#             {
#                 "problem": "computer slow performance issues",
#                 "solutions": [
#                     {
#                         "command": "tasklist /svc",
#                         "description": "List all running processes and services to identify resource hogs."
#                     }
#                 ]
#             }
#         ]

# def find_best_match(user_error, issues):
#     """Find the best matching issue using AI embeddings"""
#     if not user_error.strip():
#         return None, 0.0
    
#     user_embedding = get_embedding(user_error)
#     best_match = None
#     best_score = 0.0
    
#     for issue in issues:
#         # Create a searchable text combining problem and all solution descriptions
#         searchable_text = issue['problem']
#         if 'solutions' in issue:
#             for solution in issue['solutions']:
#                 searchable_text += " " + solution.get('description', '')
        
#         issue_embedding = get_embedding(searchable_text)
#         try:
#             similarity = cosine_similarity(user_embedding, issue_embedding)[0][0]
#         except:
#             similarity = 0.0
        
#         if similarity > best_score:
#             best_score = similarity
#             best_match = issue
    
#     return best_match, best_score

# def get_confidence_display(confidence):
#     """Convert confidence score to user-friendly display"""
#     if confidence >= 0.9: return "> 90%"
#     elif confidence >= 0.8: return "> 80%"
#     elif confidence >= 0.7: return "> 70%"
#     elif confidence >= 0.6: return "> 60%"
#     elif confidence >= 0.5: return "> 50%"
#     else: return "Low Confidence"

# def make_json_serializable(obj):
#     """Convert numpy types to native Python types for JSON serialization"""
#     if isinstance(obj, (np.integer, np.floating)):
#         return obj.item()
#     elif isinstance(obj, np.ndarray):
#         return obj.tolist()
#     elif isinstance(obj, dict):
#         return {key: make_json_serializable(value) for key, value in obj.items()}
#     elif isinstance(obj, list):
#         return [make_json_serializable(item) for item in obj]
#     else:
#         return obj

# @app.route('/')
# def index():
#     return render_template('enhanced_index.html')

# @app.route('/analyze', methods=['POST'])
# def analyze_error():
#     try:
#         data = request.get_json()
#         user_error = data.get('error', '').strip()
        
#         if not user_error:
#             return jsonify({'error': 'No error message provided'}), 400
        
#         issues = load_issues_database()
#         best_match, confidence = find_best_match(user_error, issues)
        
#         if best_match is None or confidence < 0.1:
#             return jsonify({'error': 'No matching solution found'}), 404
        
#         # Store in session with JSON-safe data
#         from flask import session
#         session['matched_issue'] = make_json_serializable(best_match)
#         session['user_error'] = user_error
#         session['confidence'] = float(confidence)  # Ensure it's a native float
        
#         # Format solutions for frontend
#         solutions = []
#         if 'solutions' in best_match:
#             for i, solution in enumerate(best_match['solutions']):
#                 solutions.append({
#                     'id': i,
#                     'command': solution['command'],
#                     'description': solution['description']
#                 })
        
#         return jsonify({
#             'success': True,
#             'problem': best_match['problem'],
#             'confidence_display': get_confidence_display(confidence),
#             'user_error': user_error,
#             'solutions': solutions,
#             'solution_count': len(solutions)
#         })
        
#     except Exception as e:
#         print(f"Analysis error: {e}")
#         return jsonify({'error': f'Analysis failed: {str(e)}'}), 500

# @app.route('/execute', methods=['POST'])
# def execute_command():
#     try:
#         from flask import session
#         data = request.get_json()
#         solution_id = data.get('solution_id', 0)
        
#         matched_issue = session.get('matched_issue')
#         user_error = session.get('user_error', '')
        
#         if not matched_issue or 'solutions' not in matched_issue:
#             return jsonify({'error': 'No pending solutions found. Please analyze an issue first.'}), 400
        
#         if solution_id >= len(matched_issue['solutions']):
#             return jsonify({'error': 'Invalid solution ID'}), 400
        
#         selected_solution = matched_issue['solutions'][solution_id]
#         command = selected_solution['command']
#         description = selected_solution['description']
        
#         # Execute the command
#         result = subprocess.run(
#             command,
#             shell=True,
#             capture_output=True,
#             text=True,
#             timeout=30  # Add timeout for safety
#         )

#         # Prepare execution result
#         execution_result = {
#             'success': result.returncode == 0,
#             'output': result.stdout.strip(),
#             'error': result.stderr.strip(),
#             'return_code': result.returncode,
#             'command': command,
#             'simulation_mode': False,
#             'solution_id': solution_id,
#             'description': description
#         }

#         # Log the execution
#         log_execution(
#             user_problem=user_error,
#             matched_problem=matched_issue['problem'],
#             solution_description=description,
#             command=command,
#             execution_result=execution_result
#         )

#         return jsonify(execution_result)

#     except subprocess.TimeoutExpired:
#         return jsonify({'error': 'Command execution timed out (30s limit)'}), 500
#     except Exception as e:
#         print(f"Execution error: {e}")
#         # Log failed execution attempt
#         try:
#             from flask import session
#             matched_issue = session.get('matched_issue', {})
#             log_execution(
#                 user_problem=session.get('user_error', 'Unknown'),
#                 matched_problem=matched_issue.get('problem', 'Unknown'),
#                 solution_description='Execution failed',
#                 command='Unknown',
#                 execution_result={
#                     'success': False,
#                     'error': str(e),
#                     'return_code': -1,
#                     'simulation_mode': False
#                 }
#             )
#         except:
#             pass
        
#         return jsonify({'error': f'Request processing failed: {str(e)}'}), 500

# @app.route('/execute-all', methods=['POST'])
# def execute_all_solutions():
#     """Execute all solutions for the current problem sequentially"""
#     try:
#         from flask import session
#         matched_issue = session.get('matched_issue')
#         user_error = session.get('user_error', '')
        
#         if not matched_issue or 'solutions' not in matched_issue:
#             return jsonify({'error': 'No pending solutions found. Please analyze an issue first.'}), 400
        
#         results = []
#         overall_success = True
        
#         for i, solution in enumerate(matched_issue['solutions']):
#             command = solution['command']
#             description = solution['description']
            
#             try:
#                 result = subprocess.run(
#                     command,
#                     shell=True,
#                     capture_output=True,
#                     text=True,
#                     timeout=30
#                 )
                
#                 execution_result = {
#                     'success': result.returncode == 0,
#                     'output': result.stdout.strip(),
#                     'error': result.stderr.strip(),
#                     'return_code': result.returncode,
#                     'command': command,
#                     'description': description,
#                     'solution_id': i
#                 }
                
#                 results.append(execution_result)
                
#                 if result.returncode != 0:
#                     overall_success = False
                
#                 # Log each execution
#                 log_execution(
#                     user_problem=user_error,
#                     matched_problem=matched_issue['problem'],
#                     solution_description=description,
#                     command=command,
#                     execution_result=execution_result
#                 )
                
#             except subprocess.TimeoutExpired:
#                 execution_result = {
#                     'success': False,
#                     'output': '',
#                     'error': 'Command timed out (30s limit)',
#                     'return_code': -1,
#                     'command': command,
#                     'description': description,
#                     'solution_id': i
#                 }
#                 results.append(execution_result)
#                 overall_success = False
            
#             except Exception as e:
#                 execution_result = {
#                     'success': False,
#                     'output': '',
#                     'error': str(e),
#                     'return_code': -1,
#                     'command': command,
#                     'description': description,
#                     'solution_id': i
#                 }
#                 results.append(execution_result)
#                 overall_success = False
        
#         return jsonify({
#             'success': overall_success,
#             'results': results,
#             'total_solutions': len(results),
#             'successful_solutions': sum(1 for r in results if r['success'])
#         })
        
#     except Exception as e:
#         print(f"Batch execution error: {e}")
#         return jsonify({'error': f'Batch execution failed: {str(e)}'}), 500

# @app.route('/logs')
# def get_execution_logs():
#     """Return execution logs with optional filtering"""
#     try:
#         logs = load_execution_log()
        
#         limit = int(request.args.get('limit', 50))
#         filter_success = request.args.get('success')
        
#         if filter_success is not None:
#             filter_success = filter_success.lower() == 'true'
#             logs = [log for log in logs if log.get('execution_success') == filter_success]
        
#         logs = sorted(logs, key=lambda x: x.get('timestamp', ''), reverse=True)[:limit]
        
#         return jsonify({
#             'success': True,
#             'logs': logs,
#             'total_count': len(load_execution_log())
#         })
#     except Exception as e:
#         return jsonify({'error': f'Failed to retrieve logs: {str(e)}'}), 500

# @app.route('/stats')
# def get_stats():
#     """Return execution statistics"""
#     try:
#         logs = load_execution_log()
        
#         total_executions = len(logs)
#         successful_executions = sum(1 for log in logs if log.get('execution_success', False))
        
#         success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
        
#         # Get recent activity (last 24 hours)
#         from datetime import datetime, timedelta
#         now = datetime.now()
#         yesterday = now - timedelta(days=1)
        
#         recent_logs = []
#         for log in logs:
#             try:
#                 log_time = datetime.fromisoformat(log.get('timestamp', ''))
#                 if log_time >= yesterday:
#                     recent_logs.append(log)
#             except:
#                 continue
        
#         # Count most common problems
#         problem_counts = {}
#         for log in logs:
#             problem = log.get('matched_problem', 'Unknown')
#             problem_counts[problem] = problem_counts.get(problem, 0) + 1
        
#         most_common_problems = sorted(problem_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
#         return jsonify({
#             'success': True,
#             'stats': {
#                 'total_executions': total_executions,
#                 'successful_executions': successful_executions,
#                 'success_rate': round(success_rate, 1),
#                 'recent_activity_24h': len(recent_logs),
#                 'most_common_problems': most_common_problems,
#                 'ai_mode': 'available' if model is not None else 'fallback'
#             }
#         })
#     except Exception as e:
#         return jsonify({'error': f'Failed to retrieve stats: {str(e)}'}), 500

# @app.route('/health')
# def health_check():
#     ai_status = "available" if model is not None else "fallback mode"
#     return jsonify({
#         'status': 'healthy',
#         'ai_components': ai_status,
#         'version': '1.1.1'
#     })

# if __name__ == '__main__':
#     if not is_admin():
#         print("Requesting administrator privileges...")
#         ctypes.windll.shell32.ShellExecuteW(
#             None, "runas", sys.executable, __file__, None, 1
#         )
#         sys.exit(0)

#     print("Starting FixMate AI with Administrator rights...")
#     ai_initialized = initialize_ai_components()
#     if ai_initialized:
#         print("AI components loaded successfully")
#     else:
#         print("Running in fallback mode without transformers")
    
#     # Initialize execution log file if it doesn't exist
#     if not os.path.exists(EXECUTION_LOG_FILE):
#         save_execution_log([])
#         print(f"Created execution log file: {EXECUTION_LOG_FILE}")
    
#     app.run(host='0.0.0.0', port=5000, debug=True)
import os
import json
import subprocess
import sys
import numpy as np
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session
from sklearn.metrics.pairwise import cosine_similarity
import ctypes
import threading
import time
import psutil

# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

app = Flask(__name__)
app.secret_key = os.environ.get('SESSION_SECRET', 'dev-secret-key')

# Global variables
plugin_manager = None
plugin_loading_status = "initializing"
plugin_error = None

# Execution log file path
EXECUTION_LOG_FILE = 'execution_log.json'

def is_admin():
    """Check if script is running as administrator"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def load_plugins_in_background():
    """Load plugins in background thread after Flask starts"""
    global plugin_manager, plugin_loading_status, plugin_error
    
    try:
        plugin_loading_status = "loading"
        print("Background: Starting plugin initialization...")
        
        # Give Flask time to start
        time.sleep(2)
        
        from plugin_manager import initialize_plugin_system, PluginManager
        
        plugin_config = {
            'model_name': 'sentence-transformers/all-MiniLM-L6-v2',
            'tfidf_weight': 0.3,
            'neural_weight': 0.7
        }
        
        print("Background: Creating plugin manager...")
        plugin_manager = initialize_plugin_system(plugin_config)
        
        if plugin_manager and plugin_manager.active_plugin:
            plugin_loading_status = "loaded"
            print(f"Background: Plugin system loaded: {plugin_manager.active_plugin.get_name()}")
        else:
            plugin_loading_status = "fallback"
            print("Background: No plugins available, using fallback mode")
            
    except Exception as e:
        plugin_loading_status = "error"
        plugin_error = str(e)
        print(f"Background: Plugin loading failed: {e}")

def get_embedding(text):
    """Get embedding using plugin system with fallback"""
    global plugin_manager, plugin_loading_status
    
    if plugin_loading_status == "loaded" and plugin_manager and plugin_manager.active_plugin:
        try:
            return plugin_manager.get_embedding(text)
        except Exception as e:
            print(f"Plugin embedding failed, using fallback: {e}")
            return get_enhanced_embedding(text)
    else:
        # Use fallback method
        return get_enhanced_embedding(text)

def get_enhanced_embedding(text, vector_size=50):
    """Enhanced semantic embedding using TF-IDF-like approach"""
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
    
    # Add semantic features
    features.extend([
        len(words) / 20.0,
        len(set(words)) / max(len(words), 1),
        sum(1 for w in words if w in tech_keywords) / max(len(words), 1),
        1 if 'not' in words or 'won\'t' in words or 'can\'t' in words else 0,
        1 if any(x in text for x in ['slow', 'hang', 'freeze', 'lag']) else 0,
        1 if any(x in text for x in ['error', 'fail', 'crash', 'problem']) else 0,
        1 if any(x in text for x in ['network', 'wifi', 'internet', 'connection']) else 0,
        1 if any(x in text for x in ['screen', 'display', 'monitor', 'visual']) else 0,
        1 if any(x in text for x in ['boot', 'start', 'startup', 'turn']) else 0,
        1 if any(x in text for x in ['blue', 'bsod', 'crash', 'restart']) else 0,
        1 if any(x in text for x in ['cache', 'clear', 'clean', 'temporary']) else 0
    ])
    
    features = features[:vector_size]
    while len(features) < vector_size:
        features.append(0.0)
    
    feature_array = np.array(features)
    norm = np.linalg.norm(feature_array)
    if norm > 0:
        feature_array = feature_array / norm
    
    return feature_array.reshape(1, -1)

def load_execution_log():
    """Load existing execution log or create empty list"""
    try:
        with open(EXECUTION_LOG_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        print("Warning: Execution log file corrupted, starting fresh")
        return []

def save_execution_log(log_entries):
    """Save execution log to file"""
    try:
        with open(EXECUTION_LOG_FILE, 'w') as f:
            json.dump(log_entries, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving execution log: {e}")

def log_execution(user_problem, matched_problem, solution_description, command, execution_result):
    """Log an execution attempt to the JSON file"""
    log_entries = load_execution_log()
    
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "user_problem": user_problem,
        "matched_problem": matched_problem,
        "solution_description": solution_description,
        "command_executed": command,
        "execution_success": execution_result.get('success', False),
        "return_code": execution_result.get('return_code', -1),
        "output": execution_result.get('output', ''),
        "error": execution_result.get('error', ''),
        "simulation_mode": execution_result.get('simulation_mode', False),
        "session_id": request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
    }
    
    log_entries.append(log_entry)
    save_execution_log(log_entries)

def load_issues_database():
    """Load issues from JSON file with fallback data"""
    try:
        with open('issues.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("issues.json not found, using fallback data")
        return [
            {
                "problem": "screen flickering / display glitches",
                "solutions": [
                    {
                        "command": "taskkill /F /IM explorer.exe && start explorer.exe",
                        "description": "Restart Windows Explorer, which often fixes flickering."
                    }
                ]
            },
            {
                "problem": "clear cache / temporary files cleanup",
                "solutions": [
                    {
                        "command": "del /q /s \"%temp%\\*\" 2>nul",
                        "description": "Clear temporary files from the system temp folder."
                    },
                    {
                        "command": "cleanmgr /sagerun:1",
                        "description": "Run Disk Cleanup to remove temporary files and system cache."
                    },
                    {
                        "command": "ipconfig /flushdns",
                        "description": "Clear DNS cache to resolve network issues."
                    }
                ]
            },
            {
                "problem": "wifi internet connection not working",
                "solutions": [
                    {
                        "command": "netsh winsock reset",
                        "description": "Reset network stack to fix connection issues."
                    },
                    {
                        "command": "ipconfig /release && ipconfig /renew",
                        "description": "Release and renew IP address configuration."
                    }
                ]
            },
            {
                "problem": "computer slow performance issues",
                "solutions": [
                    {
                        "command": "tasklist /svc",
                        "description": "List all running processes and services to identify resource hogs."
                    }
                ]
            }
        ]

def find_best_match(user_error, issues):
    """Find the best matching issue using embeddings"""
    if not user_error.strip():
        return None, 0.0
    
    user_embedding = get_embedding(user_error)
    best_match = None
    best_score = 0.0
    
    for issue in issues:
        searchable_text = issue['problem']
        if 'solutions' in issue:
            for solution in issue['solutions']:
                searchable_text += " " + solution.get('description', '')
        
        issue_embedding = get_embedding(searchable_text)
        try:
            similarity = cosine_similarity(user_embedding, issue_embedding)[0][0]
        except:
            similarity = 0.0
        
        if similarity > best_score:
            best_score = similarity
            best_match = issue
    
    return best_match, best_score

def get_confidence_display(confidence):
    """Convert confidence score to user-friendly display"""
    if confidence >= 0.9: return "> 90%"
    elif confidence >= 0.8: return "> 80%"
    elif confidence >= 0.7: return "> 70%"
    elif confidence >= 0.6: return "> 60%"
    elif confidence >= 0.5: return "> 50%"
    else: return "Low Confidence"

def make_json_serializable(obj):
    """Convert numpy types to native Python types for JSON serialization"""
    if isinstance(obj, (np.integer, np.floating)):
        return obj.item()
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: make_json_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [make_json_serializable(item) for item in obj]
    else:
        return obj

# Flask Routes
@app.route('/')
def index():
    return render_template('enhanced_index.html')

@app.route('/analyze', methods=['POST'])
def analyze_error():
    try:
        data = request.get_json()
        user_error = data.get('error', '').strip()
        
        if not user_error:
            return jsonify({'error': 'No error message provided'}), 400
        
        issues = load_issues_database()
        best_match, confidence = find_best_match(user_error, issues)
        
        if best_match is None or confidence < 0.1:
            return jsonify({'error': 'No matching solution found'}), 404
        
        session['matched_issue'] = make_json_serializable(best_match)
        session['user_error'] = user_error
        session['confidence'] = float(confidence)
        
        solutions = []
        if 'solutions' in best_match:
            for i, solution in enumerate(best_match['solutions']):
                solutions.append({
                    'id': i,
                    'command': solution['command'],
                    'description': solution['description']
                })
        
        return jsonify({
            'success': True,
            'problem': best_match['problem'],
            'confidence_display': get_confidence_display(confidence),
            'user_error': user_error,
            'solutions': solutions,
            'solution_count': len(solutions)
        })
        
    except Exception as e:
        return jsonify({'error': f'Analysis failed: {str(e)}'}), 500

@app.route('/execute', methods=['POST'])
def execute_command():
    try:
        data = request.get_json()
        solution_id = data.get('solution_id', 0)
        
        matched_issue = session.get('matched_issue')
        user_error = session.get('user_error', '')
        
        if not matched_issue or 'solutions' not in matched_issue:
            return jsonify({'error': 'No pending solutions found. Please analyze an issue first.'}), 400
        
        if solution_id >= len(matched_issue['solutions']):
            return jsonify({'error': 'Invalid solution ID'}), 400
        
        selected_solution = matched_issue['solutions'][solution_id]
        command = selected_solution['command']
        description = selected_solution['description']
        
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )

        execution_result = {
            'success': result.returncode == 0,
            'output': result.stdout.strip(),
            'error': result.stderr.strip(),
            'return_code': result.returncode,
            'command': command,
            'simulation_mode': False,
            'solution_id': solution_id,
            'description': description
        }

        log_execution(
            user_problem=user_error,
            matched_problem=matched_issue['problem'],
            solution_description=description,
            command=command,
            execution_result=execution_result
        )

        return jsonify(execution_result)

    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Command execution timed out (30s limit)'}), 500
    except Exception as e:
        return jsonify({'error': f'Request processing failed: {str(e)}'}), 500

@app.route('/execute-all', methods=['POST'])
def execute_all_solutions():
    """Execute all solutions sequentially"""
    try:
        matched_issue = session.get('matched_issue')
        user_error = session.get('user_error', '')
        
        if not matched_issue or 'solutions' not in matched_issue:
            return jsonify({'error': 'No pending solutions found. Please analyze an issue first.'}), 400
        
        results = []
        overall_success = True
        
        for i, solution in enumerate(matched_issue['solutions']):
            command = solution['command']
            description = solution['description']
            
            try:
                result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=30)
                
                execution_result = {
                    'success': result.returncode == 0,
                    'output': result.stdout.strip(),
                    'error': result.stderr.strip(),
                    'return_code': result.returncode,
                    'command': command,
                    'description': description,
                    'solution_id': i
                }
                
                results.append(execution_result)
                
                if result.returncode != 0:
                    overall_success = False
                
                log_execution(user_error, matched_issue['problem'], description, command, execution_result)
                
            except Exception as e:
                execution_result = {
                    'success': False,
                    'output': '',
                    'error': str(e),
                    'return_code': -1,
                    'command': command,
                    'description': description,
                    'solution_id': i
                }
                results.append(execution_result)
                overall_success = False
        
        return jsonify({
            'success': overall_success,
            'results': results,
            'total_solutions': len(results),
            'successful_solutions': sum(1 for r in results if r['success'])
        })
        
    except Exception as e:
        return jsonify({'error': f'Batch execution failed: {str(e)}'}), 500

@app.route('/logs')
def get_execution_logs():
    """Return execution logs"""
    try:
        logs = load_execution_log()
        limit = int(request.args.get('limit', 50))
        filter_success = request.args.get('success')
        
        if filter_success is not None:
            filter_success = filter_success.lower() == 'true'
            logs = [log for log in logs if log.get('execution_success') == filter_success]
        
        logs = sorted(logs, key=lambda x: x.get('timestamp', ''), reverse=True)[:limit]
        
        return jsonify({'success': True, 'logs': logs, 'total_count': len(load_execution_log())})
    except Exception as e:
        return jsonify({'error': f'Failed to retrieve logs: {str(e)}'}), 500

@app.route('/stats')
def get_stats():
    """Return execution statistics"""
    try:
        logs = load_execution_log()
        total_executions = len(logs)
        successful_executions = sum(1 for log in logs if log.get('execution_success', False))
        success_rate = (successful_executions / total_executions * 100) if total_executions > 0 else 0
        
        from datetime import timedelta
        now = datetime.now()
        yesterday = now - timedelta(days=1)
        
        recent_logs = []
        for log in logs:
            try:
                log_time = datetime.fromisoformat(log.get('timestamp', ''))
                if log_time >= yesterday:
                    recent_logs.append(log)
            except:
                continue
        
        problem_counts = {}
        for log in logs:
            problem = log.get('matched_problem', 'Unknown')
            problem_counts[problem] = problem_counts.get(problem, 0) + 1
        
        most_common_problems = sorted(problem_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        ai_mode = "loading" if plugin_loading_status == "loading" else \
                 "available" if plugin_loading_status == "loaded" else "fallback"
        
        return jsonify({
            'success': True,
            'stats': {
                'total_executions': total_executions,
                'successful_executions': successful_executions,
                'success_rate': round(success_rate, 1),
                'recent_activity_24h': len(recent_logs),
                'most_common_problems': most_common_problems,
                'ai_mode': ai_mode
            }
        })
    except Exception as e:
        return jsonify({'error': f'Failed to retrieve stats: {str(e)}'}), 500

# Plugin management routes
@app.route('/plugins')
def get_plugin_info():
    """Return plugin status"""
    global plugin_loading_status, plugin_error, plugin_manager
    
    if plugin_loading_status == "loading":
        return jsonify({
            'success': True,
            'available_plugins': [],
            'plugin_info': {},
            'active_plugin': None,
            'status': 'loading',
            'message': 'Plugins are loading in the background...'
        })
    elif plugin_loading_status == "error":
        return jsonify({
            'success': True,
            'available_plugins': [],
            'plugin_info': {},
            'active_plugin': None,
            'status': 'error',
            'message': f'Plugin loading failed: {plugin_error}',
            'error': plugin_error
        })
    elif plugin_loading_status == "loaded" and plugin_manager:
        return jsonify({
            'success': True,
            'available_plugins': plugin_manager.get_available_plugins(),
            'plugin_info': plugin_manager.get_plugin_info(),
            'active_plugin': plugin_manager.active_plugin.get_name() if plugin_manager.active_plugin else None,
            'status': 'loaded'
        })
    else:
        return jsonify({
            'success': True,
            'available_plugins': [],
            'plugin_info': {},
            'active_plugin': None,
            'status': 'fallback',
            'message': 'Running in fallback mode (enhanced TF-IDF)'
        })

@app.route('/plugins/switch', methods=['POST'])
def switch_plugin():
    """Switch to a different plugin"""
    if plugin_loading_status != "loaded" or not plugin_manager:
        return jsonify({'error': 'Plugins not loaded yet'}), 400
    
    try:
        data = request.get_json()
        plugin_name = data.get('plugin_name')
        
        if not plugin_name:
            return jsonify({'error': 'Plugin name not provided'}), 400
        
        if plugin_manager.set_active_plugin(plugin_name):
            return jsonify({
                'success': True,
                'message': f'Switched to plugin: {plugin_name}',
                'active_plugin': plugin_name
            })
        else:
            return jsonify({'error': f'Failed to switch to plugin: {plugin_name}'}), 400
    except Exception as e:
        return jsonify({'error': f'Plugin switch failed: {str(e)}'}), 500

@app.route('/plugins/benchmark', methods=['POST'])
def benchmark_plugins():
    """Benchmark plugins"""
    if plugin_loading_status != "loaded" or not plugin_manager:
        return jsonify({'error': 'Plugins not loaded yet'}), 400
    
    try:
        data = request.get_json()
        test_queries = data.get('test_queries', [
            "screen flickering display problem",
            "wifi internet connection not working", 
            "computer running slow performance issues"
        ])
        
        results = {}
        available_plugins = plugin_manager.get_available_plugins()
        
        for plugin_name in available_plugins:
            plugin_manager.set_active_plugin(plugin_name)
            plugin_results = []
            
            for query in test_queries:
                start_time = time.time()
                try:
                    embedding = plugin_manager.get_embedding(query)
                    execution_time = time.time() - start_time
                    
                    plugin_results.append({
                        'query': query,
                        'success': True,
                        'execution_time': execution_time,
                        'embedding_dimension': embedding.shape[1] if len(embedding.shape) > 1 else len(embedding)
                    })
                except Exception as e:
                    plugin_results.append({
                        'query': query,
                        'success': False,
                        'error': str(e),
                        'execution_time': time.time() - start_time
                    })
            
            successful_results = [r for r in plugin_results if r['success']]
            avg_time = sum(r['execution_time'] for r in successful_results) / len(successful_results) if successful_results else 0
            success_rate = len(successful_results) / len(test_queries) * 100
            
            results[plugin_name] = {
                'detailed_results': plugin_results,
                'summary': {
                    'success_rate': success_rate,
                    'average_execution_time': avg_time,
                    'total_queries': len(test_queries)
                }
            }
        
        plugin_manager.auto_select_best_plugin()
        
        return jsonify({
            'success': True,
            'benchmark_results': results,
            'active_plugin': plugin_manager.active_plugin.get_name()
        })
        
    except Exception as e:
        return jsonify({'error': f'Benchmark failed: {str(e)}'}), 500

@app.route('/health')
def health_check():
    """Health check with plugin status"""
    global plugin_loading_status, plugin_manager
    
    plugin_status = plugin_loading_status
    active_plugin = "none"
    
    if plugin_loading_status == "loaded" and plugin_manager and plugin_manager.active_plugin:
        active_plugin = plugin_manager.active_plugin.get_name()
    
    return jsonify({
        'status': 'healthy',
        'ai_components': plugin_status,
        'active_plugin': active_plugin,
        'available_plugins': plugin_manager.get_available_plugins() if plugin_manager else [],
        'version': '1.2.0'
    })

# ------------------------------
# System metrics endpoint (for dashboard stats)
# ------------------------------
def _safe_disk_percent() -> float | None:
    try:
        if os.name == 'nt':
            sys_drive = os.environ.get('SystemDrive', 'C:')
            return float(psutil.disk_usage(f"{sys_drive}\\").percent)
        return float(psutil.disk_usage('/').percent)
    except Exception:
        return None

def _collect_system_metrics() -> dict:
    # CPU and memory
    try:
        cpu = float(psutil.cpu_percent(interval=0.2))
    except Exception:
        cpu = None
    try:
        mem = float(psutil.virtual_memory().percent)
    except Exception:
        mem = None

    # Disk
    disk = _safe_disk_percent()

    # Network throughput
    net_up_bps = None
    net_down_bps = None
    try:
        ctrs1 = psutil.net_io_counters()
        t1 = time.time()
        time.sleep(0.15)
        ctrs2 = psutil.net_io_counters()
        t2 = time.time()
        dt = max(t2 - t1, 0.001)
        net_down_bps = (ctrs2.bytes_recv - ctrs1.bytes_recv) / dt
        net_up_bps = (ctrs2.bytes_sent - ctrs1.bytes_sent) / dt
    except Exception:
        pass

    # Temperature (best-effort) and battery
    temperature_c = None
    try:
        if hasattr(psutil, 'sensors_temperatures'):
            temps = psutil.sensors_temperatures()
            if temps:
                for _name, entries in temps.items():
                    if entries:
                        temperature_c = float(entries[0].current)
                        break
    except Exception:
        pass

    battery_percent = None
    try:
        if hasattr(psutil, 'sensors_battery'):
            bat = psutil.sensors_battery()
            if bat is not None and bat.percent is not None:
                battery_percent = float(bat.percent)
    except Exception:
        pass

    return {
        'cpu': cpu,
        'memory': mem,
        'disk': disk,
        'net_up_bps': net_up_bps,
        'net_down_bps': net_down_bps,
        'temperature_c': temperature_c,
        'battery_percent': battery_percent,
    }

@app.route('/system/metrics')
def system_metrics():
    try:
        metrics = _collect_system_metrics()
        return jsonify({'success': True, 'metrics': metrics})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    if not is_admin():
        print("Requesting administrator privileges...")
        try:
            params = f'"{__file__}"'
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, params, None, 1
            )
        except Exception as e:
            print(f"Elevation request failed: {e}")
            ret = 0
        # On success, ShellExecuteW returns a value > 32. Otherwise, continue without elevation.
        if ret and ret > 32:
            # Elevated child process will relaunch app.py; exit current process.
            sys.exit(0)
        else:
            print("Elevation was declined or failed; continuing without admin rights.")

    print("Starting FixMate AI...")
    
    # Initialize execution log
    if not os.path.exists(EXECUTION_LOG_FILE):
        save_execution_log([])
        print(f"Created execution log file: {EXECUTION_LOG_FILE}")
    
    # Start plugin loading in background thread
    print("Starting plugin loading in background...")
    plugin_thread = threading.Thread(target=load_plugins_in_background, daemon=True)
    plugin_thread.start()
    
    print("Flask server starting immediately...")
    print("Plugins will load in background - check /plugins endpoint for status")
    # Hint the URL and try to open the default browser
    try:
        import webbrowser
        url = 'http://127.0.0.1:5000/'
        print(f"Visit {url} in your browser")
        webbrowser.open(url)
    except Exception as e:
        print(f"Could not open browser automatically: {e}")

    # Start Flask immediately
    app.run(host='0.0.0.0', port=5000, debug=True)
