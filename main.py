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

def main():
    """Main launcher with UI priority and Flask fallback"""
    logger.info("Starting FixMate AI Multi-Interface System...")
    
    # Check command line arguments
    force_web = '--web' in sys.argv
    force_ui = '--ui' in sys.argv
    
    if force_web:
        logger.info("Web interface forced via command line")
        launch_flask_fallback()
    elif force_ui:
        logger.info("UI interface forced via command line")
        if not try_ui_interface():
            logger.error("Forced UI interface failed, exiting")
            sys.exit(1)
    else:
        # Try UI first, fallback to Flask
        logger.info("Trying UI interface first, will fallback to web if needed")
        if not try_ui_interface():
            logger.info("UI interface not available, falling back to web interface")
            launch_flask_fallback()

if __name__ == "__main__":
    main()
