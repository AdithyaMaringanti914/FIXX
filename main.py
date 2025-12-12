#!/usr/bin/env python3
"""
FixMate AI - Multi-Interface System Launcher
Tries native UI first, falls back to Flask web interface if UI fails
"""

import sys
import os
import logging
import threading
import time
from pathlib import Path
import ctypes
import subprocess

try:
    import psutil  # Used for simple system health checks in autonomous mode
except Exception:
    psutil = None

# Create logs directory
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'fixmate.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def _monitor_enabled_from_args_env(argv):
    """Determine if OS monitoring should be enabled based on CLI and env.

    Priority:
    1) CLI flags: --monitor / --no-monitor
    2) Env var FIXMATE_MONITOR_ENABLED ("1"/"0", "true"/"false")
    3) Default: enabled
    """
    if '--monitor' in argv:
        return True
    if '--no-monitor' in argv:
        return False
    val = os.environ.get('FIXMATE_MONITOR_ENABLED')
    if val is not None:
        val_lower = str(val).strip().lower()
        return val_lower in ('1', 'true', 'yes', 'on')
    return True

def _notify_enabled_from_args_env(argv):
    """Determine if toast notifications should be shown."""
    if '--notify' in argv:
        return True
    if '--no-notify' in argv:
        return False
    val = os.environ.get('FIXMATE_NOTIFY_ENABLED')
    if val is not None:
        val_lower = str(val).strip().lower()
        return val_lower in ('1', 'true', 'yes', 'on')
    return True

