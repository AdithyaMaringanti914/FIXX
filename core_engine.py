#!/usr/bin/env python3
"""
FixMate AI - Core Engine with Enhanced Logging and Caching
"""

import json
import logging
import time
import threading
from datetime import datetime
from pathlib import Path
from collections import defaultdict
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

class TaskLogger:
    """Enhanced task manager with persistent logging"""
    
    def __init__(self, max_logs=1000):
        self.logs = []
        self.max_logs = max_logs
        self.lock = threading.Lock()
        self.logs_dir = Path("logs")
        self.logs_dir.mkdir(exist_ok=True)
        self.log_file = self.logs_dir / "task_manager.log"
        
        # Load existing logs if they exist
        self.load_persistent_logs()
        
    def load_persistent_logs(self):
        """Load logs from persistent storage"""
        try:
            if self.log_file.exists():
                with open(self.log_file, 'r') as f:
                    for line in f:
                        try:
                            log_entry = json.loads(line.strip())
                            self.logs.append(log_entry)
                        except json.JSONDecodeError:
                            continue
                            
                # Keep only recent logs
                self.logs = self.logs[-self.max_logs:]
                
        except Exception as e:
            logging.error(f"Error loading persistent logs: {e}")
            
    def log(self, message, level="INFO", category="GENERAL"):
        """Log a message with timestamp and category"""
        
        log_entry = {
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'level': level,
            'category': category,
            'message': message
        }
        
        with self.lock:
            self.logs.append(log_entry)
            
            # Maintain max logs limit
            if len(self.logs) > self.max_logs:
                self.logs = self.logs[-self.max_logs:]
                
            # Write to persistent storage
            try:
                with open(self.log_file, 'a') as f:
                    f.write(json.dumps(log_entry) + '\n')
            except Exception as e:
                logging.error(f"Error writing to log file: {e}")
                
    def get_recent_logs(self, count=50):
        """Get recent logs"""
        with self.lock:
            return self.logs[-count:] if count < len(self.logs) else self.logs.copy()
            
    def clear_logs(self):
        """Clear all logs"""
        with self.lock:
            self.logs.clear()
            try:
                self.log_file.unlink(missing_ok=True)
            except Exception as e:
                logging.error(f"Error clearing log file: {e}")
                
    def get_logs_by_category(self, category, count=100):
        """Get logs filtered by category"""
        with self.lock:
            filtered = [log for log in self.logs if log['category'] == category]
            return filtered[-count:] if count < len(filtered) else filtered

