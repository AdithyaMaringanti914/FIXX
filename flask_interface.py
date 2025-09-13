#!/usr/bin/env python3
"""
FixMate AI - Enhanced Flask Web Interface (Fallback)
"""

import os
import json
import logging
import secrets
import sys
import time
from flask import Flask, render_template, request, jsonify, session
from core_engine import FixMateEngine, TaskLogger

def create_app():
    """Create and configure Flask app"""
    
    app = Flask(__name__)
    
    # SECURITY: Secure session secret handling
    session_secret = os.environ.get('SESSION_SECRET')
    default_key = 'dev-secret-key-2024'
    
    if not session_secret:
        # Generate a secure random key for development
        session_secret = secrets.token_hex(32)
        logger = logging.getLogger(__name__)
        logger.warning("No SESSION_SECRET environment variable set. Using auto-generated secure key for this session.")
        logger.warning("For production deployment, set SESSION_SECRET environment variable to a secure random value.")
    elif session_secret == default_key:
        # CRITICAL: Fail startup if using the known default key
        logger = logging.getLogger(__name__)
        logger.error("SECURITY ERROR: Using default session secret key!")
        logger.error("This is a critical security vulnerability that allows session forgery.")
        logger.error("Set SESSION_SECRET environment variable to a secure random value.")
        sys.exit(1)
    
    app.secret_key = session_secret
    
    # Initialize core components
    engine = FixMateEngine()
    task_logger = TaskLogger()
    
    # SECURITY: Server-side command storage to prevent session tampering
    pending_commands = {}  # Maps session IDs to pending commands
    
    # SECURITY: CSRF protection helpers
    def generate_csrf_token():
        """Generate a secure CSRF token"""
        if 'csrf_token' not in session:
            session['csrf_token'] = secrets.token_hex(32)
        return session['csrf_token']
    
    def validate_csrf_token(token):
        """Validate CSRF token from header or body"""
        if not token:
            # Try to get token from header if not provided
            token = request.headers.get('X-CSRFToken')
        return token and session.get('csrf_token') == token
    
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    @app.route('/')
    def index():
        """Homepage with enhanced interface"""
        task_logger.log("Web interface accessed", category="WEB")
        return render_template('enhanced_index.html')
        
    @app.route('/csrf-token')
    def csrf_token():
        """Get CSRF token for secure form submissions"""
        token = generate_csrf_token()
        return jsonify({'csrf_token': token})
        
    @app.route('/analyze', methods=['POST'])
    def analyze_error():
        """Analyze user error with enhanced logging"""
        try:
            data = request.get_json()
            
            # SECURITY: Validate CSRF token (check body first, then header)
            csrf_token = data.get('csrf_token') if data else None
            if not csrf_token:
                csrf_token = request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in analyze request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403
            
            user_error = data.get('error', '').strip()
            
            if not user_error:
                task_logger.log("Empty error submission", level="WARNING", category="WEB")
                return jsonify({'error': 'No error message provided'}), 400
                
            task_logger.log(f"Web analysis request: {user_error[:50]}...", category="WEB")
            
            # Use core engine for analysis
            result = engine.analyze_issue(user_error)
            
            if result.get('success'):
                # SECURITY: Store solution server-side by session ID to prevent tampering
                session_id = session.get('session_id')
                if not session_id:
                    session_id = secrets.token_hex(16)
                    session['session_id'] = session_id
                
                pending_commands[session_id] = {
                    'command': engine.current_solution['solution'],
                    'description': engine.current_solution['description'],
                    'timestamp': time.time()
                }
                task_logger.log("Solution stored server-side", category="WEB")
                
            return jsonify(result)
            
        except Exception as e:
            error_msg = f'Analysis failed: {str(e)}'
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500
            
    @app.route('/execute', methods=['POST'])
    def execute_command():
        """Execute solution with enhanced safety"""
        try:
            # SECURITY: Validate CSRF token (check body first, then header)
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token')
            if not csrf_token:
                csrf_token = request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in execute request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403
            
            # SECURITY: Get solution from server-side storage by session ID
            session_id = session.get('session_id')
            if not session_id or session_id not in pending_commands:
                task_logger.log("No pending command found for session", level="WARNING", category="WEB")
                return jsonify({'error': 'No pending command found. Please analyze an issue first.'}), 400
            
            command_data = pending_commands[session_id]
            command = command_data['command']
            description = command_data['description']
            
            # Clean up executed command
            del pending_commands[session_id]
                
            task_logger.log(f"Web execution request: {description[:50]}...", category="WEB")
            
            # Use core engine for execution
            result = engine.execute_solution()
            
            if result.get('success'):
                task_logger.log("Web execution successful", category="WEB")
            else:
                task_logger.log("Web execution failed", level="ERROR", category="WEB")
                
            return jsonify(result)
            
        except Exception as e:
            error_msg = f'Execution failed: {str(e)}'
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500
            
    @app.route('/health')
    def health_check():
        """Enhanced health check with system stats"""
        try:
            stats = engine.get_system_stats()
            cache_stats = stats['cache_stats']
            
            health_info = {
                'status': 'healthy',
                'ai_components': 'enhanced fallback mode',
                'version': '2.0.0',
                'cache_hit_rate': f"{cache_stats['hit_rate']:.1f}%",
                'cached_entries': cache_stats['memory_entries'] + cache_stats['disk_entries'],
                'issues_loaded': stats['issues_count'],
                'interface': 'web'
            }
            
            task_logger.log("Health check accessed", category="WEB")
            return jsonify(health_info)
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return jsonify({
                'status': 'error',
                'error': str(e),
                'interface': 'web'
            }), 500
            
    @app.route('/logs')
    def get_logs():
        """Get recent task logs"""
        try:
            category = request.args.get('category', None)
            count = int(request.args.get('count', 50))
            
            if category:
                logs = task_logger.get_logs_by_category(category, count)
            else:
                logs = task_logger.get_recent_logs(count)
                
            return jsonify({
                'success': True,
                'logs': logs,
                'count': len(logs)
            })
            
        except Exception as e:
            logger.error(f"Log retrieval failed: {e}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
            
    @app.route('/stats')
    def get_stats():
        """Get system statistics"""
        try:
            stats = engine.get_system_stats()
            task_logger.log("Stats requested via web", category="WEB")
            return jsonify({
                'success': True,
                'stats': stats
            })
            
        except Exception as e:
            logger.error(f"Stats retrieval failed: {e}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
            
    @app.route('/cleanup')
    def cleanup_resources():
        """Trigger resource cleanup"""
        try:
            engine.cleanup_resources()
            task_logger.log("Manual cleanup triggered via web", category="MAINTENANCE")
            return jsonify({
                'success': True,
                'message': 'Resource cleanup completed'
            })
            
        except Exception as e:
            logger.error(f"Cleanup failed: {e}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
            
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False)
