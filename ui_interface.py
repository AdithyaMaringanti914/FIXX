#!/usr/bin/env python3
"""
FixMate AI - Modern Native UI Interface using CustomTkinter
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import scrolledtext, messagebox
import threading
import queue
import logging
import json
import time
import psutil
import subprocess
import platform
import ctypes
import os
from datetime import datetime
from pathlib import Path

# Import core functionality
from core_engine import FixMateEngine, TaskLogger

class FixMateUI:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.engine = FixMateEngine()
        self.task_logger = TaskLogger()
        # Autopilot state
        self.autopilot_enabled = False
        self.autopilot_threshold_value = 0.8  # default > 80%
        self.autopilot_last_run = 0.0
        self.autopilot_cooldown_seconds = 60
        # Hotkey state
        self.hotkey_active = False
        self.setup_ui()
        
    def setup_ui(self):
        """Setup the modern CustomTkinter interface"""
        
        # Configure theme
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # Create main window
        self.root = ctk.CTk()
        self.root.title("FixMate AI - System Issue Resolver")
        self.root.geometry("1200x800")
        self.root.minsize(800, 600)
        
        # Create main frames
        self.setup_frames()
        self.setup_header()
        self.setup_main_content()
        self.setup_sidebar()
        self.setup_footer()
        
        # Start background tasks
        self.start_background_tasks()
        
    def setup_frames(self):
        """Setup the main frame structure"""
        
        # Header frame
        self.header_frame = ctk.CTkFrame(self.root, height=80)
        self.header_frame.pack(fill="x", padx=10, pady=(10, 5))
        self.header_frame.pack_propagate(False)
        
        # Main content frame
        self.content_frame = ctk.CTkFrame(self.root)
        self.content_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Create content grid
        self.content_frame.grid_columnconfigure(0, weight=2)
        self.content_frame.grid_columnconfigure(1, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)
        
        # Left panel (main interaction)
        self.left_panel = ctk.CTkFrame(self.content_frame)
        self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(10, 5), pady=10)
        
        # Right panel (logs and system info)
        self.right_panel = ctk.CTkFrame(self.content_frame)
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(5, 10), pady=10)
        
        # Footer frame
        self.footer_frame = ctk.CTkFrame(self.root, height=50)
        self.footer_frame.pack(fill="x", padx=10, pady=(5, 10))
        self.footer_frame.pack_propagate(False)
        
    def setup_header(self):
        """Setup header with title and status"""
        
        # Title
        title_label = ctk.CTkLabel(
            self.header_frame, 
            text="🔧 FixMate AI", 
            font=ctk.CTkFont(size=28, weight="bold")
        )
        title_label.pack(side="left", padx=20, pady=20)
        
        # Status & Controls frame
        status_frame = ctk.CTkFrame(self.header_frame)
        status_frame.pack(side="right", padx=20, pady=15)
        
        # AI Status
        self.ai_status_label = ctk.CTkLabel(
            status_frame, 
            text="AI: Ready", 
            font=ctk.CTkFont(size=12)
        )
        self.ai_status_label.pack(side="left", padx=10, pady=5)
        
        # System Status
        self.system_status_label = ctk.CTkLabel(
            status_frame, 
            text="System: Monitoring", 
            font=ctk.CTkFont(size=12)
        )
        self.system_status_label.pack(side="left", padx=10, pady=5)

        # Autopilot toggle
        self.autopilot_switch = ctk.CTkSwitch(
            status_frame,
            text="Autopilot",
            command=self.toggle_autopilot
        )
        self.autopilot_switch.pack(side="left", padx=10, pady=5)

        # Confidence threshold menu
        self.threshold_menu = ctk.CTkOptionMenu(
            status_frame,
            values=["> 50%", "> 60%", "> 70%", "> 80%", "> 90%"],
            command=self.set_threshold
        )
        self.threshold_menu.set("> 80%")
        self.threshold_menu.pack(side="left", padx=10, pady=5)
        
    def setup_main_content(self):
        """Setup main interaction area"""
        
        # Configure grid
        self.left_panel.grid_rowconfigure(1, weight=1)
        self.left_panel.grid_columnconfigure(0, weight=1)
        
        # Error input section
        input_frame = ctk.CTkFrame(self.left_panel)
        input_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=15)
        input_frame.grid_columnconfigure(0, weight=1)
        
        # Input label
        input_label = ctk.CTkLabel(
            input_frame, 
            text="Describe Your System Issue:",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        input_label.grid(row=0, column=0, sticky="w", padx=15, pady=(15, 5))
        
        # Error input textbox
        self.error_input = ctk.CTkTextbox(
            input_frame, 
            height=120
        )
        # Insert placeholder text manually since placeholder_text isn't supported
        placeholder_text = "Describe your computer problem in detail...\n\nExamples:\n• My screen keeps flickering\n• WiFi won't connect\n• Computer is running very slow"
        self.error_input.insert("0.0", placeholder_text)
        self.error_input.configure(text_color=("gray60", "gray40"))
        self.error_input.grid(row=1, column=0, sticky="ew", padx=15, pady=10)
        
        # Analyze button
        self.analyze_btn = ctk.CTkButton(
            input_frame,
            text="🔍 Analyze Issue",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=40,
            command=self.analyze_issue
        )
        self.analyze_btn.grid(row=2, column=0, pady=(5, 15))
        
        # Results section
        self.results_frame = ctk.CTkScrollableFrame(self.left_panel)
        self.results_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        self.results_frame.grid_columnconfigure(0, weight=1)
        
        # Welcome message
        welcome_label = ctk.CTkLabel(
            self.results_frame,
            text="Welcome to FixMate AI! Describe your issue above to get started.",
            font=ctk.CTkFont(size=14),
            text_color="gray"
        )
        welcome_label.grid(row=0, column=0, pady=20)
        
    def setup_sidebar(self):
        """Setup right sidebar with logs and system info"""
        
        # Configure grid
        self.right_panel.grid_rowconfigure(1, weight=1)
        self.right_panel.grid_rowconfigure(3, weight=1)
        self.right_panel.grid_columnconfigure(0, weight=1)
        
        # System Monitor section
        monitor_label = ctk.CTkLabel(
            self.right_panel,
            text="System Monitor",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        monitor_label.grid(row=0, column=0, pady=(15, 5))
        
        # System info frame
        self.system_info = ctk.CTkTextbox(self.right_panel, height=200)
        self.system_info.grid(row=1, column=0, sticky="nsew", padx=15, pady=5)
        
        # Task Logs section
        logs_label = ctk.CTkLabel(
            self.right_panel,
            text="Task Manager Logs",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        logs_label.grid(row=2, column=0, pady=(15, 5))
        
        # Logs display
        self.logs_display = ctk.CTkTextbox(self.right_panel, height=300)
        self.logs_display.grid(row=3, column=0, sticky="nsew", padx=15, pady=(5, 15))
        
        # Clear logs button
        clear_btn = ctk.CTkButton(
            self.right_panel,
            text="Clear Logs",
            command=self.clear_logs,
            height=30
        )
        clear_btn.grid(row=4, column=0, pady=(0, 15))
        
    def setup_footer(self):
        """Setup footer with status and controls"""
        
        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(self.footer_frame)
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=20, pady=15)
        self.progress_bar.set(0)
        
        # Status label
        self.status_label = ctk.CTkLabel(
            self.footer_frame, 
            text="Ready", 
            font=ctk.CTkFont(size=12)
        )
        self.status_label.pack(side="right", padx=20, pady=15)

        self.admin_btn = ctk.CTkButton(
            self.footer_frame,
            text="🛡 Run as Admin",
            command=self.request_elevation,
            height=30
        )
        self.admin_btn.pack(side="right", padx=10, pady=10)
        try:
            if self.is_admin():
                self.admin_btn.configure(state="disabled", text="🛡 Admin Active")
        except Exception:
            pass

        # Auto Heal button
        self.autoheal_btn = ctk.CTkButton(
            self.footer_frame,
            text="🩺 Auto Heal",
            command=self.trigger_auto_heal,
            height=30
        )
        self.autoheal_btn.pack(side="right", padx=10, pady=10)

        # Hotkey status indicator
        try:
            self.hotkey_status_label = ctk.CTkLabel(
                self.footer_frame,
                text="Hotkeys: Ctrl+Alt+H | Ctrl+Shift+H (Registering…)",
                font=ctk.CTkFont(size=12)
            )
            self.hotkey_status_label.pack(side="right", padx=10, pady=10)

            # Toggle switch to enable/disable global hotkeys
            self.hotkey_switch = ctk.CTkSwitch(
                self.footer_frame,
                text="Hotkeys",
                command=self.on_hotkey_toggle
            )
            self.hotkey_switch.pack(side="right", padx=10, pady=10)
            # Default to enabled; will register in background tasks
            try:
                self.hotkey_switch.select()
            except Exception:
                pass
            self.hotkeys_enabled = True
        except Exception:
            pass
        
    def start_background_tasks(self):
        """Start background monitoring tasks"""
        
        # Start system monitoring thread
        self.monitor_thread = threading.Thread(target=self.monitor_system, daemon=True)
        self.monitor_thread.start()
        
        # Start log monitoring thread
        self.log_thread = threading.Thread(target=self.monitor_logs, daemon=True)
        self.log_thread.start()

        # Start hotkey listener (non-blocking)
        self.hotkey_thread = threading.Thread(target=self.start_hotkey_listener, daemon=True)
        self.hotkey_thread.start()
        
    def monitor_system(self):
        """Monitor system performance and update display"""
        
        while True:
            try:
                # Get system information
                cpu_percent = psutil.cpu_percent(interval=1)
                memory = psutil.virtual_memory()
                # Use correct root path per-OS to avoid placeholder values
                disk_root = (os.getenv('SystemDrive', 'C:') + '\\') if platform.system() == 'Windows' else '/'
                disk = psutil.disk_usage(disk_root)
                
                # Update system info display
                system_info = f"""CPU Usage: {cpu_percent:.1f}%
