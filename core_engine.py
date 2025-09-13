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
                    "solution": "taskkill /F /IM explorer.exe && start explorer.exe",
                    "description": "Restarts Windows Explorer to fix display issues."
                },
                {
                    "problem": "wifi internet connection not working network down",
                    "solution": "netsh winsock reset && ipconfig /release && ipconfig /renew",
                    "description": "Resets network stack and renews IP address."
                },
                {
                    "problem": "computer running slow performance lag",
                    "solution": "tasklist /svc && taskkill /F /IM chrome.exe",
                    "description": "Lists processes and terminates memory-heavy Chrome."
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
                
            # Store current solution for execution
            self.current_solution = best_match
            
            result = {
                'success': True,
                'problem': best_match['problem'],
                'description': best_match['description'],
                'confidence_display': self.get_confidence_display(confidence),
                'user_error': user_error,
                'solution_available': True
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
            
        command = self.current_solution['solution']
        description = self.current_solution['description']
        
        self.task_logger.log(f"Executing solution: {description}", category="EXECUTION")
        self.task_logger.log(f"Running command: {command}", category="EXECUTION")
        
        try:
            # Import subprocess for actual command execution
            import subprocess
            import platform
            
            # Check if we're on Windows (where most of these commands are designed for)
            is_windows = platform.system().lower() == 'windows'
            
            if is_windows:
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
