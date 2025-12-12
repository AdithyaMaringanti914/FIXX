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
from flask import Flask, render_template, request, jsonify, session, Response, stream_with_context
from core_engine import FixMateEngine, TaskLogger
from fixmate_assistant import handle_request, classify_intent, reload_kb
from recipe_learning import (
    upsert_unknown_issue,
    get_candidate_unknowns,
    propose_recipe_for_unknown,
    list_pending_drafts,
    get_draft,
    approve_draft,
    reject_draft,
)
from executor import execute_step
from executor import (
    open_task_manager,
    open_network_settings,
    open_wifi_settings,
    open_proxy_settings,
    run_network_troubleshooter,
    open_services_manager,
    restart_network_adapter,
    clear_temp_files,
    optimize_high_cpu,
    fix_slow_performance,
    update_drivers,
    open_windows_update,
    open_update_history,
    open_sound_settings,
    open_bluetooth_settings,
    open_search_settings,
)
from security_tools import (
    get_defender_status,
    get_firewall_status,
    run_defender_quick_scan,
    set_defender_realtime,
    update_defender_signatures,
    set_firewall_enabled,
    list_startup_entries,
    list_suspicious_processes,
    disable_startup_entry,
    kill_suspicious_process,
    explain_threat,
)
import threading
import secrets
import time
import platform
import ctypes
from dataclasses import dataclass, field
import psutil
import subprocess
from typing import Optional
from pathlib import Path

try:
    from reasoning import infer_root_cause
except Exception:
    try:
        from agent_output.phaseB.files.reasoning import infer_root_cause
    except Exception:
        infer_root_cause = None
try:
    from plan_rewriter import rewrite_plan
except Exception:
    try:
        from agent_output.phaseB.files.plan_rewriter import rewrite_plan
    except Exception:
        rewrite_plan = None
def _env_bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    v = str(v).strip().lower()
    return v in ("1","true","yes","y","on")
ENABLE_REASONING = _env_bool("ENABLE_REASONING", True)
ENABLE_PLAN_REWRITER = _env_bool("ENABLE_PLAN_REWRITER", True)
# Runtime state for network throughput calculations
_NET_LAST = None
_NET_LAST_TIME = None
AI_ANNOTATION_CONSENT = True
OS_AUTONOMY_CONSENT = False

def _safe_disk_percent() -> Optional[float]:
    """Best-effort disk usage percent for the system drive.
    Works across Windows and Unix-like systems.
    """
    try:
        # Prefer Windows system drive when available
        if os.name == 'nt':
            sys_drive = os.environ.get('SystemDrive', 'C:')
            return float(psutil.disk_usage(f"{sys_drive}\\").percent)
        # Fallback to root on Unix
        return float(psutil.disk_usage('/').percent)
    except Exception:
        return None