def is_admin():
    """Check if running with Administrator rights (Windows)."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

def run_cmd(command, timeout=30):
    """Run a Windows command and return success with output and error."""
    try:
        proc = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            'success': proc.returncode == 0,
            'output': (proc.stdout or '').strip(),
            'error': (proc.stderr or '').strip(),
            'return_code': proc.returncode,
            'command': command,
        }
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'output': '',
            'error': f'Command timed out after {timeout}s',
            'return_code': 124,
            'command': command,
        }

def try_ui_interface():
    """Try to launch the native UI interface"""
    try:
        logger.info("Attempting to launch native UI interface...")
        
        # Check if display is available (for GUI)
        if os.environ.get('DISPLAY') is None and sys.platform == 'linux':
            logger.warning("No DISPLAY environment variable found, UI may not work")
            return False
            
        # Try importing UI modules
        import customtkinter as ctk
        from ui_interface import FixMateUI
        
        logger.info("UI modules imported successfully")
        
        # Launch UI
        app = FixMateUI()

        # Start OS monitor alongside UI so users get warnings (if enabled)
        try:
            monitor_enabled = _monitor_enabled_from_args_env(sys.argv)
            notify_enabled = _notify_enabled_from_args_env(sys.argv)
            if monitor_enabled:
                from monitor_agent import OSMonitor
                mon = OSMonitor(interval_seconds=int(os.environ.get('FIXMATE_MONITOR_INTERVAL', '60')), notify=notify_enabled)
                mon.start()
                logger.info("OSMonitor started with UI (notify=%s)", notify_enabled)
            else:
                logger.info("OSMonitor disabled for UI mode")
        except Exception as e:
            logger.warning(f"OSMonitor not started with UI: {e}")

        logger.info("Native UI interface launched successfully")
        app.run()
        return True
        
    except ImportError as e:
        logger.error(f"UI dependencies not available: {e}")
        return False
    except Exception as e:
        logger.error(f"UI interface failed to start: {e}")
        return False

def launch_flask_fallback():
    """Launch Flask web interface as fallback"""
    try:
        logger.info("Launching Flask web interface fallback...")
        
        # Import Flask app
        from flask_interface import create_app
        
        app = create_app()
        logger.info("Flask interface started successfully on http://localhost:5000")
        
        # Run Flask on port 5000 for webview compatibility
        app.run(host='0.0.0.0', port=5000, debug=False)
        
    except Exception as e:
        logger.error(f"Flask fallback failed: {e}")
        print(f"Error: Both UI and web interfaces failed to start: {e}")
        sys.exit(1)

def run_autonomous(interval_seconds=600, apply_fixes=False):
    """Run FixMate AI in headless autonomous mode.

    - Monitors basic system health (CPU/Memory) and logs stats
    - Optionally applies lightweight maintenance fixes when thresholds are exceeded
    - Writes progress to `logs/fixmate.log` and `logs/task_manager.log`
    """
    logger.info("Starting autonomous mode (headless)")

    # Instantiate core engine and logger
    try:
        from core_engine import FixMateEngine, TaskLogger
        engine = FixMateEngine()
        task_logger = TaskLogger()
    except Exception as e:
        logger.error(f"Failed to initialize core engine: {e}")
        sys.exit(1)

    admin = is_admin()
    if apply_fixes and not admin:
        logger.warning("Apply fixes requested but not running as Administrator; some fixes may fail.")

    if psutil is None:
        logger.warning("psutil not available; health monitoring limited. Install with `pip install psutil`. ")

    # Thresholds
    cpu_threshold = float(os.environ.get('FIXMATE_CPU_THRESHOLD', '90'))
    mem_threshold = float(os.environ.get('FIXMATE_MEM_THRESHOLD', '85'))

    # Lightweight maintenance steps (safe, fast)
    maintenance_steps = [
        ("Flush DNS cache", "ipconfig /flushdns"),
        ("Winsock reset", "netsh winsock reset"),
        # Temp cleanup via PowerShell (best effort, non-fatal)
        (
            "Cleanup TEMP files",
            "powershell -NoProfile -ExecutionPolicy Bypass -Command \""
            "Get-ChildItem $env:TEMP -Recurse -Force -ErrorAction SilentlyContinue | "
            "Remove-Item -Force -Recurse -ErrorAction SilentlyContinue\"",
        ),
    ]

    # Start OS monitor agent for warnings and predictions (if enabled)
    try:
        monitor_enabled = _monitor_enabled_from_args_env(sys.argv)
        notify_enabled = _notify_enabled_from_args_env(sys.argv)
        if monitor_enabled:
            from monitor_agent import OSMonitor
            mon = OSMonitor(interval_seconds=max(int(os.environ.get('FIXMATE_MONITOR_INTERVAL', interval_seconds)), 30), notify=notify_enabled)
            mon.start()
            logger.info("OSMonitor started in autonomous mode (notify=%s)", notify_enabled)
        else:
            logger.info("OSMonitor disabled for autonomous mode")
    except Exception as e:
        logger.warning(f"OSMonitor not available: {e}")

    # Simple loop
    try:
        while True:
            # Gather stats from engine and system
            stats = engine.get_system_stats()
            cpu = psutil.cpu_percent(interval=1) if psutil else None
            mem = psutil.virtual_memory().percent if psutil else None

            logger.info(
                f"Health: cpu={cpu if cpu is not None else 'n/a'}%, mem={mem if mem is not None else 'n/a'}% | "
                f"cache_hit_rate={stats['cache_stats'].get('hit_rate', 0)}% | issues={stats.get('issues_count')}"
            )
            task_logger.log(
                f"Autonomous heartbeat: cpu={cpu} mem={mem} issues={stats.get('issues_count')}",
                category="AUTONOMY",
            )

            # Apply quick maintenance if thresholds exceeded
            should_maintain = (
                (cpu is not None and cpu >= cpu_threshold) or (mem is not None and mem >= mem_threshold)
            )

            if should_maintain:
                logger.info(
                    f"Threshold exceeded (cpu>={cpu_threshold} or mem>={mem_threshold}); "
                    f"apply_fixes={apply_fixes}. Running maintenance workflow."
                )
                task_logger.log("Maintenance triggered due to thresholds", category="AUTONOMY")

                for name, cmd in maintenance_steps:
                    if not apply_fixes:
                        task_logger.log(f"Dry-run: {name} -> {cmd}", category="AUTONOMY")
                        continue
                    res = run_cmd(cmd)
                    status = "OK" if res['success'] else f"FAILED ({res['error']})"
                    task_logger.log(f"{name}: {status}", category="AUTONOMY")
                    logger.info(f"{name}: {status}")

            # Sleep until next cycle
            time.sleep(max(int(interval_seconds), 30))

    except KeyboardInterrupt:
        logger.info("Autonomous mode interrupted by user")
    except Exception as e:
        logger.error(f"Autonomous mode encountered an error: {e}")

def main():
    """Main launcher with UI priority and Flask fallback"""
    logger.info("Starting FixMate AI Multi-Interface System...")
    
    # Check command line arguments
    force_web = '--web' in sys.argv
    force_ui = '--ui' in sys.argv
    autonomous = '--autonomous' in sys.argv or '--auto' in sys.argv
    # Optional flags
    apply_fixes = '--apply-fixes' in sys.argv
    # Monitor toggles
    monitor_enabled = _monitor_enabled_from_args_env(sys.argv)
    notify_enabled = _notify_enabled_from_args_env(sys.argv)
    # Interval parsing
    interval_seconds = 600
    try:
        if '--interval' in sys.argv:
            idx = sys.argv.index('--interval')
            interval_seconds = int(sys.argv[idx + 1])
    except Exception:
        logger.warning("Invalid or missing value after --interval; defaulting to 600 seconds")
    
    if force_web:
        logger.info("Web interface forced via command line")
        launch_flask_fallback()
    elif force_ui:
        logger.info("UI interface forced via command line")
        if not try_ui_interface():
            logger.error("Forced UI interface failed, exiting")
            sys.exit(1)
    elif autonomous:
        logger.info("Autonomous mode forced via command line")
        run_autonomous(interval_seconds=interval_seconds, apply_fixes=apply_fixes)
    else:
        # Try UI first, fallback to Flask
        logger.info("Trying UI interface first, will fallback to web if needed")
        if not try_ui_interface():
            logger.info("UI interface not available, falling back to web interface")
            launch_flask_fallback()

if __name__ == "__main__":
    main()