Memory: {memory.percent:.1f}% ({memory.used / (1024**3):.1f}GB / {memory.total / (1024**3):.1f}GB)
Disk: {disk.percent:.1f}% ({disk.used / (1024**3):.1f}GB / {disk.total / (1024**3):.1f}GB)

Active Processes: {len(psutil.pids())}
System Load: {'High' if cpu_percent > 80 else 'Normal' if cpu_percent > 50 else 'Low'}
Memory Status: {'Critical' if memory.percent > 90 else 'High' if memory.percent > 75 else 'Normal'}

Last Updated: {datetime.now().strftime('%H:%M:%S')}"""

                # Update UI (thread-safe)
                self.root.after(0, self.update_system_info, system_info)
                
                # Update status
                status = "Normal"
                if cpu_percent > 80 or memory.percent > 90:
                    status = "High Load"
                elif cpu_percent > 50 or memory.percent > 75:
                    status = "Moderate Load"
                
                self.root.after(0, self.update_system_status, status)
                
                time.sleep(5)  # Update every 5 seconds
                
            except Exception as e:
                self.logger.error(f"System monitoring error: {e}")
                time.sleep(10)  # Wait longer on error
                
    def monitor_logs(self):
        """Monitor and display task logs"""
        
        while True:
            try:
                # Get latest logs from TaskLogger
                logs = self.task_logger.get_recent_logs(50)
                
                # Format logs for display
                log_text = "\n".join([
                    f"[{log['timestamp']}] {log['level']}: {log['message']}"
                    for log in logs
                ])
                
                # Update logs display (thread-safe)
                self.root.after(0, self.update_logs_display, log_text)
                
                time.sleep(2)  # Update every 2 seconds
                
            except Exception as e:
                self.logger.error(f"Log monitoring error: {e}")
                time.sleep(5)
                
    def update_system_info(self, info):
        """Update system info display (called from main thread)"""
        self.system_info.delete("1.0", "end")
        self.system_info.insert("1.0", info)
        
    def update_system_status(self, status):
        """Update system status label"""
        self.system_status_label.configure(text=f"System: {status}")
        
    def update_logs_display(self, logs):
        """Update logs display (called from main thread)"""
        self.logs_display.delete("1.0", "end")
        self.logs_display.insert("1.0", logs)
        # Auto-scroll to bottom
        self.logs_display.see("end")
        
    def clear_logs(self):
        """Clear the logs display"""
        self.task_logger.clear_logs()
        self.logs_display.delete("1.0", "end")
        self.logs_display.insert("1.0", "Logs cleared.\n")
        
    def analyze_issue(self):
        """Analyze the user's issue using AI"""
        
        issue_text = self.error_input.get("1.0", "end-1c").strip()
        
        if not issue_text:
            messagebox.showwarning("Input Required", "Please describe your system issue first.")
            return
            
        # Log the analysis request
        self.task_logger.log(f"Analysis requested for: {issue_text[:50]}...")
        
        # Start analysis in background thread
        analysis_thread = threading.Thread(
            target=self.perform_analysis, 
            args=(issue_text,), 
            daemon=True
        )
        analysis_thread.start()
        
        # Update UI state
        self.analyze_btn.configure(text="🔄 Analyzing...", state="disabled")
        self.status_label.configure(text="Analyzing issue...")
        self.progress_bar.set(0.3)
        
    def perform_analysis(self, issue_text):
        """Perform the actual analysis in background thread"""
        
        try:
            # Use the core engine for analysis
            result = self.engine.analyze_issue(issue_text)
            
            # Update UI with results (thread-safe)
            self.root.after(0, self.display_results, result)
            
        except Exception as e:
            error_msg = f"Analysis failed: {str(e)}"
            self.logger.error(error_msg)
            self.task_logger.log(error_msg, level="ERROR")
            self.root.after(0, self.display_error, error_msg)
            
    def display_results(self, result):
        """Display analysis results in the UI"""
        
        # Clear previous results
        for widget in self.results_frame.winfo_children():
            widget.destroy()
            
        if result.get('success'):
            # Create solution card
            solution_card = ctk.CTkFrame(self.results_frame)
            solution_card.grid(row=0, column=0, sticky="ew", pady=10)
            solution_card.grid_columnconfigure(0, weight=1)
            
            # Header with confidence
            header_frame = ctk.CTkFrame(solution_card)
            header_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=(15, 10))
            header_frame.grid_columnconfigure(0, weight=1)
            
            title_label = ctk.CTkLabel(
                header_frame,
                text="💡 Solution Found!",
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color="lightgreen"
            )
            title_label.grid(row=0, column=0, sticky="w")
            
            confidence_label = ctk.CTkLabel(
                header_frame,
                text=f"Confidence: {result.get('confidence_display', 'Unknown')}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="lightblue"
            )
            confidence_label.grid(row=0, column=1, sticky="e")
            
            # Problem description
            problem_label = ctk.CTkLabel(
                solution_card,
                text=f"Problem: {result.get('problem', 'Unknown')}",
                font=ctk.CTkFont(size=14),
                anchor="w"
            )
            problem_label.grid(row=1, column=0, sticky="ew", padx=15, pady=5)
            
            # Solution description
            desc_label = ctk.CTkLabel(
                solution_card,
                text=f"Solution: {result.get('description', 'No description available')}",
                font=ctk.CTkFont(size=12),
                anchor="w",
                wraplength=500
            )
            desc_label.grid(row=2, column=0, sticky="ew", padx=15, pady=5)
            
            # Apply solution button
            apply_btn = ctk.CTkButton(
                solution_card,
                text="✨ Apply Solution",
                font=ctk.CTkFont(size=14, weight="bold"),
                height=40,
                fg_color="green",
                hover_color="darkgreen",
                command=lambda: self.apply_solution(result)
            )
            apply_btn.grid(row=3, column=0, pady=15)
            
            # Log successful analysis
            self.task_logger.log(f"Solution found: {result.get('confidence_display')} confidence")

            # Autopilot: maybe auto-execute if enabled and confident
            try:
                self.maybe_auto_execute(result)
            except Exception as e:
                self.logger.error(f"Autopilot execution error: {e}")
                self.task_logger.log(f"Autopilot error: {e}", level="ERROR")
            
        else:
            # Display error message
            error_frame = ctk.CTkFrame(self.results_frame)
            error_frame.grid(row=0, column=0, sticky="ew", pady=10)
            
            error_label = ctk.CTkLabel(
                error_frame,
                text=f"❌ {result.get('error', 'Analysis failed')}",
                font=ctk.CTkFont(size=14),
                text_color="salmon"
            )
            error_label.pack(pady=20)
            
        # Reset UI state
        self.analyze_btn.configure(text="🔍 Analyze Issue", state="normal")
        self.status_label.configure(text="Ready")
        self.progress_bar.set(1.0)
        
        # Reset progress bar after a delay
        self.root.after(2000, lambda: self.progress_bar.set(0))

    def toggle_autopilot(self):
        """Toggle autopilot execution on/off"""
        try:
            self.autopilot_enabled = bool(self.autopilot_switch.get())
            state_text = "enabled" if self.autopilot_enabled else "disabled"
            self.task_logger.log(f"Autopilot {state_text}")
        except Exception:
            self.autopilot_enabled = False
            self.task_logger.log("Autopilot disabled due to UI error", level="ERROR")

    def set_threshold(self, value):
        """Set autopilot confidence threshold from menu selection"""
        self.autopilot_threshold_value = self.confidence_text_to_value(value)
        self.task_logger.log(f"Autopilot threshold set to {value}")

    def confidence_text_to_value(self, text):
        mapping = {
            "> 50%": 0.5,
            "> 60%": 0.6,
            "> 70%": 0.7,
            "> 80%": 0.8,
            "> 90%": 0.9,
        }
        return mapping.get(text, 0.8)

    def maybe_auto_execute(self, analysis_result):
        """Auto-execute solution if confidence meets threshold and cooldown allows"""
        if not self.autopilot_enabled:
            return
        confidence = float(analysis_result.get('confidence', 0.0))
        threshold = float(self.autopilot_threshold_value)
        now = time.time()
        if confidence >= threshold and (now - self.autopilot_last_run) >= self.autopilot_cooldown_seconds:
            self.autopilot_last_run = now
            self.status_label.configure(text="Autopilot executing solution...")
            self.progress_bar.set(0.6)
            self.task_logger.log(f"Autopilot executing at {int(confidence*100)}% confidence")
            # Execute in background without confirmation
            threading.Thread(target=self.perform_solution_application, daemon=True).start()
        else:
            # Log reason for not executing
            reason = "cooldown" if (now - self.autopilot_last_run) < self.autopilot_cooldown_seconds else "confidence too low"
            self.task_logger.log(f"Autopilot skipped: {reason}")
        
    def display_error(self, error_msg):
        """Display error message"""
        
        # Clear previous results
        for widget in self.results_frame.winfo_children():
            widget.destroy()
            
        error_frame = ctk.CTkFrame(self.results_frame)
        error_frame.grid(row=0, column=0, sticky="ew", pady=10)
        
        error_label = ctk.CTkLabel(
            error_frame,
            text=f"❌ {error_msg}",
            font=ctk.CTkFont(size=14),
            text_color="salmon"
        )
        error_label.pack(pady=20)
        
        # Reset UI state
        self.analyze_btn.configure(text="🔍 Analyze Issue", state="normal")
        self.status_label.configure(text="Error")
        self.progress_bar.set(0)
        
    def apply_solution(self, result):
        """Apply the suggested solution"""
        
        response = messagebox.askyesno(
            "Apply Solution",
            f"Are you sure you want to apply this solution?\n\n{result.get('description', '')}\n\nThis will execute system commands to fix your issue."
        )
        
        if response:
            # Log solution application
            self.task_logger.log("User confirmed solution application")
            
            # Start application in background
            apply_thread = threading.Thread(
                target=self.perform_solution_application,
                daemon=True
            )
            apply_thread.start()

    def start_hotkey_listener(self):
        """Register global hotkeys to trigger Auto Heal"""
        try:
            import keyboard  # requires admin on some systems
            combos = ['ctrl+alt+h', 'ctrl+shift+h']
            for combo in combos:
                keyboard.add_hotkey(combo, lambda: self.root.after(0, self.trigger_auto_heal))
            self.hotkey_active = True
            self.task_logger.log("Auto Heal hotkeys registered: Ctrl+Alt+H, Ctrl+Shift+H")
            try:
                self.root.after(0, self.update_hotkey_status)
            except Exception:
                pass
        except Exception as e:
            self.hotkey_active = False
            self.task_logger.log(f"Failed to register hotkey: {e}", level="WARNING")
            try:
                self.root.after(0, self.update_hotkey_status)
            except Exception:
                pass

    def update_hotkey_status(self):
        """Update the footer label to reflect hotkey availability"""
        try:
            if getattr(self, 'hotkey_status_label', None) is None:
                return
            if self.hotkey_active:
                self.hotkey_status_label.configure(
                    text="Hotkeys: Ctrl+Alt+H | Ctrl+Shift+H (Active)",
                    text_color="#28a745"  # green
                )
            else:
                if not self.is_admin():
                    self.hotkey_status_label.configure(
                        text="Hotkeys disabled — run as admin",
                        text_color="#fd7e14"  # orange
                    )
                else:
                    self.hotkey_status_label.configure(
                        text="Hotkeys disabled",
                        text_color="#6c757d"  # gray
                    )
        except Exception:
            pass

    def on_hotkey_toggle(self):
        """Handle UI toggle for enabling/disabling hotkeys"""
        try:
            enabled = bool(self.hotkey_switch.get()) if getattr(self, 'hotkey_switch', None) else True
            if enabled:
                self.enable_hotkeys()
            else:
                self.disable_hotkeys()
        except Exception:
            pass

    def enable_hotkeys(self):
        """Enable global hotkeys (register if not active)"""
        try:
            self.hotkeys_enabled = True
            if not getattr(self, 'hotkey_active', False):
                threading.Thread(target=self.start_hotkey_listener, daemon=True).start()
            else:
                try:
                    self.root.after(0, self.update_hotkey_status)
                except Exception:
                    pass
            self.task_logger.log("Auto Heal hotkeys enabled")
        except Exception as e:
            self.task_logger.log(f"Failed to enable hotkeys: {e}", level="WARNING")

    def disable_hotkeys(self):
        """Disable global hotkeys (unhook all)"""
        try:
            import keyboard
            keyboard.unhook_all_hotkeys()
            self.hotkey_active = False
            self.hotkeys_enabled = False
            self.task_logger.log("Auto Heal hotkeys disabled")
            try:
                self.root.after(0, self.update_hotkey_status)
            except Exception:
                pass
        except Exception as e:
            self.task_logger.log(f"Failed to disable hotkeys: {e}", level="WARNING")

    def is_admin(self):
        """Check if running with Administrator rights (Windows)"""
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def trigger_auto_heal(self):
        """Trigger the auto-heal routine with UI feedback"""
        self.status_label.configure(text="Smart Auto Heal scanning...")
        self.progress_bar.set(0.4)
        self.task_logger.log("Auto Heal triggered")
        threading.Thread(target=self.perform_smart_auto_heal, daemon=True).start()

    def request_elevation(self):
        try:
            if platform.system().lower() != 'windows':
                messagebox.showwarning("Unsupported", "Administrator elevation is supported on Windows.")
                return
            try:
                if self.is_admin():
                    messagebox.showinfo("Already Elevated", "Application is already running as Administrator.")
                    return
            except Exception:
                pass
            script_path = str((Path(__file__).parent / "main.py").resolve())
            params = f'"{script_path}" --ui'
            ret = 0
            try:
                ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
            except Exception:
                try:
                    subprocess.run(['powershell', '-NoProfile', '-Command', f'Start-Process -FilePath \"{sys.executable}\" -ArgumentList \"\\\"{script_path}\\\" --ui\" -Verb RunAs'], timeout=5)
                    ret = 33
                except Exception:
                    ret = 0
            if ret and ret > 32:
                self.task_logger.log("Launching elevated UI instance")
                try:
                    self.status_label.configure(text="Relaunching as Administrator…")
                except Exception:
                    pass
                try:
                    self.root.after(750, self.root.destroy)
                except Exception:
                    pass
                threading.Timer(1.2, lambda: os._exit(0)).start()
                messagebox.showinfo("Elevation Requested", "Approve the UAC prompt. The app will relaunch as Admin.")
            else:
                messagebox.showwarning("Elevation Declined", "Administrator elevation was declined or failed.")
        except Exception as e:
            try:
                self.task_logger.log(f"Admin elevation error: {e}", level="ERROR")
            except Exception:
                pass
            messagebox.showerror("Error", f"Failed to request elevation:\n{e}")

    def run_cmd(self, cmd, timeout=30):
        """Run a shell command safely and capture output"""
        try:
            completed = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
            success = completed.returncode == 0
            output = (completed.stdout or '') + (completed.stderr or '')
            return {'success': success, 'output': output.strip()}
        except subprocess.TimeoutExpired:
            return {'success': False, 'output': 'Command timed out'}
        except Exception as e:
            return {'success': False, 'output': f'Error: {e}'}

    def perform_auto_heal(self):
        """Execute curated Windows repair steps and show aggregated results"""
        steps = []
        try:
            is_windows = platform.system().lower() == 'windows'
            if not is_windows:
                messagebox.showwarning("Unsupported", "Auto Heal is currently implemented for Windows.")
                self.status_label.configure(text="Ready")
                self.progress_bar.set(0)
                return

            # Step 1: Restart Explorer
            steps.append(("Restart Explorer (stop)", self.run_cmd("taskkill /f /im explorer.exe")))
            time.sleep(1)
            steps.append(("Restart Explorer (start)", self.run_cmd("start explorer.exe")))

            # Step 2: Clear Temp files
            ps_cmd = (
                "powershell -NoProfile -ExecutionPolicy Bypass -Command "
                "\"Get-ChildItem $env:TEMP -Recurse -Force -ErrorAction SilentlyContinue | "
                "Remove-Item -Recurse -Force -ErrorAction SilentlyContinue\""
            )
            steps.append(("Clear Temp files", self.run_cmd(ps_cmd, timeout=60)))

            # Step 3: Flush DNS
            steps.append(("Flush DNS", self.run_cmd("ipconfig /flushdns")))

            # Step 4: Reset Winsock (may require admin)
            steps.append(("Reset Winsock", self.run_cmd("netsh winsock reset")))

            # Aggregate results
            success_count = sum(1 for name, res in steps if res.get('success'))
            total = len(steps)
            summary_lines = [f"{name}: {'OK' if res.get('success') else 'FAILED'}" for name, res in steps]
            details = "\n\n".join([f"{name} Output:\n{res.get('output','')}" for name, res in steps])
            summary = f"Auto Heal finished: {success_count}/{total} steps succeeded.\n\n" + "\n".join(summary_lines)

            # Show results
            if success_count == total:
                messagebox.showinfo("Auto Heal", summary + "\n\n" + details)
            else:
                messagebox.showwarning("Auto Heal", summary + "\n\n" + details)

            self.task_logger.log(f"Auto Heal completed: {success_count}/{total}")
        except Exception as e:
            self.task_logger.log(f"Auto Heal error: {e}", level="ERROR")
            messagebox.showerror("Auto Heal Error", str(e))
        finally:
            self.status_label.configure(text="Ready")
            self.progress_bar.set(0)

    def parse_service_running(self, sc_output):
        """Simple parser to see if `sc query` output shows RUNNING state"""
        try:
            text = (sc_output or '').lower()
            for line in text.splitlines():
                if 'state' in line and 'running' in line:
                    return True
            return False
        except Exception:
            return False

    def detect_issues(self):
        """Run quick checks to detect common Windows issues and propose fixes"""
        issues = []

        # Network connectivity check: ping IP and hostname
        ping_ip = self.run_cmd("ping -n 2 8.8.8.8")
        ping_host = self.run_cmd("ping -n 2 www.microsoft.com")
        if not ping_ip.get('success') and not ping_host.get('success'):
            issues.append({
                'id': 'network_connectivity',
                'description': 'Network connectivity appears down (ping IP/host failed).',
                'fix_steps': [
                    ('Reset Winsock', 'netsh winsock reset'),
                    ('Release/Renew IP', 'ipconfig /release && ipconfig /renew'),
                    ('Flush DNS', 'ipconfig /flushdns')
                ],
                'requires_admin': True
            })
        elif ping_ip.get('success') and not ping_host.get('success'):
            issues.append({
                'id': 'dns_resolution',
                'description': 'DNS resolution failed (host ping failed, IP ping ok).',
                'fix_steps': [
                    ('Flush DNS', 'ipconfig /flushdns')
                ],
                'requires_admin': False
            })

        # Audio service status
        aud = self.run_cmd("sc query audiosrv")
        if not self.parse_service_running(aud.get('output', '')):
            issues.append({
                'id': 'audio_service',
                'description': 'Windows Audio service not running.',
                'fix_steps': [
                    ('Start Windows Audio', 'net start audiosrv')
                ],
                'requires_admin': True
            })

        # Bluetooth service status
        bt = self.run_cmd("sc query bthserv")
        if not self.parse_service_running(bt.get('output', '')):
            issues.append({
                'id': 'bluetooth_service',
                'description': 'Bluetooth service not running.',
                'fix_steps': [
                    ('Start Bluetooth Service', 'net start bthserv')
                ],
                'requires_admin': True
            })

        # WLAN AutoConfig (Wi-Fi) service
        wlan = self.run_cmd("sc query WlanSvc")
        if not self.parse_service_running(wlan.get('output', '')):
            issues.append({
                'id': 'wlan_service',
                'description': 'WLAN AutoConfig service not running.',
                'fix_steps': [
                    ('Start WLAN AutoConfig', 'net start WlanSvc')
                ],
                'requires_admin': True
            })

        # Windows Search service (common indexing issues)
        wsearch = self.run_cmd("sc query WSearch")
        if not self.parse_service_running(wsearch.get('output', '')):
            issues.append({
                'id': 'search_service',
                'description': 'Windows Search service not running.',
                'fix_steps': [
                    ('Start Windows Search', 'net start "Windows Search"')
                ],
                'requires_admin': True
            })

        # Print Spooler service
        spooler = self.run_cmd("sc query spooler")
        if not self.parse_service_running(spooler.get('output', '')):
            issues.append({
                'id': 'spooler_service',
                'description': 'Print Spooler service not running.',
                'fix_steps': [
                    ('Start Print Spooler', 'net start spooler')
                ],
                'requires_admin': True
            })

        # Low disk space (simple temp cleanup suggestion)
        try:
            import psutil
            du = psutil.disk_usage(str(Path.home().drive if hasattr(Path.home(), 'drive') else 'C:\\'))
            if du.percent >= 90:
                ps_cmd = (
                    "powershell -NoProfile -ExecutionPolicy Bypass -Command "
                    "\"Get-ChildItem $env:TEMP -Recurse -Force -ErrorAction SilentlyContinue | "
                    "Remove-Item -Recurse -Force -ErrorAction SilentlyContinue\""
                )
                issues.append({
                    'id': 'low_disk_space',
                    'description': 'Low disk space detected (>90% used).',
                    'fix_steps': [
                        ('Clear Temp files', ps_cmd)
                    ],
                    'requires_admin': False
                })
        except Exception:
            pass

        return issues

    def perform_smart_auto_heal(self):
        """Scan for common issues and autonomously apply targeted fixes"""
        try:
            is_windows = platform.system().lower() == 'windows'
            if not is_windows:
                messagebox.showwarning("Unsupported", "Smart Auto Heal is implemented for Windows.")
                self.status_label.configure(text="Ready")
                self.progress_bar.set(0)
                return

            # Scan
            self.task_logger.log("Smart scan started")
            issues = self.detect_issues()

            if not issues:
                # Fallback to quick maintenance if nothing obvious detected
                self.task_logger.log("No issues detected; running quick maintenance")
                self.progress_bar.set(0.5)
                self.perform_auto_heal()
                return

            # Apply fixes
            results = []
            fixed = 0
            total_steps = sum(len(i['fix_steps']) for i in issues)
            step_count = 0

            is_admin = self.is_admin()
            for issue in issues:
                self.task_logger.log(f"Fixing: {issue['id']} - {issue['description']}")
                for name, cmd in issue['fix_steps']:
                    step_count += 1
                    self.progress_bar.set(min(0.4 + (0.5 * step_count / max(total_steps, 1)), 0.9))
                    res = self.run_cmd(cmd)
                    results.append((f"{issue['id']} - {name}", res))
                    if res.get('success'):
                        fixed += 1

            # Summarize
            summary_lines = [f"{label}: {'OK' if r.get('success') else 'FAILED'}" for label, r in results]
            details = "\n\n".join([f"{label} Output:\n{r.get('output','')}" for label, r in results])
            summary = (
                f"Smart Auto Heal finished: {fixed}/{total_steps} steps succeeded.\n\n" +
                "\n".join(summary_lines)
            )

            # Admin hint if many admin-requiring steps failed
            admin_failed = any(
                (not r.get('success')) for (label, r) in results
            ) and not is_admin
            if admin_failed:
                summary += "\n\nHint: Some fixes may require Administrator rights. Try running as admin."

            if fixed == total_steps:
                messagebox.showinfo("Auto Heal", summary + "\n\n" + details)
            else:
                messagebox.showwarning("Auto Heal", summary + "\n\n" + details)

            self.task_logger.log(f"Auto Heal completed: {fixed}/{total_steps}")
        except Exception as e:
            self.task_logger.log(f"Auto Heal error: {e}", level="ERROR")
            messagebox.showerror("Auto Heal Error", str(e))
        finally:
            self.status_label.configure(text="Ready")
            self.progress_bar.set(0)
            
    def perform_solution_application(self):
        """Apply solution in background thread"""
        
        try:
            # Use core engine to apply solution
            result = self.engine.execute_solution()
            
            # Update UI with results
            self.root.after(0, self.show_execution_results, result)
            
        except Exception as e:
            error_msg = f"Solution application failed: {str(e)}"
            self.logger.error(error_msg)
            self.task_logger.log(error_msg, level="ERROR")
            self.root.after(0, self.show_execution_error, error_msg)
            
    def show_execution_results(self, result):
        """Show execution results to user"""
        
        if result.get('success'):
            messagebox.showinfo(
                "Solution Applied",
                f"Solution applied successfully!\n\nOutput:\n{result.get('output', 'No output')}"
            )
            out = result.get('output', '')
            self.task_logger.log(f"Solution applied successfully: {out[:200]}" if out else "Solution applied successfully")
        else:
            messagebox.showerror(
                "Application Failed", 
                f"Failed to apply solution:\n{result.get('error', 'Unknown error')}"
            )
            self.task_logger.log(f"Solution application failed: {result.get('error','Unknown error')}", level="ERROR")
            
    def show_execution_error(self, error_msg):
        """Show execution error to user"""
        messagebox.showerror("Error", error_msg)
        
    def run(self):
        """Start the UI application"""
        self.logger.info("Starting native UI interface")
        self.root.mainloop()
        
if __name__ == "__main__":
    app = FixMateUI()
    app.run()