def _collect_system_metrics() -> dict:
    """Collect system metrics for dashboard display.
    Includes CPU, memory, disk usage, network up/down throughput,
    temperature (best-effort), and battery percent.
    """
    global _NET_LAST, _NET_LAST_TIME

    # CPU and memory
    try:
        cpu = float(psutil.cpu_percent(interval=0.2))
    except Exception:
        cpu = None
    try:
        mem = float(psutil.virtual_memory().percent)
    except Exception:
        mem = None
    cpu_freq_current = None
    cpu_freq_max = None
    try:
        fr = psutil.cpu_freq()
        if fr:
            cpu_freq_current = float(fr.current)
            cpu_freq_max = float(fr.max or 0)
    except Exception:
        pass

    # Disk usage
    disk = _safe_disk_percent()
    disk_total_gb = None
    disk_used_gb = None
    disk_model = None
    try:
        if os.name == 'nt':
            sys_drive = os.environ.get('SystemDrive', 'C:')
            du = psutil.disk_usage(sys_drive + '\\')
        else:
            du = psutil.disk_usage('/')
        if du:
            disk_total_gb = float(du.total) / (1024**3)
            disk_used_gb = float(du.used) / (1024**3)
    except Exception:
        pass
    try:
        if os.name == 'nt':
            w = subprocess.run('wmic diskdrive get Model,Size /format:list', shell=True, capture_output=True, text=True, timeout=2)
            if w.returncode == 0:
                for line in w.stdout.splitlines():
                    t = line.strip()
                    if t.lower().startswith('model='):
                        disk_model = t.split('=', 1)[1].strip()
                        if disk_model:
                            break
    except Exception:
        pass

    # Network throughput (bytes per second)
    net_up_bps = None
    net_down_bps = None
    try:
        counters = psutil.net_io_counters()
        now = time.time()
        if _NET_LAST is not None and _NET_LAST_TIME is not None:
            dt = max(now - _NET_LAST_TIME, 0.001)
            net_down_bps = (counters.bytes_recv - _NET_LAST.bytes_recv) / dt
            net_up_bps = (counters.bytes_sent - _NET_LAST.bytes_sent) / dt
        _NET_LAST = counters
        _NET_LAST_TIME = now
    except Exception:
        pass
    gpu_util = None
    gpu_clock_mhz = None
    vram_used_mb = None
    vram_total_mb = None
    try:
        ns = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,clocks.gr,memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=2)
        if ns.returncode == 0:
            line = None
            for l in ns.stdout.splitlines():
                if l.strip():
                    line = l.strip()
                    break
            if line:
                parts = [p.strip() for p in line.split(',')]
                if len(parts) >= 4:
                    try:
                        gpu_util = float(parts[0])
                    except Exception:
                        gpu_util = None
                    try:
                        gpu_clock_mhz = float(parts[1])
                    except Exception:
                        gpu_clock_mhz = None
                    try:
                        vram_used_mb = float(parts[2])
                    except Exception:
                        vram_used_mb = None
                    try:
                        vram_total_mb = float(parts[3])
                    except Exception:
                        vram_total_mb = None
    except Exception:
        pass
    # Temperature (best-effort; may be None on some systems)
    temperature_c = None
    temperature_source = None
    try:
        if hasattr(psutil, 'sensors_temperatures'):
            temps = psutil.sensors_temperatures()
            if temps:
                for _name, entries in temps.items():
                    if entries:
                        temperature_c = float(entries[0].current)
                        temperature_source = 'psutil'
                        break
    except Exception:
        pass
    try:
        if temperature_c is None and platform.system().lower() == 'windows':
            ps = subprocess.run(
                'powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-WmiObject -Namespace root/wmi -Class MSAcpi_ThermalZoneTemperature | Select-Object -ExpandProperty CurrentTemperature"',
                shell=True,
                capture_output=True,
                text=True,
                timeout=3
            )
            if ps.returncode == 0:
                vals = [v for v in ps.stdout.splitlines() if v.strip().isdigit()]
                temps_buf = []
                for v in vals:
                    try:
                        k10 = float(v.strip())
                        c = (k10 / 10.0) - 273.15
                        if -50.0 < c < 150.0:
                            temps_buf.append(c)
                    except Exception:
                        pass
                if temps_buf:
                    temperature_c = float(sum(temps_buf) / len(temps_buf))
                    temperature_source = 'acpi'
            if temperature_c is None:
                wmic = subprocess.run(
                    'wmic /namespace:\\\\root\\wmi PATH MSAcpi_ThermalZoneTemperature get CurrentTemperature',
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                if wmic.returncode == 0:
                    vals = [v for v in wmic.stdout.splitlines() if v.strip().isdigit()]
                    temps_buf = []
                    for v in vals:
                        try:
                            k10 = float(v.strip())
                            c = (k10 / 10.0) - 273.15
                            if -50.0 < c < 150.0:
                                temps_buf.append(c)
                        except Exception:
                            pass
                    if temps_buf:
                        temperature_c = float(sum(temps_buf) / len(temps_buf))
                        temperature_source = 'wmic'
    except Exception:
        pass
    try:
        if temperature_c is None:
            nsmi = subprocess.run(
                ['nvidia-smi', '--query-gpu=temperature.gpu', '--format=csv,noheader,nounits'],
                capture_output=True,
                text=True,
                timeout=2
            )
            if nsmi.returncode == 0:
                lines = [l.strip() for l in nsmi.stdout.splitlines() if l.strip()]
                for l in lines:
                    try:
                        t = float(l)
                        if -50.0 < t < 150.0:
                            temperature_c = t
                            temperature_source = 'nvidia'
                            break
                    except Exception:
                        pass
    except Exception:
        pass
    try:
        if temperature_c is None and platform.system().lower() == 'windows':
            ps2 = subprocess.run(
                'powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-WmiObject -Namespace root/OpenHardwareMonitor -Class Sensor | Where-Object {$_.SensorType -eq \'Temperature\' -and $_.Name -match \'CPU|Package\'} | Select-Object -ExpandProperty Value"',
                shell=True,
                capture_output=True,
                text=True,
                timeout=2
            )
            if ps2.returncode == 0:
                vals = [v for v in ps2.stdout.splitlines() if v.strip()]
                temps_buf = []
                for v in vals:
                    try:
                        c = float(v.strip())
                        if -50.0 < c < 150.0:
                            temps_buf.append(c)
                    except Exception:
                        pass
                if temps_buf:
                    temperature_c = float(sum(temps_buf) / len(temps_buf))
                    temperature_source = 'openhardwaremonitor'
    except Exception:
        pass

    # Battery percent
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
        'cpu_freq_current_mhz': cpu_freq_current,
        'cpu_freq_max_mhz': cpu_freq_max,
        'net_up_bps': net_up_bps,
        'net_down_bps': net_down_bps,
        'temperature_c': temperature_c,
        'temperature_source': temperature_source,
        'gpu_util_percent': gpu_util,
        'gpu_clock_mhz': gpu_clock_mhz,
        'vram_used_mb': vram_used_mb,
        'vram_total_mb': vram_total_mb,
        'disk_total_gb': disk_total_gb,
        'disk_used_gb': disk_used_gb,
        'disk_model': disk_model,
        'battery_percent': battery_percent,
    }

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
    
    # Minimal plugin system placeholders for web fallback mode
    # In this web interface, advanced AI plugins are not initialized.
    # We expose plugin endpoints returning valid JSON so the frontend works.
    plugin_loading_status = "fallback"
    active_plugin_name = None
    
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
    
    # Feature flags
    def _env_bool(name: str, default: bool=False) -> bool:
        v = os.environ.get(name)
        if v is None:
            return default
        return str(v).strip().lower() in ("1","true","yes","on")
    ENABLE_REASONING = _env_bool('ENABLE_REASONING', False)
    ENABLE_PLAN_REWRITER = _env_bool('ENABLE_PLAN_REWRITER', False)
    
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
                    'command': engine.current_solution.get('command', ''),
                    'description': engine.current_solution.get('description', ''),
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

    @app.route('/execute-all', methods=['POST'])
    def execute_all_commands():
        """Execute all steps/fixes for the currently matched issue."""
        try:
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token') or request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in execute-all request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403

            if not engine.current_issue or not engine.current_issue.get('solutions'):
                task_logger.log("No analyzed issue to execute-all", level="WARNING", category="WEB")
                return jsonify({'error': 'No analyzed issue with steps. Analyze an issue first.'}), 400

            task_logger.log("Web execute-all request", category="WEB")
            result = engine.execute_all_solutions()
            return jsonify(result)

        except Exception as e:
            error_msg = f'Execute-all failed: {str(e)}'
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500

    @app.route('/auto-heal', methods=['POST'])
    def auto_heal():
        """Run a safe, best-effort auto-heal routine.
        Executes a curated set of Windows repair commands and returns aggregated results.
        Requires CSRF token.
        """
        try:
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token') or request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in auto-heal request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403

            import subprocess
            import platform

            is_windows = platform.system().lower() == 'windows'
            if not is_windows:
                task_logger.log("Auto-heal requested on non-Windows platform", level="WARNING", category="WEB")
                return jsonify({'error': 'Auto-heal is only implemented for Windows in this interface.'}), 400

            task_logger.log("Auto-heal routine started", category="WEB")

            # Curated heal steps (ordered): restart explorer, clear temp files, flush DNS, reset network stack
            heal_steps = [
                {
                    'command': 'taskkill /F /IM explorer.exe && start explorer.exe',
                    'description': 'Restart Windows Explorer to fix UI glitches and flickering.'
                },
                {
                    'command': 'del /q /s "%temp%\\*" 2>nul',
                    'description': 'Clear temporary files from system temp folder.'
                },
                {
                    'command': 'ipconfig /flushdns',
                    'description': 'Flush DNS cache to resolve name resolution issues.'
                },
                {
                    'command': 'netsh winsock reset',
                    'description': 'Reset Winsock to repair network stack problems.'
                }
            ]

            results = []
            successful = 0

            for step in heal_steps:
                try:
                    result = subprocess.run(
                        step['command'],
                        shell=True,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    step_result = {
                        'success': result.returncode == 0,
                        'output': result.stdout,
                        'error': result.stderr,
                        'return_code': result.returncode,
                        'command': step['command'],
                        'description': step['description'],
                        'simulation_mode': False
                    }
                    results.append(step_result)
                    if step_result['success']:
                        successful += 1
                        task_logger.log(f"Auto-heal step succeeded: {step['description']}", category="WEB")
                    else:
                        task_logger.log(f"Auto-heal step failed (code {result.returncode}): {step['description']}", level="WARNING", category="WEB")
                except Exception as e:
                    results.append({
                        'success': False,
                        'output': '',
                        'error': str(e),
                        'return_code': -1,
                        'command': step['command'],
                        'description': step['description'],
                        'simulation_mode': False
                    })
                    task_logger.log(f"Auto-heal step exception: {e}", level="ERROR", category="WEB")

            overall_success = successful > 0
            summary = {
                'success': overall_success,
                'results': results,
                'successful_steps': successful,
                'total_steps': len(heal_steps)
            }
            task_logger.log(f"Auto-heal completed: {successful}/{len(heal_steps)} successful", category="WEB")
            return jsonify(summary)

        except Exception as e:
            error_msg = f'Auto-heal failed: {str(e)}'
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500

    @app.route('/autopilot', methods=['POST'])
    def autopilot():
        """Analyze and automatically apply fixes. Accepts JSON: { error?: str, run_all?: bool }"""
        try:
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token') or request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in autopilot request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403

            user_error = (data.get('error') or '').strip()
            run_all = bool(data.get('run_all', True))

            task_logger.log(f"Autopilot start (run_all={run_all})", category="WEB")
            result = engine.autopilot_fix(user_error if user_error else None, run_all=run_all)
            return jsonify(result)

        except Exception as e:
            error_msg = f'Autopilot failed: {str(e)}'
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500

    @app.route('/assistant/plan', methods=['POST'])
    def assistant_plan():
        """
        Returns a plan (list of tool calls) for the given query/signals.
        Request body:
        {
          "query": "wifi not working",
          "autopilot": true,
          "signals": {
            "high_cpu": false,
            "high_ram": false,
            "network_latency_ms": 250
          }
        }
        """
        try:
            data = request.get_json() or {}
            user_text = data.get('query', '') or ''
            autopilot = bool(data.get('autopilot', True))
            signals = data.get('signals')  # can be None or dict

            steps = handle_request(
                user_text=user_text,
                autopilot=autopilot,
                signals=signals,
            )

            task_logger.log(f"Assistant plan generated for query='{user_text[:50]}'", category="WEB")
            return jsonify({
                'query': user_text,
                'autopilot': autopilot,
                'signals': signals,
                'steps': steps,
            }), 200

        except Exception as e:
            error_msg = f"Assistant plan failed: {e}"
            task_logger.log(error_msg, level="ERROR", category="WEB")
            return jsonify({'error': error_msg}), 500

    @app.route('/assistant/run', methods=['POST'])
    def assistant_run():
        """
        Plan and execute steps. Requires CSRF token.
        Body: same as /assistant/plan plus { csrf_token?: str }
        """
        try:
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token') or request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in assistant-run request", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403

            user_text = data.get('query', '') or ''
            autopilot = bool(data.get('autopilot', True))
            signals = data.get('signals')

            steps = handle_request(
                user_text=user_text,
                autopilot=autopilot,
                signals=signals,
            )

            results = []
            successes = 0
            for step in steps:
                ok = execute_step(step)
                results.append({
                    'tool': step.get('tool'),
                    'reason': step.get('reason'),
                    'args': step.get('args') or {},
                    'success': bool(ok),
                })
                if ok:
                    successes += 1

            task_logger.log(f"Assistant run completed: {successes}/{len(steps)} successful", category="WEB")
            return jsonify({
                'query': user_text,
                'autopilot': autopilot,
                'signals': signals,
                'steps': steps,
                'results': results,
                'successful_steps': successes,
                'total_steps': len(steps),
                'success': successes == len(steps) and len(steps) > 0,
            }), 200

        except Exception as e:
            error_msg = f"Assistant run failed: {e}"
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

    @app.route('/admin/status')
    def admin_status():
        """Return whether the server is running with Administrator rights."""
        try:
            is_win = platform.system().lower() == 'windows'
            admin = bool(ctypes.windll.shell32.IsUserAnAdmin()) if is_win else False
            return jsonify({'success': True, 'admin': admin, 'platform': platform.system()})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/admin/elevate', methods=['POST'])
    def admin_elevate():
        """Attempt to relaunch the web interface as Administrator (Windows only)."""
        try:
            data = request.get_json() or {}
            csrf_token = data.get('csrf_token') or request.headers.get('X-CSRFToken')
            if not validate_csrf_token(csrf_token):
                task_logger.log("Invalid CSRF token in admin elevation", level="WARNING", category="SECURITY")
                return jsonify({'error': 'Invalid security token. Please refresh the page.'}), 403

            is_win = platform.system().lower() == 'windows'
            if not is_win:
                return jsonify({'success': False, 'error': 'Elevation supported on Windows only.'}), 400

            try:
                already_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
            except Exception:
                already_admin = False

            if already_admin:
                return jsonify({'success': True, 'message': 'Already running with Administrator rights.'})

            root_dir = Path(__file__).parent.resolve()
            script_path = str((root_dir / "main.py").resolve())
            params = f'"{script_path}" --web'
            try:
                ret = ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", sys.executable, params, str(root_dir), 1
                )
            except Exception as e:
                task_logger.log(f"Elevation request failed: {e}", level="ERROR", category="WEB")
                ret = 0

            shutdown_func = request.environ.get('werkzeug.server.shutdown')
            def _shutdown_later():
                time.sleep(0.75)
                try:
                    if shutdown_func:
                        shutdown_func()
                    else:
                        os._exit(0)
                except Exception:
                    os._exit(0)

            if ret and ret > 32:
                threading.Thread(target=_shutdown_later, daemon=True).start()
                task_logger.log("Elevated instance launching; shutting down current server", category="WEB")
                return jsonify({'success': True, 'message': 'Launching elevated instance. Server will restart as admin.'})
            else:
                try:
                    ps_cmd = f'Start-Process -FilePath \"{sys.executable}\" -ArgumentList \"\\\"{script_path}\\\" --web\" -Verb RunAs -WorkingDirectory \"{str(root_dir)}\"'
                    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True, timeout=5)
                    if p.returncode == 0:
                        threading.Thread(target=_shutdown_later, daemon=True).start()
                        task_logger.log("Elevated instance launching via PowerShell; shutting down current server", category="WEB")
                        return jsonify({'success': True, 'message': 'Launching elevated instance (PowerShell).'})
                except Exception as ex:
                    task_logger.log(f"Elevation PowerShell fallback failed: {ex}", level="ERROR", category="WEB")
                return jsonify({'success': False, 'error': 'Elevation declined or failed.'}), 400

        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    # ---------------------------
    # Comet: live autonomous run
    # ---------------------------
    COMET_RUNS: dict[str, dict] = {}

    def _is_admin() -> bool:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin()) if platform.system().lower() == 'windows' else False
        except Exception:
            return False

    def _comet_worker(run_id: str, issue: str, allow_execute: bool):
        """Background worker: plan steps, execute, and optionally run Core Engine fixes.

        - Uses FixMate Assistant planner (handle_request) and executor.execute_step
        - Optionally runs FixMateEngine step-by-step to apply command fixes that may require UAC
        - Updates COMET_RUNS[run_id]['timeline'] entries with status and logs
        """
        run = COMET_RUNS.get(run_id)
        if not run:
            return

        try:
            # 1) Plan steps via assistant
            steps = handle_request(user_text=issue, autopilot=True, signals=None) or []
            run['timeline'] = []
            for idx, step in enumerate(steps):
                run['timeline'].append({
                    'index': idx + 1,
                    'title': step.get('reason') or step.get('tool') or f"Step {idx+1}",
                    'tool': step.get('tool'),
                    'args': step.get('args') or {},
                    'status': 'pending',
                    'logs': [],
                    'started_at': None,
                    'ended_at': None,
                })

            # 2) Execute assistant steps
            for i, entry in enumerate(run['timeline']):
                entry['status'] = 'running'
                entry['started_at'] = time.time()
                entry['logs'].append(f"Executing: {entry['title']}")

                # Minimal admin-needed detection for UI notice (tools vary by OS/version)
                admin_hint_tools = { 'restart_network_adapter', 'scan_for_malware' }
                if platform.system().lower() == 'windows' and not _is_admin() and (entry['tool'] in admin_hint_tools):
                    entry['status'] = 'waiting_for_admin'
                    entry['logs'].append('Waiting for admin approval (UAC prompt).')
                    # Continue best-effort execution; some tools may still run without full admin

                ok = False
                try:
                    # Execute using the tool registry
                    ok = execute_step({ 'tool': entry['tool'], 'args': entry['args'], 'reason': entry['title'] })
                except Exception as ex:
                    entry['logs'].append(f"Error: {ex}")
                    ok = False

                entry['ended_at'] = time.time()
                if ok:
                    entry['status'] = 'success' if entry['status'] != 'waiting_for_admin' else 'success'
                    entry['logs'].append('Step completed.')
                else:
                    entry['status'] = 'failed'
                    entry['logs'].append('Step failed.')

            # 3) Optional: Run Core Engine fixes for the same issue to apply command-level repairs
            if allow_execute:
                try:
                    analysis = engine.analyze_issue(issue)
                    if analysis.get('success') and engine.current_issue:
                        sol_list = engine.current_issue.get('solutions', [])
                        for s_idx, sol in enumerate(sol_list, start=len(run['timeline']) + 1):
                            title = sol.get('description', f"Command fix #{s_idx}")
                            cmd = sol.get('command', '')
                            entry = {
                                'index': s_idx,
                                'title': title,
                                'tool': 'command',
                                'args': { 'command': cmd },
                                'status': 'pending',
                                'logs': [],
                                'started_at': None,
                                'ended_at': None,
                            }
                            run['timeline'].append(entry)

                            entry['status'] = 'running'
                            entry['started_at'] = time.time()
                            entry['logs'].append(f"Running command: {cmd}")

                            # Detect admin requirement like Core Engine does
                            admin_required_tokens = {"sfc", "dism", "netsh", "chkdsk", "sc ", "reg "}
                            requires_admin = any(tok in cmd.lower() for tok in admin_required_tokens)
                            if platform.system().lower() == 'windows' and requires_admin and not _is_admin():
                                entry['status'] = 'waiting_for_admin'
                                entry['logs'].append('Requesting elevated permission (UAC).')

                            # Execute via core engine step-by-step to update timeline live
                            engine.current_solution = {
                                'command': cmd,
                                'description': title,
                                'problem': engine.current_issue.get('problem', '')
                            }
                            result = engine.execute_solution()
                            entry['ended_at'] = time.time()
                            # Log result output succinctly
                            out = (result.get('output') or '')
                            err = (result.get('error') or '')
                            if out:
                                entry['logs'].append(out[:300])
                            if err:
                                entry['logs'].append(f"Error: {err}")
                            entry['status'] = 'success' if result.get('success') else 'failed'
                    else:
                        # No analysis match; log and finish
                        run.setdefault('meta_logs', []).append('No matching Core Engine fixes for this issue.')
                except Exception as ex:
                    run.setdefault('meta_logs', []).append(f"Core Engine phase error: {ex}")

        finally:
            run['finished'] = True
            run['ended_at'] = time.time()

    @app.route('/comet/run', methods=['POST'])
    def comet_run():
        """Start a Comet-like autonomous troubleshooting run.

        Body: { "issue": str, "allow_execute": bool }
        Returns: { run_id }
        """
        try:
            data = request.get_json() or {}
            issue = (data.get('issue') or '').strip()
            allow_execute = bool(data.get('allow_execute', True))
            if not issue:
                return jsonify({'error': 'Issue text is required'}), 400

            run_id = secrets.token_hex(8)
            COMET_RUNS[run_id] = {
                'run_id': run_id,
                'issue': issue,
                'allow_execute': allow_execute,
                'created_at': time.time(),
                'ended_at': None,
                'finished': False,
                'timeline': [],
                'meta_logs': [],
            }

            # Launch background worker
            t = threading.Thread(target=_comet_worker, args=(run_id, issue, allow_execute), daemon=True)
            t.start()

            task_logger.log(f"Comet run started: {run_id} | issue='{issue[:50]}'", category="WEB")
            return jsonify({ 'run_id': run_id })
        except Exception as e:
            task_logger.log(f"Comet start failed: {e}", level="ERROR", category="WEB")
            return jsonify({'error': f'Failed to start run: {e}'}), 500

    @app.route('/comet/run/<run_id>/status')
    def comet_status(run_id: str):
        """Return live status for a Comet run."""
        run = COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        return jsonify({
            'run_id': run_id,
            'issue': run['issue'],
            'allow_execute': run['allow_execute'],
            'created_at': run['created_at'],
            'ended_at': run['ended_at'],
            'finished': run['finished'],
            'timeline': run['timeline'],
            'meta_logs': run.get('meta_logs', []),
        })
    
    # ------------------------------
    # OS Autopilot (Comet-style, OS-only)
    # ------------------------------
    
    @dataclass
    class ActionStep:
        id: str
        label: str
        kind: str           # "shell" | "python_tool" | "service"
        payload: dict
        needs_admin: bool = False
        # category: diagnostic steps are always safe to run; remediation may be gated
        category: str = "remediation"  # "diagnostic" | "remediation"
        # execution tracking (for UI/status persistence)
        status: str = "pending"  # pending/running/success/failed/waiting_for_admin/planned
        logs: list[str] = field(default_factory=list)
        user_title: str = ""
        user_explanation: str = ""
        pre_check: dict | None = None
        post_check: dict | None = None
        risk_level: str = "LOW"

    @dataclass
    class Plan:
        issue: str
        steps: list[ActionStep]

    OS_COMET_RUNS: dict[str, dict] = {}
    OS_AUTONOMY_CONSENT = False
    AI_ANNOTATION_CONSENT = True
    def _load_os_actions_allowlist() -> set[str]:
        try:
            cfg_path = Path('config') / 'os_actions.json'
            if cfg_path.exists():
                with open(cfg_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                items = data.get('allow', [])
                return set(str(x).strip().lower() for x in items if x)
        except Exception:
            pass
        return set([
            'task_manager','network_settings','wifi_settings','proxy_settings',
            'network_troubleshooter','services_manager','restart_adapter',
            'disk_cleanup','power_options','device_manager','windows_update',
            'update_history','sound_settings','bluetooth_settings','search_settings'
        ])
    OS_OPEN_ALLOWLIST = _load_os_actions_allowlist()
    def classify_issue(text: str) -> str:
        t = (text or '').lower()
        if any(k in t for k in ['wifi','internet','disconnect','flapping']): return 'wifi_flapping'
        if any(k in t for k in ['cpu 100','high cpu','pc slow','slow','lag']): return 'high_cpu'
        if any(k in t for k in ['disk 100','disk usage','disk full']): return 'disk_100'
        if any(k in t for k in ['windows update','update stuck','0x8','0x80']): return 'windows_update_stuck'
        return 'general_diagnostics'
    def evaluate_pre_check(check: dict) -> bool:
        try:
            typ = (check or {}).get('type')
            if typ == 'windows_update_has_errors':
                snap = _collect_os_snapshot()
                return bool(snap.get('windows_update_errors', True))
            return True
        except Exception:
            return True
    def evaluate_post_check(check: dict) -> bool:
        try:
            typ = (check or {}).get('type')
            if typ == 'windows_update_no_errors':
                snap = _collect_os_snapshot()
                return not bool(snap.get('windows_update_errors', False))
            return True
        except Exception:
            return True

    def _broadcast_ui_action(run_id: str, step: ActionStep, phase: str, index: int, total_steps: int):
        """Record a UI action event for overlay updates.

        Since the web UI polls status (no WebSocket here), we append events
        into `OS_COMET_RUNS[run_id]['ui_events']` for the frontend to consume.
        """
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return
        try:
            title = getattr(step, 'user_title', None) or step.label
            desc = getattr(step, 'user_explanation', None) or "FixMate is performing this step to improve your system."
            msg = {
                'type': 'ui.action',
                'run_id': run_id,
                'step_id': step.id,
                'phase': phase,
                'title': title,
                'description': desc,
                'index': int(index),
                'total_steps': int(total_steps),
            }
            events = run.setdefault('ui_events', [])
            events.append(msg)
            # Keep recent events bounded
            if len(events) > 100:
                run['ui_events'] = events[-100:]
        except Exception:
            # Non-fatal; overlay is best-effort
            pass
    
    @app.route('/sse/run/<run_id>')
    def sse_run(run_id: str):
        def gen():
            last = 0
            while True:
                run = OS_COMET_RUNS.get(run_id)
                if not run:
                    yield f"event: error\ndata: {json.dumps({'error':'Run not found'})}\n\n"
                    break
                evs = run.get('ui_events', [])
                if len(evs) > last:
                    for ev in evs[last:]:
                        # Optionally gate by AI annotation consent
                        if not AI_ANNOTATION_CONSENT:
                            continue
                        yield f"data: {json.dumps(ev)}\n\n"
                    last = len(evs)
                time.sleep(0.5)
        return Response(stream_with_context(gen()), mimetype='text/event-stream')

    def _broadcast_run_control(run_id: str, phase: str):
        """Broadcast a control phase to the UI overlay (paused/resumed/stopped).

        Emits a lightweight ui.action without a specific step to inform the
        overlay about global state changes like pause/resume/stop.
        """
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return
        try:
            timeline = run.get('timeline') or []
            total = len(timeline)
            current = None
            for s in timeline:
                if (s.get('status') or '') == 'running':
                    current = s
                    break
            idx = int(current.get('index')) if current else 0
            title = 'Execution paused' if phase == 'paused' else ('Execution resumed' if phase == 'running' else 'Run stopped')
            desc = 'Use control buttons to resume or stop.' if phase == 'paused' else ('Agent resumed and is continuing work.' if phase == 'running' else 'Agent stopped by user request.')
            msg = {
                'type': 'ui.action',
                'run_id': run_id,
                'step_id': current.get('id') if current else None,
                'phase': phase,  # paused | running | stopped
                'title': title,
                'description': desc,
                'index': idx,
                'total_steps': total,
            }
            events = run.setdefault('ui_events', [])
            events.append(msg)
            if len(events) > 100:
                run['ui_events'] = events[-100:]
        except Exception:
            pass
    def _broadcast_run_finished(run_id: str):
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return
        try:
            msg = { 'type': 'run.finished', 'run_id': run_id, 'finished': True }
            events = run.setdefault('ui_events', [])
            events.append(msg)
            if len(events) > 100:
                run['ui_events'] = events[-100:]
        except Exception:
            pass

    def run_diagnostics(issue_text: str, snapshot: dict) -> dict:
        """Quick diagnostic reasoning before/after fixes.

        Returns a dict like:
        { "issue_class": str, "confirmed": bool, "resolved": bool, "checks": [...], "notes": str }
        """
        checks = []
        notes = []
        signals = {}
        try:
            cpu = snapshot.get('cpu_percent')
            if isinstance(cpu, (int, float)):
                signals['high_cpu'] = cpu >= 80
                checks.append({'name': 'cpu_percent', 'value': cpu, 'high': signals['high_cpu']})
            rt = snapshot.get('ram_total'); ra = snapshot.get('ram_available')
            if isinstance(rt, (int, float)) and isinstance(ra, (int, float)) and rt:
                avail_ratio = float(ra)/float(rt)
                signals['low_ram'] = avail_ratio < 0.15
                checks.append({'name': 'ram_available_ratio', 'value': round(avail_ratio, 3), 'low': signals['low_ram']})
            ping_ok = bool(snapshot.get('network_ping_ok'))
            signals['network_ok'] = ping_ok
            checks.append({'name': 'network_ping_ok', 'value': ping_ok})
        except Exception as e:
            notes.append(f'diagnostics signal error: {e}')
        classification = {}
        try:
            classification = classify_intent(issue_text, {
                'high_cpu': signals.get('high_cpu', False),
                'high_ram': signals.get('low_ram', False),
                'network_latency_ms': 50 if signals.get('network_ok', False) else 500,
            }) or {}
        except Exception:
            classification = {'intent': 'general'}
        issue_class = (classification.get('intent') or 'general').lower()
        # confirmed/resolved heuristics
        confirmed = True
        resolved = False
        try:
            if issue_class in ('network', 'wifi'):
                confirmed = not signals.get('network_ok', True)  # if ping fails, confirmed
                resolved = signals.get('network_ok', False)
            elif issue_class in ('performance', 'slow'):
                confirmed = signals.get('high_cpu', False) or signals.get('low_ram', False)
                resolved = not (signals.get('high_cpu', False) or signals.get('low_ram', False))
            elif issue_class in ('disk', 'storage'):
                # No quick check; assume confirmed
                confirmed = True
                resolved = False
            else:
                confirmed = True
                resolved = False
        except Exception:
            confirmed = True
            resolved = False
        return {
            'issue_class': issue_class,
            'confirmed': bool(confirmed),
            'resolved': bool(resolved),
            'checks': checks,
            'notes': '\n'.join(notes) if notes else ''
        }

    def _build_final_result(run: dict) -> dict:
        """Summarize outcome for report and UI with detailed context.

        Includes:
        - resolution flag and brief summary
        - actions attempted (index, title, status)
        - observations (diagnostics before/after)
        - next steps suggestions if unresolved or gated
        """
        timeline = run.get('timeline') or []
        total = len(timeline)
        successes = sum(1 for s in timeline if (s.get('status') or '') == 'success')
        failures = sum(1 for s in timeline if (s.get('status') or '') == 'failed')
        waiting = sum(1 for s in timeline if (s.get('status') or '') == 'waiting_for_admin')
        planned = sum(1 for s in timeline if (s.get('status') or '') == 'planned')
        resolved = bool((run.get('diagnostics_after') or {}).get('resolved', False))
        intent = (run.get('meta', {}).get('intent') or '')

        # Actions attempted
        actions_attempted = []
        for s in timeline:
            actions_attempted.append({
                'index': s.get('index'),
                'title': s.get('title'),
                'status': s.get('status'),
            })

        # Observations
        diag_before = run.get('diagnostics_before') or {}
        diag_after = run.get('diagnostics_after') or {}
        observations = {
            'before': {
                'issue_class': diag_before.get('issue_class'),
                'confirmed': bool(diag_before.get('confirmed')),
                'notes': diag_before.get('notes') or '',
                'checks': diag_before.get('checks') or []
            },
            'after': {
                'issue_class': diag_after.get('issue_class'),
                'resolved': bool(diag_after.get('resolved')),
                'notes': diag_after.get('notes') or '',
                'checks': diag_after.get('checks') or []
            }
        }

        # Next steps
        next_steps = []
        try:
            # Suggest admin approval if gated
            if waiting > 0:
                next_steps.append('Approve admin-required steps and re-run those steps.')
            # Suggest enabling execution if everything remained planned (dry-run / gating)
            active_count = sum(1 for s in timeline if (s.get('status') or '') in ('running', 'success', 'failed', 'waiting_for_admin'))
            if planned > 0 and active_count == 0:
                next_steps.append('Enable execution or lower Min Confidence, then re-run.')
            # Intent-based suggestions only if unresolved
            if not resolved:
                it = (intent or '').lower()
                if it in ('network', 'wifi'):
                    next_steps.extend([
                        'Power-cycle router/modem; verify ISP status.',
                        'Run network adapter troubleshooter and update driver.',
                        'Check DNS settings; try switching to public DNS (e.g., 1.1.1.1).'
                    ])
                elif it in ('performance', 'slow'):
                    next_steps.extend([
                        'Disable startup apps and check Task Manager for heavy processes.',
                        'Run disk cleanup and check for disk errors.',
                        'Consider SFC/DISM repairs and recent driver changes.'
                    ])
                elif it in ('windows_update', 'update'):
                    next_steps.extend([
                        'Run Windows Update troubleshooter.',
                        'Clear SoftwareDistribution cache and retry updates.',
                        'Check Windows Update logs for specific error codes.'
                    ])
                else:
                    next_steps.extend([
                        'Review recent system changes or installed software.',
                        'Check Event Viewer for errors and warnings.',
                        'Consider deeper diagnostics or contacting support with logs.'
                    ])
        except Exception:
            pass

        # Resolution summary
        resolution_summary = 'Issue appears resolved based on post-run diagnostics.' if resolved else 'Issue not fully resolved; see suggested next steps.'

        return {
            'total_steps': total,
            'successes': successes,
            'failures': failures,
            'waiting_for_admin': waiting,
            'planned': planned,
            'resolved': resolved,
            'intent': intent,
            'resolution_summary': resolution_summary,
            'actions_attempted': actions_attempted,
            'observations': observations,
            'next_steps': next_steps,
        }

    def _generate_alternative_plan(issue_text: str, run: dict) -> list[ActionStep]:
        """Provide alternative remediation steps on a second attempt.

        Focus on safe, common repairs based on intent.
        """
        intent = (run.get('meta', {}).get('intent') or 'general').lower()
        steps: list[ActionStep] = []
        if intent in ('network', 'wifi'):
            curated_cmds = [
                ('Reset Winsock catalog', 'netsh winsock reset'),
                ('Reset IP stack', 'netsh int ip reset'),
            ]
            for i, (desc, cmd) in enumerate(curated_cmds):
                steps.append(ActionStep(id=f'alt_net_{i+1}', label=desc, kind='shell', payload={'command': cmd}, needs_admin=True, category='remediation'))
        elif intent in ('performance', 'slow'):
            steps.append(ActionStep(id='alt_perf_1', label='Repair system files (sfc)', kind='shell', payload={'command': 'sfc /scannow'}, needs_admin=True, category='remediation'))
        elif intent in ('windows_update', 'update', 'windows update issues'):
            # Alternative: use Troubleshooter if not already tried, or forced cache clear
            steps.append(ActionStep(id='alt_wu_1', label='Run Windows Update Troubleshooter', kind='python_tool', payload={'tool_name': 'run_windows_update_troubleshooter', 'params': {}}, needs_admin=False, category='remediation'))
        elif intent in ('malware', 'virus', 'trojan'):
            # Alternative: offline scan or full scan
            steps.append(ActionStep(id='alt_sec_1', label='Run Full Security Scan', kind='shell', payload={'command': 'powershell -NoProfile -Command "Start-MpScan -ScanType FullScan"'}, needs_admin=True, category='remediation'))
        else:
            # Fallback: Safe diagnostics instead of DISM
            steps.append(ActionStep(
                id='alt_gen_1',
                label='Open Reliability Monitor',
                kind='python_tool',
                payload={'tool_name': 'open_advanced_settings', 'params': {'section': 'Reliability Monitor'}},
                needs_admin=False,
                category='diagnostic'
            ))
        return steps

    def _capture_os_snapshot() -> dict:
        """Capture a lightweight OS snapshot used for planning."""
        try:
            cpu_percent = psutil.cpu_percent(interval=0.5)
            vm = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            processes = []
            for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info']):
                try:
                    info = p.info
                    processes.append({
                        'pid': info.get('pid'),
                        'name': info.get('name'),
                        'cpu': info.get('cpu_percent'),
                        'rss': getattr(info.get('memory_info'), 'rss', None)
                    })
                except Exception:
                    continue
            processes = sorted(processes, key=lambda x: (x['cpu'] or 0), reverse=True)[:8]

            ping_ok = False
            try:
                rc = subprocess.run(['ping', '8.8.8.8', '-n', '1'], capture_output=True, text=True, timeout=5)
                ping_ok = rc.returncode == 0
            except Exception:
                ping_ok = False

            return {
                'cpu_percent': cpu_percent,
                'ram_total': vm.total,
                'ram_available': vm.available,
                'disk_total': disk.total,
                'disk_free': disk.free,
                'top_processes': processes,
                'network_ping_ok': ping_ok,
            }
        except Exception as e:
            task_logger.log(f"OS snapshot failed: {e}", level='ERROR', category='WEB')
            return {'error': str(e)}

    def _build_os_plan(issue_text: str, snapshot: dict) -> list[ActionStep]:
        """Build OS Autopilot plan using assistant steps plus engine-matched fixes.

        - Derives signals from snapshot to improve intent classification.
        - Uses FixMate Assistant plan (python tools).
        - Augments with shell steps from core engine `analyze_issue` solutions when confident.
        """
        try:
            # Derive simple signals from snapshot
            signals = {}
            try:
                cpu = snapshot.get('cpu_percent')
                if isinstance(cpu, (int, float)):
                    signals['high_cpu'] = cpu >= 80
                ram_total = snapshot.get('ram_total')
                ram_available = snapshot.get('ram_available')
                if isinstance(ram_total, (int, float)) and isinstance(ram_available, (int, float)) and ram_total > 0:
                    avail_ratio = float(ram_available) / float(ram_total)
                    signals['high_ram'] = avail_ratio < 0.15
                # Ping heuristic: if bad, set high latency
                ping_ok = bool(snapshot.get('network_ping_ok'))
                signals['network_latency_ms'] = 50 if ping_ok else 500
            except Exception:
                pass

            # Classify intent to decide diagnostics order
            intent = "general"
            solution_id = ""
            try:
                classification = classify_intent(issue_text, signals)
                intent = (classification.get('intent') or intent).lower()
                solution_id = classification.get('solution_id') or ""
            except Exception:
                pass
            try:
                if intent == 'unknown':
                    snap = _collect_os_snapshot()
                    if isinstance(snap, dict) and not snap.get('error'):
                        upsert_unknown_issue(issue_text, snap)
                    else:
                        upsert_unknown_issue(issue_text, {})
                else:
                    pass
            except Exception:
                pass

            # Prepend diagnostics based on intent
            diag_steps: list[ActionStep] = []
            # Map intents to lightweight verification tools
            intent_to_diag = {
                'network': 'check_network_status',
                'wifi': 'check_network_status',
                'windows_update': 'check_windows_update_health',
                'update': 'check_windows_update_health',
                'bsod': 'check_bsod_recent',
                'crash': 'check_bsod_recent',
                'disk': 'check_disk_health_quick',
                'storage': 'check_disk_health_quick',
                'performance': 'check_performance_snapshot',
                'slow': 'check_performance_snapshot',
            }
            diag_tool = intent_to_diag.get(intent)
            if diag_tool:
                diag_steps.append(ActionStep(
                    id='d1',
                    label='Verify issue (quick diagnostics)',
                    kind='python_tool',
                    payload={'tool_name': diag_tool, 'params': {}},
                    needs_admin=False,
                    category='diagnostic'
                ))

            # Build assistant-driven plan first
            raw_plan = handle_request(user_text=issue_text, autopilot=True, signals=signals) or []
            steps: list[ActionStep] = []
            for idx, step in enumerate(raw_plan):
                label = step.get('reason') or step.get('tool') or f'Step {idx+1}'
                tool_name = step.get('tool')
                needs_admin = bool(step.get('needs_admin'))
                steps.append(ActionStep(
                    id=f's{idx+1}',
                    label=label,
                    kind='python_tool',
                    payload={'tool_name': tool_name, 'params': step.get('args') or {}},
                    needs_admin=needs_admin,
                    category='remediation'
                ))

            # Curated intent-specific remediation steps (safe defaults)
            try:
                if intent in ('network', 'wifi'):
                    # Helpful UI actions
                    steps.append(ActionStep(
                        id='nw_ui1', label='Open Wi‑Fi settings', kind='os_open',
                        payload={'target': 'wifi_settings'},
                        needs_admin=False, category='remediation',
                        user_title='Open Wi‑Fi settings',
                        user_explanation='Review Wi‑Fi status and network selection to stabilize connectivity.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='nw_ui2', label='Open Proxy settings', kind='os_open',
                        payload={'target': 'proxy_settings'},
                        needs_admin=False, category='remediation',
                        user_title='Open Proxy settings',
                        user_explanation='Ensure system proxy is correct or disabled if unintended.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='nw_ui3', label='Run Network Adapter Troubleshooter', kind='python_tool',
                        payload={'tool_name': 'run_network_troubleshooter', 'params': {}},
                        needs_admin=False, category='remediation'
                    ))
                    # Common net stack fixes (admin-gated)
                    curated_cmds = [
                        ('Flush DNS cache', 'ipconfig /flushdns'),
                        ('Reset Winsock catalog', 'netsh winsock reset'),
                        ('Reset IP stack', 'netsh int ip reset'),
                        ('Release IP address', 'ipconfig /release'),
                        ('Renew IP address', 'ipconfig /renew'),
                    ]
                    for j, (desc, cmd) in enumerate(curated_cmds, start=1):
                        steps.append(ActionStep(
                            id=f'nw{j}', label=desc, kind='shell',
                            payload={'command': cmd}, needs_admin=True, category='remediation'
                        ))
                elif intent in ('performance', 'slow', 'high_cpu'):
                    # Visibility and quick cleanups
                    steps.append(ActionStep(
                        id='perf1', label='Open Task Manager', kind='os_open',
                        payload={'target': 'task_manager'},
                        needs_admin=False, category='remediation',
                        user_title='Open Task Manager',
                        user_explanation='Inspect processes causing high CPU and memory usage.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='perf2', label='Launch Disk Cleanup', kind='python_tool',
                        payload={'tool_name': 'clear_temp_files', 'params': {}},
                        needs_admin=False, category='remediation'
                    ))
                    steps.append(ActionStep(
                        id='perf3', label='Open Power Options', kind='os_open',
                        payload={'target': 'power_options'},
                        needs_admin=False, category='remediation',
                        user_title='Open Power Options',
                        user_explanation='Switch to a balanced or high performance plan to improve responsiveness.',
                        risk_level='LOW'
                    ))
                elif intent in ('windows_update', 'update', 'windows update issues'):
                    steps.append(ActionStep(
                        id='wud1',
                        label='Read Windows Update history',
                        kind='python_tool',
                        payload={'tool_name': 'check_windows_update_health', 'params': {}},
                        needs_admin=False,
                        category='diagnostic',
                        user_title='Read update history',
                        user_explanation='Reading recent Windows Update failures to understand the issue.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='wuf1',
                        label='Stop update services (wuauserv, bits)',
                        kind='shell',
                        payload={'command': 'powershell -NoProfile -Command "Stop-Service wuauserv -Force; Stop-Service bits -Force"'},
                        needs_admin=True,
                        category='remediation',
                        user_title='Stop Windows Update services',
                        user_explanation='Stopping Windows Update services prepares the cache for a clean reset.',
                        risk_level='MEDIUM'
                    ))
                    steps.append(ActionStep(
                        id='wuf2',
                        label='Clear SoftwareDistribution cache',
                        kind='shell',
                        payload={'command': 'powershell -NoProfile -Command "Remove-Item -Path $env:SystemRoot\\SoftwareDistribution\\* -Recurse -Force -ErrorAction SilentlyContinue"'},
                        needs_admin=True,
                        category='remediation',
                        user_title='Clear update cache',
                        user_explanation='Clearing SoftwareDistribution removes corrupted update files so updates can proceed.',
                        risk_level='MEDIUM'
                    ))
                    steps.append(ActionStep(
                        id='wuf3',
                        label='Start update services',
                        kind='shell',
                        payload={'command': 'powershell -NoProfile -Command "Start-Service wuauserv; Start-Service bits"'},
                        needs_admin=True,
                        category='remediation',
                        user_title='Start Windows Update services',
                        user_explanation='Restarting services completes the cache reset and reenables updating.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='wuf4',
                        label='Open Windows Update and trigger Check for updates',
                        kind='os_open',
                        payload={'target': 'windows_update'},
                        needs_admin=False,
                        category='remediation',
                        user_title='Open Windows Update',
                        user_explanation='Opening Windows Update to review failed patches before repairing them.',
                        risk_level='LOW'
                    ))
                    steps.append(ActionStep(
                        id='wud2',
                        label='Re-check Windows Update failures',
                        kind='python_tool',
                        payload={'tool_name': 'check_windows_update_health', 'params': {}},
                        needs_admin=False,
                        category='diagnostic',
                        user_title='Verify update status',
                        user_explanation='Verifying that update failures have been resolved.',
                        risk_level='LOW',
                        post_check={'type': 'windows_update_no_errors'}
                    ))
                elif intent in ('audio', 'sound'):
                    steps.append(ActionStep(
                        id='aud1', label='Start Windows Audio service', kind='service',
                        payload={'action': 'start', 'name': 'Audiosrv'},
                        needs_admin=True, category='remediation'
                    ))
                    steps.append(ActionStep(
                        id='aud2', label='Open Sound settings', kind='os_open',
                        payload={'target': 'sound_settings'},
                        needs_admin=False, category='remediation',
                        user_title='Open Sound settings',
                        user_explanation='Confirm device selection and troubleshoot audio playback issues.',
                        risk_level='LOW'
                    ))
                elif intent in ('bluetooth',):
                    steps.append(ActionStep(
                        id='bt1', label='Start Bluetooth service', kind='service',
                        payload={'action': 'start', 'name': 'bthserv'},
                        needs_admin=True, category='remediation'
                    ))
                    steps.append(ActionStep(
                        id='bt2', label='Open Bluetooth settings', kind='os_open',
                        payload={'target': 'bluetooth_settings'},
                        needs_admin=False, category='remediation',
                        user_title='Open Bluetooth settings',
                        user_explanation='Pair or reconnect devices and inspect adapter status.',
                        risk_level='LOW'
                    ))
                elif intent in ('search', 'indexing'):
                    steps.append(ActionStep(
                        id='srch1', label='Start Windows Search service', kind='service',
                        payload={'action': 'start', 'name': 'WSearch'},
                        needs_admin=True, category='remediation'
                    ))
                    steps.append(ActionStep(
                        id='srch2', label='Open Search settings', kind='os_open',
                        payload={'target': 'search_settings'},
                        needs_admin=False, category='remediation',
                        user_title='Open Search settings',
                        user_explanation='Adjust indexing and search settings to restore results.',
                        risk_level='LOW'
                    ))
                elif intent in ('printer', 'print'):
                    steps.append(ActionStep(
                        id='prn1', label='Restart Print Spooler service', kind='service',
                        payload={'action': 'restart', 'name': 'Spooler'},
                        needs_admin=True, category='remediation'
                    ))
                    steps.append(ActionStep(
                        id='prn2', label='Open Services manager', kind='os_open',
                        payload={'target': 'services_manager'},
                        needs_admin=False, category='remediation',
                        user_title='Open Services manager',
                        user_explanation='Check Print Spooler and related services for proper operation.',
                        risk_level='LOW'
                    ))
                elif intent in ('time', 'clock', 'sync'):
                    steps.append(ActionStep(
                        id='time1', label='Restart Windows Time service', kind='service',
                        payload={'action': 'restart', 'name': 'w32time'},
                        needs_admin=True, category='remediation'
                    ))
            except Exception as e:
                task_logger.log(f"Curated intent steps build failed: {e}", level='ERROR', category='WEB')

            # Augment with engine-matched shell solutions when confident
            try:
                analysis = engine.analyze_issue(issue_text)
                if analysis and analysis.get('success'):
                    confidence = float(analysis.get('confidence') or 0.0)
                    solutions = analysis.get('solutions') or []
                    # Only append if somewhat confident and commands exist
                    if confidence >= 0.55 and solutions:
                        for i, sol in enumerate(solutions):
                            cmd = (sol.get('command') or '').strip()
                            if not cmd:
                                continue
                            desc = sol.get('description') or 'Run matched fix'
                            cmd_l = cmd.lower()
                            needs_admin = any(tok in cmd_l for tok in ("sfc", "dism", "netsh", "chkdsk", "sc ", "reg "))
                            steps.append(ActionStep(
                                id=f'c{i+1}',
                                label=desc,
                                kind='shell',
                                payload={'command': cmd},
                                needs_admin=needs_admin,
                                category='remediation'
                            ))
            except Exception as e:
                task_logger.log(f"Engine match append failed: {e}", level='ERROR', category='WEB')

            # Return diagnostics first, then remediation plan
            return diag_steps + steps
        except Exception as e:
            task_logger.log(f"OS plan build failed: {e}", level='ERROR', category='WEB')
            return []

    def build_os_plan(issue_text: str, snapshot: dict) -> Plan:
        """Wrap existing planner to return a Plan object."""
        steps = _build_os_plan(issue_text, snapshot)
        return Plan(issue=issue_text, steps=steps)

    def _os_comet_worker(run_id: str, issue: str, allow_execute: bool):
        # Always prefer the run-scoped flag to honor dry-run and UI gating
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return
        # Normalize allow_execute from run dict (fix: honor dry_run and UI toggle)
        try:
            allow_execute = bool(run.get('allow_execute'))
        except Exception:
            allow_execute = bool(allow_execute)
        # Initialize control/state fields
        run['control'] = run.get('control') or 'RUNNING'
        run['status'] = 'DIAGNOSTIC'
        run['attempts'] = 0
        run['max_attempts'] = run.get('max_attempts', 2)
        snapshot = _capture_os_snapshot()
        run['snapshot'] = snapshot
        if ENABLE_REASONING and infer_root_cause:
            try:
                rc = infer_root_cause(issue, snapshot if isinstance(snapshot, dict) else {})
                run['reasoning'] = rc
            except Exception:
                pass
        # Pre-run diagnostics
        try:
            run['diagnostics_before'] = run_diagnostics(issue, snapshot)
        except Exception:
            run['diagnostics_before'] = {'issue_class': 'general', 'confirmed': True, 'resolved': False, 'checks': [], 'notes': ''}
        steps = run.get('steps')
        if not steps:
            plan = build_os_plan(issue, snapshot)
            steps = plan.steps
        run['timeline'] = []
        run['steps'] = steps
        run['attempts'] = 1
        # Confidence meta for gating (preserve any pre-set flags like 'verified')
        try:
            analysis = engine.analyze_issue(issue)
            meta = run.setdefault('meta', {})
            if analysis and analysis.get('success'):
                meta['confidence'] = float(analysis.get('confidence') or 0.0)
                meta['confidence_display'] = analysis.get('confidence_display') or 'N/A'
                meta['problem'] = analysis.get('problem') or ''
                meta['solution_count'] = int(analysis.get('solution_count') or len(analysis.get('solutions') or []))
            else:
                meta.setdefault('confidence', 0.0)
                meta.setdefault('confidence_display', 'Low Confidence')
        except Exception:
            meta = run.setdefault('meta', {})
            meta.setdefault('confidence', 0.0)
            meta.setdefault('confidence_display', 'Low Confidence')
        # Add intent classification to meta
        try:
            signals = {}
            cpu = snapshot.get('cpu_percent')
            if isinstance(cpu, (int, float)):
                signals['high_cpu'] = cpu >= 80
            ram_total = snapshot.get('ram_total')
            ram_available = snapshot.get('ram_available')
            if isinstance(ram_total, (int, float)) and isinstance(ram_available, (int, float)) and ram_total > 0:
                avail_ratio = float(ram_available) / float(ram_total)
                signals['high_ram'] = avail_ratio < 0.15
            ping_ok = bool(snapshot.get('network_ping_ok'))
            signals['network_latency_ms'] = 50 if ping_ok else 500
            cls = classify_intent(issue, signals)
            run.setdefault('meta', {})['intent'] = (cls.get('intent') or '').lower()
            run['meta']['solution_id'] = cls.get('solution_id') or ''
            if ENABLE_REASONING:
                # Simple predicate set + reasoning tree
                predicates = {
                    'intent': run['meta']['intent'],
                    'high_cpu': bool(signals.get('high_cpu', False)),
                    'low_ram_ratio': bool(signals.get('high_ram', False)),
                    'network_ok': bool(ping_ok),
                }
                conf = float(run.get('meta', {}).get('confidence') or 0.0)
                reasoning_tree = [
                    f"classified_intent -> {run['meta']['intent']}",
                    f"confidence -> {conf:.2f}",
                    "gate: diagnostics-first",
                    "then: assistant plan",
                    "then: curated fixes based on intent",
                ]
                run['reasoning'] = {
                    'predicates': predicates,
                    'reasoning_tree': reasoning_tree,
                    'confidence': conf,
                }
        except Exception:
            pass
        for i, step in enumerate(steps):
            run['timeline'].append({
                'index': i+1,
                'id': step.id,
                'title': step.label,
                'status': step.status,
                'logs': list(step.logs),
                'explanation': step.user_explanation or ''
            })
        # Phase 1: always run diagnostics
        run['status'] = 'DIAGNOSTIC'
        for i, step in enumerate(steps):
            if getattr(step, 'category', 'remediation') != 'diagnostic':
                continue
            # pause/stop control handling
            while (run.get('control') == 'PAUSED'):
                _broadcast_run_control(run_id, 'paused')
                time.sleep(0.3)
            if run.get('control') == 'STOPPED':
                run['status'] = 'STOPPED'
                run['finished'] = True
                _broadcast_run_control(run_id, 'stopped')
                _broadcast_run_finished(run_id)
                return
            step.status = 'running'
            step.logs.append(f"Executing {step.kind}: {step.label}")
            run['timeline'][i]['status'] = step.status
            run['timeline'][i]['logs'] = list(step.logs)
            run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
            _broadcast_ui_action(run_id, step, phase='running', index=i+1, total_steps=len(steps))
            try:
                if step.pre_check and not evaluate_pre_check(step.pre_check):
                    step.status = 'skipped'
                    run['timeline'][i]['status'] = step.status
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    continue
                if step.kind == 'python_tool':
                    res = execute_step({'tool': step.payload.get('tool_name'), 'args': step.payload.get('params') or {}, 'reason': step.label})
                    ok = bool(res)
                    step.logs.append(str(res))
                    if ok and step.post_check:
                        ok = evaluate_post_check(step.post_check)
                    step.status = 'success' if ok else 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase=('success' if ok else 'failed'), index=i+1, total_steps=len(steps))
                else:
                    step.logs.append('Unsupported diagnostic step kind')
                    step.status = 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))
            except Exception as e:
                step.logs.append(f"Error: {e}")
                step.status = 'failed'
                run['timeline'][i]['logs'] = list(step.logs)
                run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                run['timeline'][i]['status'] = step.status
                _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))

        # Heuristic verification based on snapshot and diagnostics
        try:
            # Honor debug/forced verified flag if already set
            preflag = bool(run.get('meta', {}).get('verified', False))
            intent = run.get('meta', {}).get('intent') or ''
            verified = bool(preflag)
            if not preflag:
                if intent in ('network', 'wifi'):
                    verified = not bool(snapshot.get('network_ping_ok'))
                elif intent in ('performance', 'slow'):
                    cpu = snapshot.get('cpu_percent')
                    ram_total = snapshot.get('ram_total')
                    ram_available = snapshot.get('ram_available')
                    if isinstance(cpu, (int, float)) and cpu >= 80:
                        verified = True
                    elif isinstance(ram_total, (int, float)) and isinstance(ram_available, (int, float)) and ram_total > 0:
                        verified = (float(ram_available)/float(ram_total)) < 0.15
                elif intent in ('windows_update', 'update'):
                    # rely on confidence > 0.6 as a proxy until deeper check is added
                    verified = float(run.get('meta', {}).get('confidence') or 0.0) >= 0.6
                elif intent in ('bsod', 'crash', 'disk', 'storage'):
                    # Use recent errors proxy: if confidence high, mark verified; detailed parsing requires log analysis
                    verified = float(run.get('meta', {}).get('confidence') or 0.0) >= 0.6
            run.setdefault('meta', {})['verified'] = bool(verified)
        except Exception:
            run.setdefault('meta', {})['verified'] = False

        # If dry-run or confidence too low, mark remediation as planned and finish (diagnostics already ran)
        # NEW: When run is verified, bypass confidence gate and allow execution.
        min_conf = float(run.get('min_confidence') or 0.0)
        conf = float(run.get('meta', {}).get('confidence') or 0.0)
        verified_flag = bool(run.get('meta', {}).get('verified', False))
        gated_by_conf = (min_conf and conf < min_conf)
        if (not allow_execute) or (gated_by_conf and not verified_flag):
            for i, step in enumerate(steps):
                if getattr(step, 'category', 'remediation') == 'diagnostic':
                    # Already executed above; leave status as-is
                    continue
                step.status = 'planned'
                step.logs.append('Planned step (dry-run / low confidence gating).')
                run['timeline'][i]['status'] = step.status
                run['timeline'][i]['logs'] = list(step.logs)
            # Post diagnostics snapshot
            try:
                post_snap = _capture_os_snapshot()
                run['diagnostics_after'] = run_diagnostics(issue, post_snap)
            except Exception:
                pass
            run['final_result'] = _build_final_result(run)
            run['status'] = 'FINISHED'
            run['finished'] = True
            return
        require_admin_consent = bool(run.get('require_admin_consent'))
        # Phase 2: execute remediation steps
        run['status'] = 'RUNNING'
        for i, step in enumerate(steps):
            if getattr(step, 'category', 'remediation') == 'diagnostic':
                # Diagnostics already executed
                continue
            # pause/stop control handling
            while (run.get('control') == 'PAUSED'):
                _broadcast_run_control(run_id, 'paused')
                time.sleep(0.3)
            if run.get('control') == 'STOPPED':
                run['status'] = 'STOPPED'
                run['finished'] = True
                _broadcast_run_control(run_id, 'stopped')
                _broadcast_run_finished(run_id)
                return
            step.status = 'running'
            step.logs.append(f"Executing {step.kind}: {step.label}")
            run['timeline'][i]['status'] = step.status
            run['timeline'][i]['logs'] = list(step.logs)
            run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
            _broadcast_ui_action(run_id, step, phase='running', index=i+1, total_steps=len(steps))
            try:
                if step.kind == 'python_tool':
                    res = execute_step({'tool': step.payload.get('tool_name'), 'args': step.payload.get('params') or {}, 'reason': step.label})
                    ok = bool(res)
                    step.logs.append(str(res))
                    step.status = 'success' if ok else 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase=('success' if ok else 'failed'), index=i+1, total_steps=len(steps))
                elif step.kind == 'shell':
                    cmd = step.payload.get('command')
                    if step.needs_admin and (require_admin_consent or not _is_admin()):
                        step.status = 'waiting_for_admin'
                        step.logs.append('Waiting for admin approval (UAC prompt).')
                        run['timeline'][i]['status'] = step.status
                        run['timeline'][i]['logs'] = list(step.logs)
                        continue
                    engine.current_solution = {'command': cmd, 'description': step.label, 'problem': issue}
                    result = engine.execute_solution()
                    out = (result.get('output') or '')
                    err = (result.get('error') or '')
                    if out:
                        step.logs.append(out[:300])
                    if err:
                        step.logs.append(f"Error: {err}")
                    step.status = 'success' if result.get('success') else 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=i+1, total_steps=len(steps))
                    if (not result.get('success')) and ENABLE_PLAN_REWRITER and rewrite_plan:
                        try:
                            ctx = {'issue': issue, 'intent': run.get('meta', {}).get('intent', 'general')}
                            alts = rewrite_plan(steps, {'id': step.id, 'label': step.label, 'kind': step.kind, 'payload': step.payload}, ctx) or []
                            base = len(run['timeline'])
                            for j, alt in enumerate(alts):
                                idx2 = base + j
                                run['timeline'].append({'index': idx2+1, 'id': alt.get('id'), 'title': alt.get('label'), 'status': 'planned', 'logs': []})
                                if allow_execute:
                                    try:
                                        engine.current_solution = {'command': alt['payload']['command'], 'description': alt['label'], 'problem': issue}
                                        r2 = engine.execute_solution()
                                        run['timeline'][idx2]['status'] = 'success' if r2.get('success') else 'failed'
                                    except Exception:
                                        run['timeline'][idx2]['status'] = 'failed'
                        except Exception:
                            pass
                elif step.kind == 'os_open':
                    target = (step.payload.get('target') or '').strip().lower()
                    allowed_targets = {
                        'task_manager': open_task_manager,
                        'network_settings': open_network_settings,
                        'wifi_settings': open_wifi_settings,
                        'proxy_settings': open_proxy_settings,
                        'network_troubleshooter': run_network_troubleshooter,
                        'services_manager': open_services_manager,
                        'restart_adapter': restart_network_adapter,
                        'disk_cleanup': clear_temp_files,
                        'power_options': fix_slow_performance,
                        'device_manager': update_drivers,
                        'windows_update': open_windows_update,
                        'update_history': open_update_history,
                        'sound_settings': open_sound_settings,
                        'bluetooth_settings': open_bluetooth_settings,
                        'search_settings': open_search_settings,
                    }
                    if (target not in OS_OPEN_ALLOWLIST) or (not OS_AUTONOMY_CONSENT):
                        step.logs.append('Blocked by allow-list or missing user consent')
                        step.status = 'failed'
                        run['timeline'][i]['status'] = step.status
                        run['timeline'][i]['logs'] = list(step.logs)
                        _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))
                    else:
                        fn = allowed_targets.get(target)
                        ok = bool(fn()) if fn else False
                        step.status = 'success' if ok else 'failed'
                        run['timeline'][i]['status'] = step.status
                        run['timeline'][i]['logs'] = list(step.logs)
                        _broadcast_ui_action(run_id, step, phase=('success' if ok else 'failed'), index=i+1, total_steps=len(steps))
                elif step.kind == 'service':
                    # Treat service control as admin-required; honor consent gating
                    action = (step.payload.get('action') or '').strip().lower()
                    name = (step.payload.get('name') or '').strip()
                    if not name:
                        step.logs.append('Service name missing')
                        step.status = 'failed'
                        run['timeline'][i]['logs'] = list(step.logs)
                        run['timeline'][i]['status'] = step.status
                        _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))
                        continue
                    if require_admin_consent or not _is_admin():
                        step.status = 'waiting_for_admin'
                        step.logs.append('Waiting for admin approval (UAC prompt).')
                        run['timeline'][i]['status'] = step.status
                        run['timeline'][i]['logs'] = list(step.logs)
                        run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                        continue
                    # Map actions to PowerShell commands for reliability
                    if action == 'start':
                        cmd = f"powershell -NoProfile -Command \"Start-Service -Name '{name}'\""
                    elif action == 'stop':
                        cmd = f"powershell -NoProfile -Command \"Stop-Service -Name '{name}' -Force\""
                    elif action == 'restart':
                        cmd = f"powershell -NoProfile -Command \"Restart-Service -Name '{name}' -Force\""
                    else:
                        cmd = f"powershell -NoProfile -Command \"Get-Service -Name '{name}'\""
                    engine.current_solution = {'command': cmd, 'description': f"{action.title()} service: {name}", 'problem': issue}
                    result = engine.execute_solution()
                    out = (result.get('output') or '')
                    err = (result.get('error') or '')
                    if out:
                        step.logs.append(out[:300])
                    if err:
                        step.logs.append(f"Error: {err}")
                    step.status = 'success' if result.get('success') else 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['explanation'] = step.user_explanation or run['timeline'][i].get('explanation','')
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=i+1, total_steps=len(steps))
                else:
                    step.logs.append('Unknown step kind')
                    step.status = 'failed'
                    run['timeline'][i]['logs'] = list(step.logs)
                    run['timeline'][i]['status'] = step.status
                    _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))
            except Exception as e:
                step.logs.append(f"Error: {e}")
                step.status = 'failed'
                run['timeline'][i]['logs'] = list(step.logs)
                run['timeline'][i]['status'] = step.status
                _broadcast_ui_action(run_id, step, phase='failed', index=i+1, total_steps=len(steps))
        # Post-run diagnostics to check resolution
        try:
            post_snap = _capture_os_snapshot()
            run['diagnostics_after'] = run_diagnostics(issue, post_snap)
        except Exception:
            run['diagnostics_after'] = {'issue_class': (run.get('meta', {}).get('intent') or 'general'), 'confirmed': True, 'resolved': False, 'checks': [], 'notes': ''}
        # If not resolved and attempts remain, build alternative plan and try once more
        try:
            if (not (run.get('diagnostics_after') or {}).get('resolved', False)) and run.get('attempts', 1) < int(run.get('max_attempts', 2)):
                alt = _generate_alternative_plan(issue, run)
                base = len(run['timeline'])
                steps.extend(alt)
                run['steps'] = steps
                run['attempts'] = int(run.get('attempts', 1)) + 1
                for j, step in enumerate(alt):
                    idx = base + j
                    run['timeline'].append({'index': idx+1, 'id': step.id, 'title': step.label, 'status': step.status, 'logs': list(step.logs)})
                    # pause/stop control handling
                    while (run.get('control') == 'PAUSED'):
                        _broadcast_run_control(run_id, 'paused')
                        time.sleep(0.3)
                    if run.get('control') == 'STOPPED':
                        run['status'] = 'STOPPED'
                        run['finished'] = True
                        _broadcast_run_control(run_id, 'stopped')
                        return
                    step.status = 'running'
                    step.logs.append(f"Executing {step.kind}: {step.label}")
                    run['timeline'][idx]['status'] = step.status
                    run['timeline'][idx]['logs'] = list(step.logs)
                    _broadcast_ui_action(run_id, step, phase='running', index=idx+1, total_steps=len(steps))
                    try:
                        if step.kind == 'shell':
                            cmd = step.payload.get('command')
                            if step.needs_admin and (require_admin_consent or not _is_admin()):
                                step.status = 'waiting_for_admin'
                                step.logs.append('Waiting for admin approval (UAC prompt).')
                                run['timeline'][idx]['status'] = step.status
                                run['timeline'][idx]['logs'] = list(step.logs)
                                continue
                            engine.current_solution = {'command': cmd, 'description': step.label, 'problem': issue}
                            result = engine.execute_solution()
                            out = (result.get('output') or '')
                            err = (result.get('error') or '')
                            if out:
                                step.logs.append(out[:300])
                            if err:
                                step.logs.append(f"Error: {err}")
                            step.status = 'success' if result.get('success') else 'failed'
                            run['timeline'][idx]['logs'] = list(step.logs)
                            run['timeline'][idx]['status'] = step.status
                            _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=idx+1, total_steps=len(steps))
                        elif step.kind == 'python_tool':
                            res = execute_step({'tool': step.payload.get('tool_name'), 'args': step.payload.get('params') or {}, 'reason': step.label})
                            ok = bool(res)
                            step.logs.append(str(res))
                            step.status = 'success' if ok else 'failed'
                            run['timeline'][idx]['logs'] = list(step.logs)
                            run['timeline'][idx]['status'] = step.status
                            _broadcast_ui_action(run_id, step, phase=('success' if ok else 'failed'), index=idx+1, total_steps=len(steps))
                        else:
                            step.logs.append('Unknown step kind')
                            step.status = 'failed'
                            run['timeline'][idx]['logs'] = list(step.logs)
                            run['timeline'][idx]['status'] = step.status
                            _broadcast_ui_action(run_id, step, phase='failed', index=idx+1, total_steps=len(steps))
                    except Exception as e:
                        step.logs.append(f"Error: {e}")
                        step.status = 'failed'
                        run['timeline'][idx]['logs'] = list(step.logs)
                        run['timeline'][idx]['status'] = step.status
                        _broadcast_ui_action(run_id, step, phase='failed', index=idx+1, total_steps=len(steps))
                # Re-run diagnostics after alternative fixes
                try:
                    post_snap2 = _capture_os_snapshot()
                    run['diagnostics_after'] = run_diagnostics(issue, post_snap2)
                except Exception:
                    pass
        except Exception:
            pass
        run['final_result'] = _build_final_result(run)
        run['status'] = 'FINISHED'
        run['finished'] = True
        _broadcast_run_finished(run_id)

    # --- Comet-style automatic troubleshooting alias endpoints ---
    @app.route('/auto/run', methods=['POST'])
    def auto_run():
        """Start automatic OS troubleshooting (Comet mode alias)."""
        try:
            data = request.get_json() or {}
            issue = (data.get('issue') or '').strip()
            if not issue:
                return jsonify({'error': 'Issue text is required'}), 400
            # default behavior: allow execute unless explicitly dry-run
            allow_execute = True
            dry_run = bool(data.get('dry_run', False))
            require_admin_consent = bool(data.get('require_admin_consent', False))
            min_confidence = float(data.get('min_confidence', 0.0))
            force_verified = bool(data.get('force_verified', False))
            run_id = secrets.token_hex(8)
            OS_COMET_RUNS[run_id] = {
                'run_id': run_id,
                'issue': issue,
                'allow_execute': False if dry_run else allow_execute,
                'created_at': time.time(),
                'finished': False,
                'timeline': [],
                'require_admin_consent': require_admin_consent,
                'min_confidence': min_confidence
            }
            if force_verified:
                OS_COMET_RUNS[run_id].setdefault('meta', {})['verified'] = True
            t = threading.Thread(
                target=_os_comet_worker,
                args=(run_id, issue, OS_COMET_RUNS[run_id]['allow_execute']),
                daemon=True
            )
            t.start()
            task_logger.log(f"AUTO run started: {run_id} | issue='{issue[:50]}'", category='WEB')
            return jsonify({'run_id': run_id})
        except Exception as e:
            task_logger.log(f"AUTO start failed: {e}", level='ERROR', category='WEB')
            return jsonify({'error': f'Failed to start run: {e}'}), 500

    @app.route('/auto/run/<run_id>/status')
    def auto_run_status(run_id: str):
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        return jsonify({
            'run_id': run_id,
            'issue': run['issue'],
            'created_at': run['created_at'],
            'finished': run['finished'],
            'snapshot': run.get('snapshot'),
            'timeline': run['timeline'],
            'meta': run.get('meta', {}),
            'ui_events': run.get('ui_events', [])
        })

    @app.route('/reasoning/run/<run_id>')
    def get_reasoning(run_id: str):
        if not ENABLE_REASONING:
            return jsonify({'error': 'Reasoning disabled'}), 404
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        data = run.get('reasoning') or {'predicates': {}, 'reasoning_tree': [], 'confidence': 0.0}
        return jsonify(data)

    @app.route('/plan-rewrite/<run_id>/step/<step_id>', methods=['POST'])
    def trigger_plan_rewrite(run_id: str, step_id: str):
        if not ENABLE_PLAN_REWRITER:
            return jsonify({'error': 'Plan rewriter disabled'}), 404
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        timeline = run.get('timeline') or []
        steps = run.get('steps') or []
        idx = None
        for i, s in enumerate(timeline):
            if str(s.get('id')) == str(step_id):
                idx = i
                break
        if idx is None:
            return jsonify({'error': 'Step not found'}), 404
        if (timeline[idx].get('status') or '') not in ('failed', 'waiting_for_admin', 'planned'):
            return jsonify({'error': 'Rewrite only allowed for failed/planned/admin-waiting steps'}), 400
        try:
            alt = _generate_alternative_plan(run.get('issue') or '', run)
        except Exception as e:
            return jsonify({'error': f'Failed to generate alternatives: {e}'}), 500
        base = len(timeline)
        allow_execute = bool(run.get('allow_execute'))
        require_admin_consent = bool(run.get('require_admin_consent'))
        appended = 0
        for j, step in enumerate(alt):
            tidx = base + j
            appended += 1
            steps.append(step)
            timeline.append({'index': tidx+1, 'id': step.id, 'title': step.label, 'status': 'planned', 'logs': []})
            if allow_execute and (run.get('status') or '').upper() != 'STOPPED':
                try:
                    if step.kind == 'python_tool':
                        res = execute_step({'tool': step.payload.get('tool_name'), 'args': step.payload.get('params') or {}, 'reason': step.label})
                        ok = bool(res)
                        timeline[tidx]['logs'].append(str(res))
                        timeline[tidx]['status'] = 'success' if ok else 'failed'
                    elif step.kind == 'shell':
                        cmd = step.payload.get('command')
                        needs_admin = bool(getattr(step, 'needs_admin', False))
                        if needs_admin and (require_admin_consent or not _is_admin()):
                            timeline[tidx]['status'] = 'waiting_for_admin'
                            timeline[tidx]['logs'].append('Waiting for admin approval (UAC prompt).')
                        else:
                            engine.current_solution = {'command': cmd, 'description': step.label, 'problem': run.get('issue')}
                            result = engine.execute_solution()
                            if result.get('output'): timeline[tidx]['logs'].append((result.get('output') or '')[:300])
                            if result.get('error'): timeline[tidx]['logs'].append(f"Error: {result.get('error')}")
                            timeline[tidx]['status'] = 'success' if result.get('success') else 'failed'
                    else:
                        timeline[tidx]['status'] = 'failed'
                        timeline[tidx]['logs'].append('Unsupported step kind')
                except Exception as ex:
                    timeline[tidx]['status'] = 'failed'
                    timeline[tidx]['logs'].append(f'Error: {ex}')
        run['steps'] = steps
        run['timeline'] = timeline
        return jsonify({'success': True, 'appended': appended, 'timeline': timeline})

    @app.route('/os-comet/run', methods=['POST'])
    def os_comet_run():
        try:
            data = request.get_json() or {}
            issue = (data.get('issue') or '').strip()
            allow_execute = bool(data.get('allow_execute', True))
            # Quick Wins: dry-run and per-step admin consent flags + min confidence
            dry_run = bool(data.get('dry_run', False))
            require_admin_consent = bool(data.get('require_admin_consent', False))
            min_confidence = float(data.get('min_confidence', 0.0))
            force_verified = bool(data.get('force_verified', False))
            if not issue:
                return jsonify({'error': 'Issue text is required'}), 400
            run_id = secrets.token_hex(8)
            OS_COMET_RUNS[run_id] = {
                'run_id': run_id,
                'issue': issue,
                'allow_execute': False if dry_run else allow_execute,
                'created_at': time.time(),
                'finished': False,
                'status': 'DIAGNOSTIC',
                'control': 'RUNNING',
                'attempts': 0,
                'max_attempts': 2,
                'timeline': [],
                'require_admin_consent': require_admin_consent,
                'min_confidence': min_confidence
            }
            if force_verified:
                OS_COMET_RUNS[run_id].setdefault('meta', {})['verified'] = True
            t = threading.Thread(
                target=_os_comet_worker,
                args=(run_id, issue, OS_COMET_RUNS[run_id]['allow_execute']),
                daemon=True
            )
            t.start()
            task_logger.log(f"OS Autopilot run started: {run_id} | issue='{issue[:50]}'", category='WEB')
            return jsonify({'run_id': run_id})
        except Exception as e:
            task_logger.log(f"OS Autopilot start failed: {e}", level='ERROR', category='WEB')
            return jsonify({'error': f'Failed to start run: {e}'}), 500

    @app.route('/os-comet/run/<run_id>/status')
    def os_comet_status(run_id: str):
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        return jsonify({
        'run_id': run_id,
        'issue': run['issue'],
        'created_at': run['created_at'],
        'finished': run['finished'],
        'status': run.get('status'),
        'control': run.get('control'),
        'snapshot': run.get('snapshot'),
        'timeline': run['timeline'],
        'meta': run.get('meta', {}),
        'diagnostics_before': run.get('diagnostics_before'),
        'diagnostics_after': run.get('diagnostics_after'),
        'attempts': run.get('attempts'),
        'max_attempts': run.get('max_attempts'),
        'final_result': run.get('final_result'),
        'ui_events': run.get('ui_events', []),
        'reasoning': run.get('reasoning')
    })

    @app.route('/reasoning/run/<run_id>')
    def reasoning_run(run_id: str):
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            run = COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        if not ENABLE_REASONING:
            return jsonify({'error': 'Reasoning disabled'}), 403
        rc = run.get('reasoning') or {}
        return jsonify({'predicates': rc.get('predicates', []), 'reasoning_tree': rc.get('reasoning_tree', []), 'confidence': rc.get('confidence', 0.0)})

    @app.route('/os/open', methods=['POST'])
    def os_open():
        try:
            data = request.get_json() or {}
            target = str(data.get('target') or '').strip().lower()
            allowed = {
                'task_manager': open_task_manager,
                'network_settings': open_network_settings,
                'wifi_settings': open_wifi_settings,
                'proxy_settings': open_proxy_settings,
                'network_troubleshooter': run_network_troubleshooter,
                'services_manager': open_services_manager,
                'restart_adapter': restart_network_adapter,
                'disk_cleanup': clear_temp_files,
                'power_options': fix_slow_performance,
                'device_manager': update_drivers,
                'windows_update': open_windows_update,
                'update_history': open_update_history,
                'sound_settings': open_sound_settings,
                'bluetooth_settings': open_bluetooth_settings,
                'search_settings': open_search_settings,
            }
            func = allowed.get(target)
            if not func:
                return jsonify({'error': 'Unsupported target'}), 400
            if (target not in OS_OPEN_ALLOWLIST):
                return jsonify({'error': 'Target not allowed by policy'}), 403
            if not OS_AUTONOMY_CONSENT:
                return jsonify({'error': 'OS autonomy not consented'}), 403
            ok = bool(func())
            return jsonify({'success': ok, 'target': target})
        except Exception as e:
            return jsonify({'error': f'Failed to open: {e}'}), 500
    
    @app.route('/plan-rewrite/<run_id>/step/<step_id>', methods=['POST'])
    def plan_rewrite_endpoint(run_id: str, step_id: str):
        if not ENABLE_PLAN_REWRITER:
            return jsonify({'error': 'Plan rewriter disabled'}), 403
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        steps = run.get('steps') or []
        timeline = run.get('timeline') or []
        idx = None
        for i, s in enumerate(timeline):
            if str(s.get('id')) == str(step_id):
                idx = i
                break
        if idx is None:
            return jsonify({'error': 'Step not found'}), 404
        failed = steps[idx] if idx < len(steps) else {'id': step_id, 'label': timeline[idx].get('title',''), 'kind': 'shell', 'payload': {}}
        ctx = {'issue': run.get('issue',''), 'intent': (run.get('meta',{}) or {}).get('intent','general')}
        alts = rewrite_plan(steps, failed, ctx) if rewrite_plan else []
        base = len(timeline)
        for j, alt in enumerate(alts):
            timeline.append({'index': base+j+1, 'id': alt.get('id'), 'title': alt.get('label'), 'status': 'planned', 'logs': []})
        run['timeline'] = timeline
        run['steps'] = steps + alts
        return jsonify({'success': True, 'appended': alts, 'count': len(alts)})
    
    @app.route('/settings/os-autonomy', methods=['POST'])
    def set_os_autonomy():
        try:
            data = request.get_json() or {}
            enabled = bool(data.get('enabled', False))
            global OS_AUTONOMY_CONSENT
            OS_AUTONOMY_CONSENT = enabled
            return jsonify({'success': True, 'enabled': OS_AUTONOMY_CONSENT})
        except Exception as e:
            return jsonify({'error': f'Failed to set autonomy: {e}'}), 500
    
    @app.route('/settings/os-autonomy', methods=['GET'])
    def get_os_autonomy():
        try:
            return jsonify({'enabled': bool(OS_AUTONOMY_CONSENT)})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/settings/ai-annotation', methods=['GET', 'POST'])
    def ai_annotation_settings():
        try:
            global AI_ANNOTATION_CONSENT
            if request.method == 'POST':
                data = request.get_json() or {}
                AI_ANNOTATION_CONSENT = bool(data.get('enabled', True))
                return jsonify({'success': True, 'enabled': AI_ANNOTATION_CONSENT})
            return jsonify({'enabled': bool(AI_ANNOTATION_CONSENT)})
        except Exception as e:
            return jsonify({'error': f'{e}'}), 500
    
    # ------------------------------
    # Security & Protection routes
    # ------------------------------
    def _security_verdict(defender: dict, firewall: dict) -> str:
        try:
            if defender.get('antivirus_enabled') and defender.get('real_time_enabled') and firewall.get('on'):
                return 'Protected'
            if defender.get('antivirus_enabled') is False or defender.get('real_time_enabled') is False or firewall.get('on') is False:
                return 'At Risk'
            return 'Unknown'
        except Exception:
            return 'Unknown'
    
    def _build_security_plan(signals: dict) -> list[ActionStep]:
        steps: list[ActionStep] = []
        # Diagnostics first
        steps.append(ActionStep(
            id=secrets.token_hex(6),
            label='Check Defender status',
            kind='python_tool',
            payload={'tool_name': 'get_defender_status', 'params': {}},
            category='diagnostic',
            status='pending',
            logs=[]
        ))
        steps.append(ActionStep(
            id=secrets.token_hex(6),
            label='List startup entries',
            kind='python_tool',
            payload={'tool_name': 'list_startup_entries', 'params': {}},
            category='diagnostic',
            status='pending',
            logs=[]
        ))
        steps.append(ActionStep(
            id=secrets.token_hex(6),
            label='Find suspicious processes',
            kind='python_tool',
            payload={'tool_name': 'list_suspicious_processes', 'params': {'top_n': 5}},
            category='diagnostic',
            status='pending',
            logs=[]
        ))
        # Remediation based on signals
        try:
            if not bool(signals.get('defender_real_time', True)):
                steps.append(ActionStep(
                    id=secrets.token_hex(6),
                    label='Enable real-time protection',
                    kind='shell',
                    payload={'command': 'powershell -NoProfile -Command "Set-MpPreference -DisableRealtimeMonitoring $false"'},
                    needs_admin=True,
                    category='remediation',
                    status='pending',
                    logs=[]
                ))
            # Always offer a quick scan
            steps.append(ActionStep(
                id=secrets.token_hex(6),
                label='Run Defender quick scan',
                kind='python_tool',
                payload={'tool_name': 'run_defender_quick_scan', 'params': {}},
                needs_admin=False,
                category='remediation',
                status='pending',
                logs=[]
            ))
            # Disable high-risk startup entries
            risky = [e for e in (signals.get('startup_entries') or []) if (e.get('risk') == 'HIGH')]
            for e in risky[:3]:
                steps.append(ActionStep(
                    id=secrets.token_hex(6),
                    label=f"Disable startup: {e.get('name')}",
                    kind='python_tool',
                    payload={'tool_name': 'disable_startup_entry', 'params': {'name': e.get('name')}},
                    needs_admin=True,
                    category='remediation',
                    status='pending',
                    logs=[]
                ))
            # Kill suspicious processes
            sus = (signals.get('suspicious_processes') or [])[:3]
            for p in sus:
                steps.append(ActionStep(
                    id=secrets.token_hex(6),
                    label=f"Terminate suspicious process: {p.get('name')} ({p.get('pid')})",
                    kind='python_tool',
                    payload={'tool_name': 'kill_suspicious_process', 'params': {'pid': p.get('pid')}},
                    needs_admin=True,
                    category='remediation',
                    status='pending',
                    logs=[]
                ))
        except Exception:
            pass
        return steps
    
    @app.route('/security/status')
    def security_status():
        """Return Defender/Firewall status and verdict."""
        try:
            d = get_defender_status()
            f = get_firewall_status()
            verdict = _security_verdict(d, f)
            summary = "No active threats detected; real-time protection is enabled." if verdict == 'Protected' else (
                "Security features are partially disabled; review and enable protection." if verdict == 'At Risk' else
                "Security status could not be determined."
            )
            return jsonify({
                'success': True,
                'verdict': verdict,
                'defender': d,
                'firewall': f,
                'last_scan_time': d.get('last_quick_scan') or d.get('last_full_scan'),
                'summary': summary
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/security/smart-scan', methods=['POST'])
    def security_smart_scan():
        """Build and start a security run using OS Comet worker."""
        try:
            signals = {}
            d = get_defender_status()
            f = get_firewall_status()
            entries = list_startup_entries()
            sus = list_suspicious_processes(5)
            signals['defender_real_time'] = bool(d.get('real_time_enabled'))
            signals['startup_entries'] = entries
            signals['suspicious_processes'] = sus
            steps = _build_security_plan(signals)
            run_id = secrets.token_hex(8)
            OS_COMET_RUNS[run_id] = {
                'run_id': run_id,
                'issue': 'Security Smart Scan',
                'allow_execute': True,
                'created_at': time.time(),
                'finished': False,
                'status': 'DIAGNOSTIC',
                'control': 'RUNNING',
                'attempts': 0,
                'max_attempts': 1,
                'timeline': [],
                'steps': steps,
                'meta': {'intent': 'security', 'verified': True}
            }
            t = threading.Thread(target=_os_comet_worker, args=(run_id, 'Security Smart Scan', True), daemon=True)
            t.start()
            return jsonify({'run_id': run_id})
        except Exception as e:
            return jsonify({'error': f'Failed to start security scan: {e}'}), 500
    
    @app.route('/security/explain', methods=['POST'])
    def security_explain():
        """Explain a threat/process name/path/hash."""
        try:
            data = request.get_json() or {}
            name = (data.get('name') or '').strip()
            path = (data.get('path') or '') or None
            h = (data.get('hash') or '') or None
            src = (data.get('source') or '') or None
            if not name and not path and not h:
                return jsonify({'error': 'Provide at least name or path'}), 400
            info = explain_threat(name=name, path=path, hash=h, source=src)
            bullets = [
                f"Likely family: {info.get('likely_family')}",
                f"Risk level: {info.get('risk_level')}",
                f"Recommended: {info.get('recommendation')}",
                f"Source: {info.get('source') or 'N/A'}"
            ]
            return jsonify({'success': True, 'insight': bullets, 'raw': info})
        except Exception as e:
            return jsonify({'error': f'Explain failed: {e}'}), 500

    @app.route('/security/defender/realtime', methods=['POST'])
    def security_defender_realtime():
        try:
            data = request.get_json() or {}
            enable = bool(data.get('enable', True))
            ok = set_defender_realtime(enable)
            if not ok:
                return jsonify({'error': 'Failed to set real-time protection'}), 500
            d = get_defender_status()
            return jsonify({'success': True, 'defender': d})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route('/security/defender/quick-scan', methods=['POST'])
    def security_defender_quick_scan():
        try:
            ok = run_defender_quick_scan()
            if not ok:
                return jsonify({'error': 'Quick scan failed'}), 500
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route('/security/defender/update', methods=['POST'])
    def security_defender_update():
        try:
            ok = update_defender_signatures()
            if not ok:
                return jsonify({'error': 'Signature update failed'}), 500
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route('/security/firewall', methods=['POST'])
    def security_firewall():
        try:
            data = request.get_json() or {}
            enabled = bool(data.get('enabled', True))
            ok = set_firewall_enabled(enabled)
            if not ok:
                return jsonify({'error': 'Failed to set firewall'}), 500
            f = get_firewall_status()
            return jsonify({'success': True, 'firewall': f})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route('/os-comet/run/<run_id>/control', methods=['POST'])
    def os_comet_run_control(run_id: str):
        """Pause/Resume/Stop a running OS Autopilot run."""
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        try:
            data = request.get_json() or {}
            action = (data.get('action') or '').upper()
            if action == 'PAUSE':
                run['control'] = 'PAUSED'
                _broadcast_run_control(run_id, 'paused')
            elif action == 'RESUME':
                run['control'] = 'RUNNING'
                _broadcast_run_control(run_id, 'running')
            elif action == 'STOP':
                run['control'] = 'STOPPED'
                run['status'] = 'STOPPED'
                _broadcast_run_control(run_id, 'stopped')
            else:
                return jsonify({'error': 'Unknown action'}), 400
            return jsonify({'ok': True, 'control': run.get('control')})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    def _collect_reliability_snapshot(days: int = 7) -> dict:
        """Collect recent errors/warnings from Windows event logs to mimic Reliability Monitor."""
        try:
            ps_cmd = (
                f"$Start=(Get-Date).AddDays(-{days}); "
                "$events=Get-WinEvent -FilterHashtable @{LogName=@('Application','System'); StartTime=$Start} "
                "| Where-Object {$_.LevelDisplayName -in @('Error','Warning')} "
                "| Sort-Object TimeCreated -Descending "
                "| Select-Object -First 300 "
                "| Select-Object TimeCreated, LevelDisplayName, ProviderName, Id, Message; "
                "$events | ConvertTo-Json -Depth 3"
            )
            rc = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd], capture_output=True, text=True, timeout=25)
            if rc.returncode != 0:
                return {'error': rc.stderr.strip() or 'Failed to query event logs'}
            raw = rc.stdout.strip()
            events = []
            if raw:
                try:
                    parsed = json.loads(raw)
                    events = parsed if isinstance(parsed, list) else [parsed]
                except Exception:
                    events = []
            normalized = []
            for e in events:
                # Normalize TimeCreated to ISO string
                raw_time = e.get('TimeCreated')
                iso_time = ''
                try:
                    if isinstance(raw_time, str) and raw_time.startswith('/Date('):
                        ms_str = ''.join([c for c in raw_time if c.isdigit()])
                        if ms_str:
                            ms = int(ms_str)
                            iso_time = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ms/1000))
                    elif raw_time:
                        # Fallback to string
                        iso_time = str(raw_time)
                except Exception:
                    iso_time = str(raw_time or '')
                normalized.append({
                    'time': iso_time,
                    'level': e.get('LevelDisplayName'),
                    'source': e.get('ProviderName'),
                    'id': e.get('Id'),
                    'message': e.get('Message')
                })
            # Build daily timeline
            by_date: dict[str, dict] = {}
            for e in normalized:
                date = (e.get('time') or '')[:10]
                if not date:
                    continue
                if date not in by_date:
                    by_date[date] = {'date': date, 'errors': 0, 'warnings': 0}
                lvl = (e.get('level') or '').lower()
                if 'error' in lvl:
                    by_date[date]['errors'] += 1
                elif 'warning' in lvl:
                    by_date[date]['warnings'] += 1
            timeline = sorted(by_date.values(), key=lambda x: x['date'], reverse=True)
            # Top sources
            src_counts: dict[str, int] = {}
            for e in normalized:
                src = e.get('source') or 'Unknown'
                src_counts[src] = src_counts.get(src, 0) + 1
            top_sources = sorted(
                [{'source': s, 'count': c} for s, c in src_counts.items()],
                key=lambda x: x['count'], reverse=True
            )[:10]
            # Windows Update failures
            upd_events = [e for e in normalized if (e.get('source') or '').lower().startswith('microsoft-windows-windowsupdateclient') and (e.get('level') or '').lower() == 'error']
            update_failures = {'count': len(upd_events)}
            if upd_events:
                update_failures['latest'] = upd_events[0]
            return {
                'events': normalized,
                'timeline': timeline,
                'top_sources': top_sources,
                'update_failures': update_failures
            }
        except Exception as e:
            return {'error': str(e)}

    @app.route('/os-comet/reliability')
    def os_comet_reliability():
        data = _collect_reliability_snapshot()
        if data.get('error'):
            return jsonify({'error': data['error']}), 500
        return jsonify(data)
    
    @app.route('/admin/recipes/pending', methods=['GET'])
    def admin_recipes_pending():
        try:
            items = list_pending_drafts()
            return jsonify({'success': True, 'items': items})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/admin/recipes/pending/<draft_id>', methods=['GET'])
    def admin_recipes_pending_detail(draft_id: str):
        try:
            d = get_draft(draft_id)
            if not d:
                return jsonify({'error': 'Not found'}), 404
            return jsonify({'success': True, 'item': d})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/admin/recipes/pending/<draft_id>/approve', methods=['POST'])
    def admin_recipes_pending_approve(draft_id: str):
        try:
            ok = approve_draft(draft_id)
            if not ok:
                return jsonify({'success': False, 'error': 'Approve failed'}), 400
            reload_kb()
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/admin/recipes/pending/<draft_id>/reject', methods=['POST'])
    def admin_recipes_pending_reject(draft_id: str):
        try:
            ok = reject_draft(draft_id)
            if not ok:
                return jsonify({'success': False, 'error': 'Reject failed'}), 400
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/admin/recipes/reload', methods=['POST'])
    def admin_recipes_reload():
        try:
            reload_kb()
            return jsonify({'success': True})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/admin/recipes/pending/generate', methods=['POST'])
    def admin_recipes_generate():
        try:
            data = request.get_json() or {}
            min_count = int(data.get('min_count', 3))
            cands = get_candidate_unknowns(min_count)
            created = []
            for c in cands[:5]:
                d = propose_recipe_for_unknown(c)
                created.append(d)
            return jsonify({'success': True, 'created': created})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/os-comet/run/<run_id>/approve/<step_id>', methods=['POST'])
    def os_comet_approve_step(run_id: str, step_id: str):
        """Approve and execute a waiting admin step."""
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        steps = run.get('steps') or []
        timeline = run.get('timeline') or []
        idx = None
        for i, s in enumerate(timeline):
            if s.get('id') == step_id:
                idx = i
                break
        if idx is None:
            return jsonify({'error': 'Step not found'}), 404
        # Allow forced approval re-run even if status changed due to race conditions
        # Proceed when step exists; annotate in logs for transparency.
        step = steps[idx] if idx < len(steps) else None
        if not step:
            return jsonify({'error': 'Step payload missing'}), 500
        try:
            timeline[idx]['status'] = 'running'
            timeline[idx]['logs'].append('Admin approval received. Executing (re-run permitted).')
            _broadcast_ui_action(run_id, step, phase='running', index=idx+1, total_steps=len(steps))
            if step.kind == 'shell':
                cmd = step.payload.get('command')
                engine.current_solution = {'command': cmd, 'description': step.label, 'problem': run.get('issue')}
                result = engine.execute_solution()
                out = (result.get('output') or '')
                err = (result.get('error') or '')
                if out:
                    timeline[idx]['logs'].append(out[:300])
                if err:
                    timeline[idx]['logs'].append(f"Error: {err}")
                timeline[idx]['status'] = 'success' if result.get('success') else 'failed'
                _broadcast_ui_action(run_id, step, phase=('success' if result.get('success') else 'failed'), index=idx+1, total_steps=len(steps))
            elif step.kind == 'python_tool':
                res = execute_step({'tool': step.payload.get('tool_name'), 'args': step.payload.get('params') or {}, 'reason': step.label})
                timeline[idx]['logs'].append(str(res))
                timeline[idx]['status'] = 'success' if bool(res) else 'failed'
                _broadcast_ui_action(run_id, step, phase=('success' if bool(res) else 'failed'), index=idx+1, total_steps=len(steps))
            else:
                timeline[idx]['logs'].append('Unsupported step kind for approval')
                timeline[idx]['status'] = 'failed'
                _broadcast_ui_action(run_id, step, phase='failed', index=idx+1, total_steps=len(steps))
            return jsonify({'success': True, 'timeline': timeline})
        except Exception as e:
            timeline[idx]['logs'].append(f"Error: {e}")
            timeline[idx]['status'] = 'failed'
            _broadcast_ui_action(run_id, step, phase='failed', index=idx+1, total_steps=len(steps))
            return jsonify({'error': str(e)}), 500

    @app.route('/os-comet/run/<run_id>/report')
    def os_comet_report(run_id: str):
        """Return a concise JSON report of the run."""
        run = OS_COMET_RUNS.get(run_id)
        if not run:
            return jsonify({'error': 'Run not found'}), 404
        report = {
            'run_id': run_id,
            'issue': run.get('issue'),
            'created_at': run.get('created_at'),
            'finished': run.get('finished'),
            'meta': run.get('meta', {}),
            'timeline': run.get('timeline', []),
            'final_result': run.get('final_result')
        }
        return jsonify(report)
    
    # Plugin management (fallback-only) endpoints to satisfy frontend contracts
    @app.route('/plugins')
    def get_plugin_info():
        """Return plugin status (fallback mode)"""
        try:
            status = plugin_loading_status
            return jsonify({
                'success': True,
                'available_plugins': [],
                'plugin_info': {},
                'active_plugin': active_plugin_name,
                'status': status,
                'message': 'Running in fallback mode (enhanced TF-IDF)'
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/plugins/switch', methods=['POST'])
    def switch_plugin():
        """Switch plugin (not available in fallback mode)"""
        return jsonify({'error': 'Plugins not loaded yet'}), 400
    
    @app.route('/plugins/benchmark', methods=['POST'])
    def benchmark_plugins():
        """Benchmark plugins (not available in fallback mode)"""
        return jsonify({'error': 'Plugins not loaded yet'}), 400
            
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
    
    @app.route('/system/metrics')
    def system_metrics():
        """Return current system metrics for dashboard display."""
        try:
            metrics = _collect_system_metrics()
            task_logger.log("System metrics requested", category="WEB")
            return jsonify({'success': True, 'metrics': metrics})
        except Exception as e:
            logger.error(f"System metrics failed: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
             
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=False)