class EnhancedCache:
    """Log-based caching system that persists data"""
    
    def __init__(self, cache_dir="cache_data"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.memory_cache = {}
        self.access_log = []
        self.lock = threading.Lock()
        
    def _get_cache_file(self, key):
        """Get cache file path for a key"""
        # Create safe filename from key
        safe_key = "".join(c for c in key if c.isalnum() or c in ('-', '_')).rstrip()
        return self.cache_dir / f"{safe_key}.json"
        
    def get(self, key):
        """Get value from cache"""
        with self.lock:
            # Check memory cache first
            if key in self.memory_cache:
                self.access_log.append(f"HIT: {key} (memory)")
                return self.memory_cache[key]
                
            # Check persistent cache
            cache_file = self._get_cache_file(key)
            if cache_file.exists():
                try:
                    with open(cache_file, 'r') as f:
                        data = json.load(f)
                        
                    # Update memory cache
                    self.memory_cache[key] = data['value']
                    self.access_log.append(f"HIT: {key} (disk)")
                    return data['value']
                    
                except Exception as e:
                    self.access_log.append(f"ERROR: {key} - {e}")
                    
            self.access_log.append(f"MISS: {key}")
            return None
            
    def set(self, key, value, ttl=3600):
        """Set value in cache with TTL"""
        with self.lock:
            # Update memory cache
            self.memory_cache[key] = value
            
            # Write to persistent cache
            cache_file = self._get_cache_file(key)
            try:
                cache_data = {
                    'value': value,
                    'timestamp': time.time(),
                    'ttl': ttl
                }
                
                with open(cache_file, 'w') as f:
                    json.dump(cache_data, f, indent=2)
                    
                self.access_log.append(f"SET: {key}")
                
            except Exception as e:
                self.access_log.append(f"ERROR SET: {key} - {e}")
                
    def cleanup_expired(self):
        """Clean up expired cache entries"""
        current_time = time.time()
        expired_files = []
        
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                with open(cache_file, 'r') as f:
                    data = json.load(f)
                    
                if current_time - data['timestamp'] > data['ttl']:
                    cache_file.unlink()
                    expired_files.append(cache_file.name)
                    
            except Exception as e:
                # Remove corrupted cache files
                cache_file.unlink(missing_ok=True)
                expired_files.append(f"{cache_file.name} (corrupted)")
                
        return expired_files
        
    def get_stats(self):
        """Get cache statistics"""
        recent_access = self.access_log[-100:] if len(self.access_log) > 100 else self.access_log
        hits = len([entry for entry in recent_access if "HIT" in entry])
        misses = len([entry for entry in recent_access if "MISS" in entry])
        total = hits + misses
        
        return {
            'hit_rate': (hits / total * 100) if total > 0 else 0,
            'memory_entries': len(self.memory_cache),
            'disk_entries': len(list(self.cache_dir.glob("*.json"))),
            'recent_access': recent_access[-10:]  # Last 10 accesses
        }

class FixMateEngine:
    """Core AI engine with enhanced caching and logging"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.task_logger = TaskLogger()
        self.cache = EnhancedCache()
        self.current_solution = None
        self.current_issue = None
        # Vectorizer-related attributes (initialized lazily)
        self.vectorizer = None
        self.issue_matrix = None
        self.issue_texts = None
        
        # Load issues database
        self.issues = self.load_issues_database()
        
        # Precompute and cache embeddings for better performance
        self.precompute_embeddings()
        
    def load_issues_database(self):
        """Load issues from JSON file with caching"""
        
        cache_key = "issues_database"
        cached_issues = self.cache.get(cache_key)
        
        if cached_issues:
            self.task_logger.log("Issues database loaded from cache", category="CACHE")
            return cached_issues
            
        try:
            with open('issues.json', 'r') as f:
                issues = json.load(f)
                
            # Cache the loaded issues
            self.cache.set(cache_key, issues, ttl=3600)  # Cache for 1 hour
            self.task_logger.log(f"Issues database loaded: {len(issues)} issues", category="DATA")
            return issues
            
        except FileNotFoundError:
            self.task_logger.log("Issues database file not found, using defaults", level="WARNING")
            default_issues = [
                {
                    "problem": "screen flickering Windows display glitch",
                    "solutions": [
                        {
                            "command": "taskkill /F /IM explorer.exe && start explorer.exe",
                            "description": "Restart Windows Explorer to fix display issues."
                        }
                    ]
                },
                {
                    "problem": "wifi internet connection not working network down",
                    "solutions": [
                        {
                            "command": "netsh winsock reset && ipconfig /release && ipconfig /renew",
                            "description": "Reset network stack and renew IP address."
                        }
                    ]
                },
                {
                    "problem": "computer running slow performance lag",
                    "solutions": [
                        {
                            "command": "tasklist /svc && taskkill /F /IM chrome.exe",
                            "description": "List processes and terminate memory-heavy Chrome."
                        }
                    ]
                }
            ]
            
            # Cache defaults
            self.cache.set(cache_key, default_issues, ttl=300)  # Cache for 5 minutes
            return default_issues
            
    def precompute_embeddings(self):
        """Precompute embeddings for all issues"""
        
        self.task_logger.log("Precomputing issue embeddings...", category="AI")
        
        for i, issue in enumerate(self.issues):
            cache_key = f"embedding_{hash(issue['problem'])}"
            
            if not self.cache.get(cache_key):
                embedding = self.get_embedding(issue['problem'])
                self.cache.set(cache_key, embedding.tolist(), ttl=86400)  # Cache for 24 hours
                
        self.task_logger.log(f"Embeddings cached for {len(self.issues)} issues", category="AI")
        
        # Build TF-IDF vectorizer for robust matching
        try:
            self._build_vectorizer()
            self.task_logger.log("TF-IDF vectorizer ready", category="AI")
        except Exception as e:
            self.task_logger.log(f"Vectorizer build failed: {e}", level="WARNING", category="AI")

    def _normalize_text(self, text: str) -> str:
        """Normalize text by lowercasing and expanding common synonyms.
        This improves recall for phrases like 'sound' → 'audio', 'net' → 'network', etc.
        """
        import re
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        
        # Simple synonym/alias replacements
        synonyms = {
            "bsod": "blue screen",
            "crash": "blue screen error",
            "net": "network",
            "wifi": "wi fi",
            "internet": "network",
            "sound": "audio",
            "speaker": "audio",
            "speakers": "audio",
            "headphone": "headphones",
            "mic": "microphone",
            "boot": "startup",
            "start up": "startup",
            "gpu": "graphics",
            "screen": "display",
            "mouse": "pointer",
            "touchpad": "pointer",
            "kb": "keyboard",
            "update": "windows update",
            "usb": "usb port",
        }
        for k, v in synonyms.items():
            text = re.sub(rf"\b{k}\b", v, text)
        
        return text

    def _build_vectorizer(self):
        """Build TF-IDF vectorizer and issue matrix from the issues database."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        
        # Collect issue texts (problem + solution descriptions) for richer context
        self.issue_texts = []
        for issue in self.issues:
            problem = issue.get("problem", "")
            # Combine descriptions if available
            descs = []
            for sol in issue.get("solutions", []):
                d = sol.get("description", "")
                if d:
                    descs.append(d)
            combined = problem + " " + " ".join(descs)
            self.issue_texts.append(self._normalize_text(combined))
        
        # Configure vectorizer for short tech phrases
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            min_df=1,
            max_features=5000,
        )
        self.issue_matrix = self.vectorizer.fit_transform(self.issue_texts)
        
    def get_embedding(self, text, vector_size=50):
        """Get enhanced semantic embedding with caching"""
        
        cache_key = f"embedding_{hash(text)}"
        cached_embedding = self.cache.get(cache_key)
        
        if cached_embedding:
            return np.array(cached_embedding)
            
        # Enhanced TF-IDF-like approach
        import re
        from collections import Counter
        
        # Clean and tokenize text
        text = text.lower()
        text = re.sub(r'[^a-zA-Z0-9\s]', ' ', text)
        words = text.split()
        
        if not words:
            embedding = np.zeros(vector_size)
        else:
            # Create word frequency vector
            word_counts = Counter(words)
            
            # Technical keywords get higher weight
            tech_keywords = {
                'screen', 'display', 'wifi', 'internet', 'network', 'slow', 'performance',
                'crash', 'error', 'boot', 'startup', 'audio', 'sound', 'usb', 'printer',
                'keyboard', 'mouse', 'driver', 'hardware', 'software', 'windows', 'system'
            }
            
            # Create enhanced embedding
            embedding = np.zeros(vector_size)
            
            for i, word in enumerate(words[:vector_size]):
                base_weight = word_counts[word] / len(words)
                
                # Boost technical keywords
                if word in tech_keywords:
                    base_weight *= 2.0
                    
                # Position weighting (earlier words are more important)
                position_weight = 1.0 - (i / len(words)) * 0.3
                
                embedding[i % vector_size] += base_weight * position_weight * 1000
                
        # Cache the embedding
        self.cache.set(cache_key, embedding.tolist(), ttl=86400)
        return embedding
        
    def find_best_match(self, user_error):
        """Find best matching issue with enhanced similarity"""
        
        self.task_logger.log(f"Analyzing: {user_error[:50]}...", category="AI")
        
        if not user_error.strip():
            return None, 0.0
            
        # Prefer TF-IDF vectorizer if available for consistent feature space
        best_match = None
        best_score = 0.0
        
        if self.vectorizer is not None and self.issue_matrix is not None:
            try:
                normalized = self._normalize_text(user_error)
                user_vec = self.vectorizer.transform([normalized])
                # Compute cosine similarity against all issues at once
                sims = cosine_similarity(user_vec, self.issue_matrix)[0]
                idx = int(np.argmax(sims))
                best_score = float(sims[idx])
                best_match = self.issues[idx]
                self.task_logger.log(f"TF-IDF match score: {best_score:.3f}", category="AI")
                return best_match, best_score
            except Exception as e:
                self.task_logger.log(f"TF-IDF matching failed: {e}", level="WARNING", category="AI")
                # Fallback below
        
        # Fallback to legacy embedding-based similarity
        user_embedding = self.get_embedding(user_error)
        
        
        best_match = None
        best_score = 0.0
        
        for issue in self.issues:
            # Get cached embedding
            cache_key = f"embedding_{hash(issue['problem'])}"
            cached_embedding = self.cache.get(cache_key)
            
            if cached_embedding:
                issue_embedding = np.array(cached_embedding)
            else:
                issue_embedding = self.get_embedding(issue['problem'])
                
            try:
                similarity = cosine_similarity(
                    user_embedding.reshape(1, -1), 
                    issue_embedding.reshape(1, -1)
                )[0][0]
            except:
                similarity = 0.0
                
            if similarity > best_score:
                best_score = similarity
                best_match = issue
                
        self.task_logger.log(f"Best match: {best_score:.3f} confidence", category="AI")
        return best_match, best_score
        
    def get_confidence_display(self, confidence):
        """Convert confidence to user-friendly display"""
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
            
    def analyze_issue(self, user_error):
        """Analyze user issue and return solution"""
        
        try:
            best_match, confidence = self.find_best_match(user_error)
            
            if best_match is None or confidence < 0.1:
                self.task_logger.log("No suitable match found", level="WARNING", category="AI")
                return {
                    'success': False,
                    'error': 'No matching solution found. Try describing your issue differently.'
                }
                
            # Normalize issue structure to ensure solutions list exists
            solutions = best_match.get('solutions')
            if not solutions and 'solution' in best_match:
                # Backward compatibility: single-field solution
                solutions = [{
                    'command': best_match['solution'],
                    'description': best_match.get('description', 'Auto-selected fix')
                }]
                best_match['solutions'] = solutions
                # Remove old keys to avoid confusion
                best_match.pop('solution', None)
                best_match.pop('description', None)

            # Store current issue and default solution (first)
            self.current_issue = best_match
            selected = solutions[0] if solutions else {'command': '', 'description': 'No solution available'}
            self.current_solution = {
                'command': selected.get('command', ''),
                'description': selected.get('description', 'Selected fix'),
                'problem': best_match.get('problem', '')
            }
            
            result = {
                'success': True,
                'problem': best_match['problem'],
                'confidence_display': self.get_confidence_display(confidence),
                'confidence': float(confidence),
                'user_error': user_error,
                'solution_available': True,
                'solutions': [
                    {
                        'id': i,
                        'command': s.get('command', ''),
                        'description': s.get('description', '')
                    }
                    for i, s in enumerate(solutions or [])
                ],
                'solution_count': len(solutions or [])
            }
            
            self.task_logger.log(f"Solution found: {result['confidence_display']}", category="AI")
            return result
            
        except Exception as e:
            error_msg = f"Analysis failed: {str(e)}"
            self.task_logger.log(error_msg, level="ERROR", category="AI")
            return {
                'success': False,
                'error': error_msg
            }
            
    def execute_solution(self):
        """Execute the current solution with actual command execution"""
        
        if not self.current_solution:
            self.task_logger.log("No solution available for execution", level="ERROR", category="EXECUTION")
            return {
                'success': False,
                'error': 'No solution available. Please analyze an issue first.'
            }
            
        command = self.current_solution.get('command', '')
        description = self.current_solution.get('description', '')
        
        self.task_logger.log(f"Executing solution: {description}", category="EXECUTION")
        self.task_logger.log(f"Running command: {command}", category="EXECUTION")
        
        try:
            # Import subprocess for actual command execution
            import subprocess
            import platform
            import ctypes
            import sys
            
            # Check if we're on Windows (where most of these commands are designed for)
            is_windows = platform.system().lower() == 'windows'
            
            if is_windows:
                # Check for commands that typically require Administrator rights
                admin_required_tokens = {"sfc", "dism", "netsh", "chkdsk", "sc ", "reg "}
                requires_admin = any(tok in command.lower() for tok in admin_required_tokens)
                is_admin = False
                try:
                    is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
                except Exception:
                    is_admin = False

                if requires_admin and not is_admin:
                    # Attempt dynamic elevation via UAC and run the command in an elevated helper
                    try:
                        from pathlib import Path
                        import tempfile
                        import base64
                        import json
                        import time

                        runner = Path(__file__).parent / "elevated_runner.py"
                        if not runner.exists():
                            msg = (
                                "Administrator privileges are required for this fix, and dynamic elevation helper "
                                "is missing. Please relaunch FixMate as Administrator."
                            )
                            self.task_logger.log(msg, level="ERROR", category="EXECUTION")
                            return {
                                'success': False,
                                'output': '',
                                'error': msg,
                                'return_code': 1,
                                'command': command,
                                'simulation_mode': False
                            }

                        out_path = Path(tempfile.gettempdir()) / f"fixmate_elevated_{int(time.time())}.json"
                        cmd64 = base64.b64encode(command.encode('utf-8')).decode('ascii')
                        params = f'"{str(runner)}" --cmd64 "{cmd64}" --out "{str(out_path)}" --timeout 60'

                        self.task_logger.log(
                            "Admin rights required. Prompting for elevation (UAC)...",
                            category="EXECUTION",
                        )
                        rc = ctypes.windll.shell32.ShellExecuteW(
                            None,
                            "runas",
                            sys.executable,
                            params,
                            None,
                            1,
                        )

                        if rc <= 32:
                            msg = (
                                "Failed to prompt for Administrator permission. Please accept UAC or "
                                "relaunch FixMate as Administrator."
                            )
                            self.task_logger.log(msg, level="ERROR", category="EXECUTION")
                            return {
                                'success': False,
                                'output': '',
                                'error': msg,
                                'return_code': 1,
                                'command': command,
                                'simulation_mode': False
                            }

                        # Wait for elevated runner to write output
                        deadline = time.time() + 75
                        while time.time() < deadline:
                            if out_path.exists():
                                try:
                                    data = json.loads(out_path.read_text(encoding='utf-8'))
                                    # Clean up temp file
                                    try:
                                        out_path.unlink(missing_ok=True)
                                    except Exception:
                                        pass
                                    # Mirror result to caller
                                    if data.get('success'):
                                        self.task_logger.log("Elevated command executed successfully", category="EXECUTION")
                                        return {
                                            'success': True,
                                            'output': data.get('output', '') or "Command completed successfully.",
                                            'error': data.get('error', ''),
                                            'return_code': data.get('return_code', 0),
                                            'command': command,
                                            'simulation_mode': False
                                        }
                                    else:
                                        self.task_logger.log(
                                            f"Elevated command failed with return code {data.get('return_code')}",
                                            level="ERROR",
                                            category="EXECUTION",
                                        )
                                        return {
                                            'success': False,
                                            'output': data.get('output', ''),
                                            'error': data.get('error', '') or f"Command failed with return code {data.get('return_code')}",
                                            'return_code': data.get('return_code', 1),
                                            'command': command,
                                            'simulation_mode': False
                                        }
                                except Exception:
                                    # If file exists but not yet fully written, wait a bit
                                    pass
                            time.sleep(0.5)

                        msg = (
                            "Elevation started but no output was produced in time. "
                            "Please confirm the UAC prompt and try again."
                        )
                        self.task_logger.log(msg, level="ERROR", category="EXECUTION")
                        return {
                            'success': False,
                            'output': '',
                            'error': msg,
                            'return_code': 1,
                            'command': command,
                            'simulation_mode': False
                        }
                    except Exception as e:
                        msg = f"Dynamic elevation failed: {e}"
                        self.task_logger.log(msg, level="ERROR", category="EXECUTION")
                        return {
                            'success': False,
                            'output': '',
                            'error': msg,
                            'return_code': 1,
                            'command': command,
                            'simulation_mode': False
                        }
                # Execute actual command on Windows
                result = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=30  # 30 second timeout for safety
                )
                
                output = result.stdout
                error = result.stderr
                return_code = result.returncode
                
                if return_code == 0:
                    self.task_logger.log("Command executed successfully", category="EXECUTION")
                    return {
                        'success': True,
                        'output': output or "Command completed successfully.",
                        'error': error,
                        'return_code': return_code,
                        'command': command,
                        'simulation_mode': False
                    }
                else:
                    self.task_logger.log(f"Command failed with return code {return_code}", level="ERROR", category="EXECUTION")
                    return {
                        'success': False,
                        'output': output,
                        'error': error or f"Command failed with return code {return_code}",
                        'return_code': return_code,
                        'command': command,
                        'simulation_mode': False
                    }
            else:
                # For non-Windows systems, provide informative message
                self.task_logger.log("Windows commands detected on non-Windows system", level="WARNING", category="EXECUTION")
                return {
                    'success': False,
                    'output': '',
                    'error': f'This command is designed for Windows systems: {command}\nCurrent system: {platform.system()}\nPlease run this on a Windows computer.',
                    'return_code': 1,
                    'command': command,
                    'simulation_mode': False
                }
                
        except subprocess.TimeoutExpired:
            error_msg = "Command timed out after 30 seconds"
            self.task_logger.log(error_msg, level="ERROR", category="EXECUTION")
            return {
                'success': False,
                'output': '',
                'error': error_msg,
                'return_code': 124,
                'command': command,
                'simulation_mode': False
            }
        except Exception as e:
            error_msg = f"Failed to execute command: {str(e)}"
            self.task_logger.log(error_msg, level="ERROR", category="EXECUTION")
            return {
                'success': False,
                'output': '',
                'error': error_msg,
                'return_code': 1,
                'command': command,
                'simulation_mode': False
            }

    def execute_all_solutions(self):
        """Execute all solutions for the current matched issue sequentially."""
        if not self.current_issue or 'solutions' not in self.current_issue:
            self.task_logger.log("No issue/solutions to execute", level="ERROR", category="EXECUTION")
            return {
                'success': False,
                'error': 'No solutions available. Analyze an issue first.',
                'results': []
            }

        results = []
        overall_success = True
        for i, sol in enumerate(self.current_issue['solutions']):
            self.current_solution = {
                'command': sol.get('command', ''),
                'description': sol.get('description', ''),
                'problem': self.current_issue.get('problem', '')
            }
            result = self.execute_solution()
            result['solution_id'] = i
            results.append(result)
            if not result.get('success'):
                overall_success = False

        return {
            'success': overall_success,
            'results': results,
            'problem': self.current_issue.get('problem', '')
        }

    def autopilot_fix(self, user_error=None, run_all=True):
        """Analyze and automatically apply fixes.

        - If user_error is provided, analyze and execute fixes for that input.
        - If run_all is True, executes all steps; otherwise executes the selected step.
        Returns a structured result with analysis and execution outcomes.
        """
        try:
            if user_error:
                analysis = self.analyze_issue(user_error)
                if not analysis.get('success'):
                    return {
                        'success': False,
                        'error': 'Analysis failed; no matching issue',
                        'analysis': analysis
                    }
            else:
                # If no error provided, ensure there is a current issue
                if not self.current_issue:
                    return {
                        'success': False,
                        'error': 'No issue analyzed. Provide an error or analyze first.'
                    }

            execution = self.execute_all_solutions() if run_all else self.execute_solution()
            return {
                'success': execution.get('success', False),
                'analysis': {
                    'problem': self.current_issue.get('problem', ''),
                    'solution_count': len(self.current_issue.get('solutions', []))
                },
                'execution': execution
            }
        except Exception as e:
            err = f"Autopilot failed: {e}"
            self.task_logger.log(err, level="ERROR", category="EXECUTION")
            return {
                'success': False,
                'error': err
            }
        
    def get_system_stats(self):
        """Get system and engine statistics"""
        
        cache_stats = self.cache.get_stats()
        recent_logs = self.task_logger.get_recent_logs(10)
        
        return {
            'cache_stats': cache_stats,
            'recent_logs': recent_logs,
            'issues_count': len(self.issues),
            'current_solution': self.current_solution is not None
        }
        
    def cleanup_resources(self):
        """Clean up expired cache and old logs"""
        
        self.task_logger.log("Starting resource cleanup...", category="MAINTENANCE")
        
        # Clean expired cache entries
        expired = self.cache.cleanup_expired()
        if expired:
            self.task_logger.log(f"Cleaned {len(expired)} expired cache entries", category="MAINTENANCE")
            
        # Clean old log entries (keep last 1000)
        if len(self.task_logger.logs) > 1000:
            removed = len(self.task_logger.logs) - 1000
            self.task_logger.logs = self.task_logger.logs[-1000:]
            self.task_logger.log(f"Cleaned {removed} old log entries", category="MAINTENANCE")
            
        self.task_logger.log("Resource cleanup completed", category="MAINTENANCE")
