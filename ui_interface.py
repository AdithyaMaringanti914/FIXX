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
from datetime import datetime
from pathlib import Path

# Import core functionality
from core_engine import FixMateEngine, TaskLogger

class FixMateUI:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.engine = FixMateEngine()
        self.task_logger = TaskLogger()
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
        
        # Status frame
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
        
    def start_background_tasks(self):
        """Start background monitoring tasks"""
        
        # Start system monitoring thread
        self.monitor_thread = threading.Thread(target=self.monitor_system, daemon=True)
        self.monitor_thread.start()
        
        # Start log monitoring thread
        self.log_thread = threading.Thread(target=self.monitor_logs, daemon=True)
        self.log_thread.start()
        
    def monitor_system(self):
        """Monitor system performance and update display"""
        
        while True:
            try:
                # Get system information
                cpu_percent = psutil.cpu_percent(interval=1)
                memory = psutil.virtual_memory()
                disk = psutil.disk_usage('/')
                
                # Update system info display
                system_info = f"""CPU Usage: {cpu_percent:.1f}%
Memory: {memory.percent:.1f}% ({memory.used // (1024**3):.1f}GB / {memory.total // (1024**3):.1f}GB)
Disk: {disk.percent:.1f}% ({disk.used // (1024**3):.1f}GB / {disk.total // (1024**3):.1f}GB)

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
            self.task_logger.log("Solution applied successfully")
        else:
            messagebox.showerror(
                "Application Failed", 
                f"Failed to apply solution:\n{result.get('error', 'Unknown error')}"
            )
            self.task_logger.log("Solution application failed", level="ERROR")
            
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
