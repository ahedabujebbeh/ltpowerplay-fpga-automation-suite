"""
LTC Controller & Sequencer Programmer GUI

Dedicated GUI for programming:
- LTC Controllers (LTC3888, LTC3880, LTC3883, etc.)
- LTC Sequencers (LTC2937, etc.)

Uses LTpowerPlay Command Line Interface (AN145 Option 1C)
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import webbrowser
import subprocess
import os
from pathlib import Path
from typing import Optional, Dict, List
from datetime import datetime
import json
import logging

# Add parent to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.ltpowerplay_cli import LTpowerPlayCLI, ProgrammingResult, ProgrammingStatus
from core.project_manager import ProjectManager
from utils.installer_check import PrerequisitesChecker, PrerequisiteStatus
from utils.logger import setup_logging, get_logger, ProgrammingLogHandler

logger = get_logger(__name__)


class ControllerSequencerProgrammer:
    """
    Main GUI Application for LTC Controller & Sequencer Programming.
    
    Features:
    - Separate tabs for Controllers and Sequencers
    - Project file management
    - One-click programming with verification
    - Real-time status updates
    - Detailed logging
    """
    
    WINDOW_TITLE = "LTC Controller & Sequencer Programmer"
    WINDOW_SIZE = "950x550"
    
    # Color scheme
    COLORS = {
        'success': '#28a745',
        'error': '#dc3545', 
        'warning': '#ffc107',
        'info': '#17a2b8',
        'primary': '#007bff',
        'bg_light': '#f8f9fa',
        'bg_dark': '#343a40'
    }
    
    def __init__(self):
        """Initialize the application."""
        self.root = tk.Tk()
        self.root.title(self.WINDOW_TITLE)
        self.root.geometry(self.WINDOW_SIZE)
        self.root.minsize(800, 600)
        
        # Set icon if available
        try:
            self.root.iconbitmap(default='')
        except:
            pass
        
        # Initialize components
        self.cli = LTpowerPlayCLI()
        self.project_manager = ProjectManager()
        self.prereq_checker = PrerequisitesChecker()
        self.prog_logger = ProgrammingLogHandler()
        
        # Variables
        self.controller_project_var = tk.StringVar()
        self.sequencer_project_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready - Connect DC1613A and select a project file")
        self.is_programming = False
        
        # Device selection variables
        self.selected_controller = tk.StringVar(value="LTC3888")
        self.selected_sequencer = tk.StringVar(value="LTC2937")
        
        # Build the UI
        self._setup_styles()
        self._create_menu()
        self._create_main_ui()
        self._create_status_bar()
        
        # Initial setup
        self.root.after(100, self._on_startup)
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _setup_styles(self):
        """Configure ttk styles."""
        style = ttk.Style()
        
        # Configure button styles
        style.configure('Success.TButton', font=('Segoe UI', 10, 'bold'))
        style.configure('Large.TButton', font=('Segoe UI', 11), padding=10)
        style.configure('Action.TButton', font=('Segoe UI', 10, 'bold'), padding=8)
        
        # Configure label styles
        style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'))
        style.configure('SubHeader.TLabel', font=('Segoe UI', 11, 'bold'))
        style.configure('Status.TLabel', font=('Segoe UI', 9))
    
    def _create_menu(self):
        """Create the menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Controller Project...", 
                             command=lambda: self._browse_project('controller'))
        file_menu.add_command(label="Open Sequencer Project...", 
                             command=lambda: self._browse_project('sequencer'))
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="LTpowerPlay Download",
                             command=lambda: webbrowser.open("https://www.analog.com/LTpowerPlay"))
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)
    
    def _create_main_ui(self):
        """Create the main user interface."""
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Header
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            header_frame, 
            text="LTC Controller & Sequencer Programmer",
            style='Header.TLabel'
        ).pack(side=tk.LEFT)
        
        # Connection status indicator
        self.connection_frame = ttk.Frame(header_frame)
        self.connection_frame.pack(side=tk.RIGHT)
        
        self.connection_indicator = tk.Canvas(
            self.connection_frame, width=16, height=16,
            highlightthickness=0
        )
        self.connection_indicator.pack(side=tk.LEFT, padx=(0, 5))
        self.connection_indicator.create_oval(2, 2, 14, 14, fill='gray', outline='gray', tags='indicator')
        
        self.connection_label = ttk.Label(self.connection_frame, text="Checking...")
        self.connection_label.pack(side=tk.LEFT)
        
        # Create TWO DISTINCT main programming panels side by side
        programming_frame = ttk.Frame(main_frame)
        programming_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Left panel: Controller (LTC3888)
        self._create_controller_panel(programming_frame)
        
        # Right panel: Sequencer (LTC2937)
        self._create_sequencer_panel(programming_frame)
        
        # Bottom: Setup/Config section (collapsible)
        self._create_setup_section(main_frame)
        
        # Output log at bottom
        self._create_output_section(main_frame)
    
    def _create_controller_panel(self, parent):
        """Create the Controller Programming panel (LEFT SIDE)."""
        # Main container with colored border
        panel = tk.LabelFrame(
            parent, 
            text="  CONTROLLER (LTC3888/LTC3880)  ",
            font=('Segoe UI', 12, 'bold'),
            fg='#0066cc',
            bg='#e8f4ff',
            padx=10,
            pady=10
        )
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # Inner frame for content
        inner = ttk.Frame(panel)
        inner.pack(fill=tk.BOTH, expand=True)
        
        # Device label (fixed to LTC3888)
        device_frame = ttk.Frame(inner)
        device_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(device_frame, text="Device: LTC3888", font=('Segoe UI', 10, 'bold')).pack(side=tk.LEFT)
        ttk.Label(device_frame, text="(Dual-Phase DC/DC Controller)", foreground='gray', font=('Segoe UI', 9)).pack(side=tk.LEFT, padx=(10, 0))
        
        # Project file section
        project_frame = ttk.LabelFrame(inner, text="Project File (.proj)", padding="8")
        project_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.controller_project_entry = ttk.Entry(
            project_frame, 
            textvariable=self.controller_project_var,
            width=45
        )
        self.controller_project_entry.pack(fill=tk.X, pady=(0, 5))
        
        btn_row = ttk.Frame(project_frame)
        btn_row.pack(fill=tk.X)
        
        ttk.Button(btn_row, text="Browse...", command=lambda: self._browse_project('controller')).pack(side=tk.LEFT)
        
        self.controller_project_info = ttk.Label(project_frame, text="No project loaded", foreground='gray')
        self.controller_project_info.pack(anchor='w', pady=(5, 0))
        
        # BIG PROGRAM BUTTON
        self.ctrl_program_verify_btn = tk.Button(
            inner,
            text="PROGRAM & VERIFY\nCONTROLLER",
            font=('Segoe UI', 14, 'bold'),
            bg='#28a745',
            fg='white',
            activebackground='#218838',
            activeforeground='white',
            height=3,
            command=lambda: self._program_device('controller', verify=True)
        )
        self.ctrl_program_verify_btn.pack(fill=tk.X, pady=(5, 10))
        
        # Secondary buttons
        btn_frame = ttk.Frame(inner)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.ctrl_verify_btn = tk.Button(
            btn_frame,
            text="VERIFY ONLY",
            font=('Segoe UI', 10),
            bg='#17a2b8',
            fg='white',
            width=14,
            command=lambda: self._verify_device('controller')
        )
        self.ctrl_verify_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.ctrl_read_btn = tk.Button(
            btn_frame,
            text="READ CONFIG",
            font=('Segoe UI', 10),
            bg='#6c757d',
            fg='white',
            width=14,
            command=lambda: self._read_device('controller')
        )
        self.ctrl_read_btn.pack(side=tk.LEFT)
        
        # Progress
        self.ctrl_progress_var = tk.DoubleVar(value=0)
        self.ctrl_progress = ttk.Progressbar(inner, variable=self.ctrl_progress_var, maximum=100)
        self.ctrl_progress.pack(fill=tk.X, pady=(0, 5))
        
        self.ctrl_status_label = ttk.Label(inner, text="Ready to program", font=('Segoe UI', 9))
        self.ctrl_status_label.pack(anchor='w')
    
    def _create_sequencer_panel(self, parent):
        """Create the Sequencer Programming panel (RIGHT SIDE)."""
        # Main container with colored border
        panel = tk.LabelFrame(
            parent, 
            text="  SEQUENCER (LTC2937)  ",
            font=('Segoe UI', 12, 'bold'),
            fg='#cc6600',
            bg='#fff4e6',
            padx=10,
            pady=10
        )
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        # Inner frame for content
        inner = ttk.Frame(panel)
        inner.pack(fill=tk.BOTH, expand=True)
        
        # Device label (fixed to LTC2937)
        device_frame = ttk.Frame(inner)
        device_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(device_frame, text="Device: LTC2937", font=('Segoe UI', 10, 'bold')).pack(side=tk.LEFT)
        ttk.Label(device_frame, text="(6-Ch Power Supply Sequencer)", foreground='gray', font=('Segoe UI', 9)).pack(side=tk.LEFT, padx=(10, 0))
        
        # Project file section
        project_frame = ttk.LabelFrame(inner, text="Project File (.proj)", padding="8")
        project_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.sequencer_project_entry = ttk.Entry(
            project_frame,
            textvariable=self.sequencer_project_var,
            width=45
        )
        self.sequencer_project_entry.pack(fill=tk.X, pady=(0, 5))
        
        btn_row = ttk.Frame(project_frame)
        btn_row.pack(fill=tk.X)
        
        ttk.Button(btn_row, text="Browse...", command=lambda: self._browse_project('sequencer')).pack(side=tk.LEFT)
        
        self.sequencer_project_info = ttk.Label(project_frame, text="No project loaded", foreground='gray')
        self.sequencer_project_info.pack(anchor='w', pady=(5, 0))
        
        # BIG PROGRAM BUTTON
        self.seq_program_verify_btn = tk.Button(
            inner,
            text="PROGRAM & VERIFY\nSEQUENCER",
            font=('Segoe UI', 14, 'bold'),
            bg='#ff8c00',
            fg='white',
            activebackground='#e07b00',
            activeforeground='white',
            height=3,
            command=lambda: self._program_device('sequencer', verify=True)
        )
        self.seq_program_verify_btn.pack(fill=tk.X, pady=(5, 10))
        
        # Secondary buttons
        btn_frame = ttk.Frame(inner)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.seq_verify_btn = tk.Button(
            btn_frame,
            text="VERIFY ONLY",
            font=('Segoe UI', 10),
            bg='#17a2b8',
            fg='white',
            width=14,
            command=lambda: self._verify_device('sequencer')
        )
        self.seq_verify_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.seq_read_btn = tk.Button(
            btn_frame,
            text="READ CONFIG",
            font=('Segoe UI', 10),
            bg='#6c757d',
            fg='white',
            width=14,
            command=lambda: self._read_device('sequencer')
        )
        self.seq_read_btn.pack(side=tk.LEFT)
        
        # Progress
        self.seq_progress_var = tk.DoubleVar(value=0)
        self.seq_progress = ttk.Progressbar(inner, variable=self.seq_progress_var, maximum=100)
        self.seq_progress.pack(fill=tk.X, pady=(0, 5))
        
        self.seq_status_label = ttk.Label(inner, text="Ready to program", font=('Segoe UI', 9))
        self.seq_status_label.pack(anchor='w')
    
    def _create_setup_section(self, parent):
        """Initialize variables needed by other methods."""
        # Quick stats needed for quick_program
        self.quick_stats = {'total': 0, 'passed': 0, 'failed': 0}
        self.quick_project_var = tk.StringVar()
        
        # Default timeout
        self.timeout_var = tk.StringVar(value="120")
        
        # Connection status label (hidden but needed by error handlers)
        self.conn_status_label = ttk.Label(parent, text="")
        
        # Initialize prereq_text as None
        self.prereq_text = None
    
    def _create_output_section(self, parent):
        """Create the output log section."""
        output_frame = ttk.LabelFrame(parent, text="Status", padding="5")
        output_frame.pack(fill=tk.X, pady=(0, 5))
        
        # Output text with scrollbar
        self.output_text = scrolledtext.ScrolledText(
            output_frame,
            height=5,
            wrap=tk.WORD,
            font=('Consolas', 9)
        )
        self.output_text.pack(fill=tk.X)
        
        # Configure tags
        self.output_text.tag_configure('success', foreground='green')
        self.output_text.tag_configure('error', foreground='red')
        self.output_text.tag_configure('warning', foreground='orange')
        self.output_text.tag_configure('info', foreground='blue')
        self.output_text.tag_configure('timestamp', foreground='gray')
    
    def _create_status_bar(self):
        """Create the status bar."""
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        ttk.Separator(status_frame, orient=tk.HORIZONTAL).pack(fill=tk.X)
        
        inner_frame = ttk.Frame(status_frame, padding="3")
        inner_frame.pack(fill=tk.X)
        
        ttk.Label(inner_frame, textvariable=self.status_var).pack(side=tk.LEFT)
        
        # Version info
        ttk.Label(inner_frame, text="AN145 Option 1C", foreground='gray').pack(side=tk.RIGHT)
    
    # ============ Event Handlers ============
    
    def _on_startup(self):
        """Handle application startup."""
        self._log("LTC Controller & Sequencer Programmer started", 'info')
        
        # Check LTpowerPlay
        if self.cli.is_installed():
            self._log(f"[OK] LTpowerPlay found at: {self.cli.install_path}", 'success')
            self._update_connection_status(True, "LTpowerPlay Ready")
        else:
            self._log("[X] LTpowerPlay not found! Please install from analog.com/LTpowerPlay", 'error')
            self._update_connection_status(False, "LTpowerPlay Not Found")
        
        # Note about FTDI - not critical since LTpowerPlay has its own driver
        self._log("Note: FTDI D2XX warning can be ignored - LTpowerPlay uses its own driver", 'info')
        
        # Run initial prereq check in background
        threading.Thread(target=self._background_prereq_check, daemon=True).start()
    
    def _on_close(self):
        """Handle window close."""
        if self.is_programming:
            if not messagebox.askyesno("Confirm Exit", "Programming in progress. Are you sure you want to exit?"):
                return
        self.root.destroy()
    
    def _background_prereq_check(self):
        """Run prerequisites check in background."""
        try:
            results = self.prereq_checker.check_all()
            all_ok, _ = self.prereq_checker.get_summary()
            
            if all_ok:
                self.root.after(0, lambda: self._update_connection_status(True, "All Systems Ready"))
            else:
                missing = [r.name for r in results if r.status == PrerequisiteStatus.MISSING]
                if missing:
                    self.root.after(0, lambda: self._update_connection_status(False, f"Missing: {', '.join(missing)}"))
        except Exception as e:
            logger.error(f"Background prereq check failed: {e}")
    
    def _check_connection(self):
        """Check USB/board connection status."""
        self._log("Checking connection...", 'info')
        self.conn_check_btn.config(state=tk.DISABLED, text="Checking...")
        self.conn_status_label.config(text="[...]", foreground='gray')
        
        # Run in background thread
        def check():
            try:
                result = self.cli.check_connection()
                
                if result.result == ProgrammingResult.SUCCESS:
                    self._update_ui(lambda: self.conn_status_label.config(text="[OK]", foreground='green'))
                    self._update_ui(lambda: self.conn_check_btn.config(bg='#28a745'))
                    self._log("[OK] Connection OK - USB adapter and device detected", 'success')
                    if result.details:
                        self._log(f"Devices: {result.details[:200]}", 'info')
                        
                elif result.result == ProgrammingResult.USB_NOT_CONNECTED:
                    self._update_ui(lambda: self.conn_status_label.config(text="[USB!]", foreground='red'))
                    self._update_ui(lambda: self.conn_check_btn.config(bg='#dc3545'))
                    self._log("[X] USB Programmer NOT CONNECTED!", 'error')
                    self._log("    -> Check DC1613A/USB-SMBus adapter is plugged in", 'warning')
                    self._log("    -> Try a different USB port", 'warning')
                    self._show_error_dialog(
                        "USB Programmer Not Connected",
                        "The DC1613A USB-SMBus adapter is not detected.\n\n"
                        "Please check:\n"
                        "1. DC1613A is plugged into a USB port\n"
                        "2. USB cable is securely connected\n"
                        "3. Try a different USB port\n"
                        "4. Check Device Manager for FTDI device"
                    )
                    
                elif result.result == ProgrammingResult.DEVICE_NOT_FOUND:
                    self._update_ui(lambda: self.conn_status_label.config(text="[PWR?]", foreground='orange'))
                    self._update_ui(lambda: self.conn_check_btn.config(bg='#ffc107'))
                    self._log("[!] USB OK but NO DEVICE found on I2C bus", 'warning')
                    self._log("    -> Board may not be powered ON", 'warning')
                    self._log("    -> Check I2C wiring (SDA, SCL, GND)", 'warning')
                    self._show_error_dialog(
                        "Board Not Powered / Device Not Found",
                        "USB adapter is connected but no I2C device found.\n\n"
                        "Please check:\n"
                        "1. Board power supply is ON\n"
                        "2. Power LED on the board is lit\n"
                        "3. I2C wiring: SDA, SCL, GND connected\n"
                        "4. Device is at expected I2C address"
                    )
                    
                else:
                    self._update_ui(lambda: self.conn_status_label.config(text="[?]", foreground='gray'))
                    self._update_ui(lambda: self.conn_check_btn.config(bg='#6c757d'))
                    self._log(f"[?] Connection status unknown: {result.message}", 'warning')
                    
            except Exception as e:
                self._log(f"[X] Connection check error: {str(e)}", 'error')
                self._update_ui(lambda: self.conn_status_label.config(text="[ERR]", foreground='red'))
            finally:
                self._update_ui(lambda: self.conn_check_btn.config(state=tk.NORMAL, text="Check Connection"))
        
        threading.Thread(target=check, daemon=True).start()
    
    def _show_error_dialog(self, title: str, message: str):
        """Show an error dialog with helpful information."""
        self._update_ui(lambda: messagebox.showerror(title, message))
    
    def _show_nack_troubleshooting_dialog(self):
        """Show a comprehensive troubleshooting dialog for NACK errors."""
        # Create custom dialog
        def show_dialog():
            dialog = tk.Toplevel(self.root)
            dialog.title("Device Not Responding (NACK) - Troubleshooting")
            dialog.geometry("550x500")
            dialog.resizable(False, False)
            dialog.transient(self.root)
            dialog.grab_set()
            
            # Center on parent
            dialog.update_idletasks()
            x = self.root.winfo_x() + (self.root.winfo_width() - 550) // 2
            y = self.root.winfo_y() + (self.root.winfo_height() - 500) // 2
            dialog.geometry(f"+{x}+{y}")
            
            # Header with warning icon
            header = tk.Frame(dialog, bg='#dc3545', height=60)
            header.pack(fill=tk.X)
            header.pack_propagate(False)
            
            tk.Label(
                header,
                text="⚠ Device Not Responding (NACK)",
                font=('Segoe UI', 14, 'bold'),
                bg='#dc3545',
                fg='white'
            ).pack(pady=15)
            
            # Content frame
            content = ttk.Frame(dialog, padding="20")
            content.pack(fill=tk.BOTH, expand=True)
            
            # Explanation
            ttk.Label(
                content,
                text="The device did not acknowledge (NACK) the I2C communication.\nThis usually means one of the following:",
                wraplength=500,
                font=('Segoe UI', 10)
            ).pack(anchor='w', pady=(0, 15))
            
            # Checklist frame
            checklist = ttk.LabelFrame(content, text="Please check the following:", padding="10")
            checklist.pack(fill=tk.X, pady=(0, 15))
            
            checks = [
                ("1. USB Programmer Connected", "Is the DC1613A/USB-SMBus adapter plugged in?"),
                ("2. Board Power Supply", "Is the board powered ON? Check the power LED."),
                ("3. I2C Address Correct", "Does the .proj file have the correct I2C address (e.g., 0x55)?"),
                ("4. Device Present", "Is the LTC3888/LTC2937 chip actually installed on the board?"),
                ("5. I2C Wiring", "Are SDA, SCL, and GND properly connected?"),
                ("6. Pull-up Resistors", "Are I2C pull-up resistors installed (typically 4.7kΩ)?"),
                ("7. No Bus Conflicts", "Is another device using the same I2C address?"),
            ]
            
            for title, desc in checks:
                frame = ttk.Frame(checklist)
                frame.pack(fill=tk.X, pady=2)
                ttk.Label(frame, text="☐", font=('Segoe UI', 10)).pack(side=tk.LEFT)
                ttk.Label(frame, text=title, font=('Segoe UI', 10, 'bold')).pack(side=tk.LEFT, padx=(5, 0))
                ttk.Label(frame, text=f"- {desc}", font=('Segoe UI', 9), foreground='gray').pack(side=tk.LEFT, padx=(5, 0))
            
            # Tip
            tip_frame = ttk.Frame(content)
            tip_frame.pack(fill=tk.X, pady=(0, 15))
            
            ttk.Label(
                tip_frame,
                text="💡 Tip: Try running 'Check Connection' button first to verify USB adapter is detected.",
                wraplength=500,
                font=('Segoe UI', 9, 'italic'),
                foreground='#007bff'
            ).pack(anchor='w')
            
            # Buttons
            btn_frame = ttk.Frame(content)
            btn_frame.pack(fill=tk.X)
            
            tk.Button(
                btn_frame,
                text="Check Connection",
                font=('Segoe UI', 10),
                bg='#17a2b8',
                fg='white',
                width=15,
                command=lambda: [dialog.destroy(), self._check_connection()]
            ).pack(side=tk.LEFT, padx=5)
            
            tk.Button(
                btn_frame,
                text="Retry Programming",
                font=('Segoe UI', 10),
                bg='#28a745',
                fg='white',
                width=15,
                command=dialog.destroy
            ).pack(side=tk.LEFT, padx=5)
            
            tk.Button(
                btn_frame,
                text="Close",
                font=('Segoe UI', 10),
                width=10,
                command=dialog.destroy
            ).pack(side=tk.RIGHT, padx=5)
        
        self._update_ui(show_dialog)
    
    # ============ Project Management ============
    
    def _browse_project(self, device_type: str):
        """Browse for a project file."""
        filepath = filedialog.askopenfilename(
            title=f"Select {device_type.title()} Project File",
            initialdir=str(self.project_manager.projects_folder),
            filetypes=[
                ("LTpowerPlay Project", "*.proj"),
                ("All Files", "*.*")
            ]
        )
        
        if filepath:
            if device_type == 'controller':
                self.controller_project_var.set(filepath)
                self._update_project_info('controller', filepath)
            else:
                self.sequencer_project_var.set(filepath)
                self._update_project_info('sequencer', filepath)
            
            self._log(f"Loaded project: {Path(filepath).name}", 'info')
    
    def _browse_quick_project(self):
        """Browse for quick program project file."""
        filepath = filedialog.askopenfilename(
            title="Select Project File for Quick Programming",
            initialdir=str(self.project_manager.projects_folder),
            filetypes=[("LTpowerPlay Project", "*.proj"), ("All Files", "*.*")]
        )
        if filepath:
            self.quick_project_var.set(filepath)
            self._log(f"Quick program project: {Path(filepath).name}", 'info')
    
    def _update_project_info(self, device_type: str, filepath: str):
        """Update project info display."""
        info = self.project_manager.get_project_info(filepath)
        
        if info.is_valid:
            text = f"✓ Valid project - {len(info.devices)} device(s) - Modified: {info.modified.strftime('%Y-%m-%d %H:%M') if info.modified else 'Unknown'}"
        else:
            text = f"⚠ Invalid project: {info.error_message}"
        
        if device_type == 'controller':
            self.controller_project_info.config(text=text)
        else:
            self.sequencer_project_info.config(text=text)
    
    def _create_new_project(self, device_type: str):
        """Launch LTpowerPlay to create a new project."""
        if not self.cli.is_installed():
            messagebox.showerror("Error", "LTpowerPlay is not installed.")
            return
        
        result = messagebox.askyesno(
            "Create New Project",
            "This will launch LTpowerPlay GUI to create a new project.\n\n"
            "Steps:\n"
            "1. Configure your device settings in LTpowerPlay\n"
            "2. Save the project (File -> Save Project)\n"
            "3. Return here and browse for the saved .proj file\n\n"
            "Launch LTpowerPlay now?"
        )
        
        if result:
            self._launch_ltpowerplay()
    
    # ============ Programming Operations ============
    
    def _program_device(self, device_type: str, verify: bool = True):
        """Program a device."""
        if device_type == 'controller':
            project_file = self.controller_project_var.get()
            progress_var = self.ctrl_progress_var
            status_label = self.ctrl_status_label
            btn = self.ctrl_program_verify_btn
        else:
            project_file = self.sequencer_project_var.get()
            progress_var = self.seq_progress_var
            status_label = self.seq_status_label
            btn = self.seq_program_verify_btn
        
        if not project_file:
            messagebox.showwarning("No Project", "Please select a project file first.")
            return
        
        if not self.cli.is_installed():
            messagebox.showerror("Error", "LTpowerPlay is not installed.")
            return
        
        # Disable button and start operation
        self.is_programming = True
        btn.config(state=tk.DISABLED, bg='gray')
        progress_var.set(0)
        status_label.config(text="Starting programming...")
        
        # Run in thread
        thread = threading.Thread(
            target=self._execute_programming,
            args=(project_file, verify, progress_var, status_label, btn, device_type),
            daemon=True
        )
        thread.start()
    
    def _execute_programming(self, project_file, verify, progress_var, status_label, btn, device_type, retry_count=0):
        """Execute programming in background thread."""
        import time
        import subprocess
        MAX_RETRIES = 2
        
        try:
            # Kill any lingering LTpowerPlay processes before starting
            if retry_count == 0:
                try:
                    subprocess.run(['taskkill', '/F', '/IM', 'LTpowerPlay.Shell.exe'], 
                                   capture_output=True, timeout=5)
                    time.sleep(1)  # Wait for process cleanup
                except:
                    pass
            
            self._log(f"\n{'='*50}", 'info')
            self._log(f"Starting {'Program & Verify' if verify else 'Program'} - {device_type.upper()}", 'info')
            self._log(f"Project: {Path(project_file).name}", 'info')
            if retry_count > 0:
                self._log(f"Retry attempt {retry_count}/{MAX_RETRIES}", 'warning')
            
            self._update_ui(lambda: progress_var.set(10))
            self._update_ui(lambda: status_label.config(text="Preparing..."))
            
            # Add delay between operations to let DC1613A reset
            if retry_count > 0:
                delay = 5 + (retry_count * 2)  # 5s, 7s for successive retries
                self._log(f"Waiting {delay} seconds before retry...", 'info')
                time.sleep(delay)
            
            self._update_ui(lambda: progress_var.set(20))
            self._update_ui(lambda: status_label.config(text="Connecting to device..."))
            
            # Create backup (only on first attempt)
            if retry_count == 0:
                self.project_manager.create_backup(project_file)
            
            self._update_ui(lambda: progress_var.set(40))
            self._update_ui(lambda: status_label.config(text="Programming device..."))
            
            # Set timeout
            try:
                timeout = int(self.timeout_var.get())
                self.cli.set_timeout(timeout)
            except:
                self.cli.set_timeout(120)
            
            # Execute
            if verify:
                result = self.cli.program_and_verify(project_file)
            else:
                result = self.cli.program_only(project_file)
            
            self._update_ui(lambda: progress_var.set(90))
            
            # Handle result
            if result.result == ProgrammingResult.SUCCESS:
                self._log(f"[OK] SUCCESS: {result.message}", 'success')
                self._log(f"Duration: {result.duration_seconds:.2f}s", 'info')
                self._update_ui(lambda: status_label.config(text=f"[OK] SUCCESS - {result.message}"))
                self._update_ui(lambda: progress_var.set(100))
                
                # Flash success color
                self._update_ui(lambda: btn.config(bg='#28a745'))
                
                # Update connection status
                self._update_ui(lambda: self.conn_status_label.config(text="[OK]", foreground='green'))
                
            else:
                # Check for specific errors that shouldn't retry
                no_retry_errors = [
                    ProgrammingResult.USB_NOT_CONNECTED,
                    ProgrammingResult.BOARD_NOT_POWERED,
                    ProgrammingResult.EEPROM_WRITE_PROTECTED,
                    ProgrammingResult.PROJECT_NOT_FOUND,
                    ProgrammingResult.NOT_INSTALLED,
                    ProgrammingResult.NACK_ERROR  # Don't retry NACK - user needs to fix hardware
                ]
                
                if result.result in no_retry_errors:
                    # Don't retry - show helpful error dialog
                    self._log(f"[X] {result.message}", 'error')
                    if result.details:
                        self._log(f"Details: {result.details[:300]}", 'warning')
                    self._update_ui(lambda: status_label.config(text=f"[X] FAILED"))
                    self._update_ui(lambda: btn.config(bg='#dc3545'))
                    
                    # Show specific error dialogs
                    if result.result == ProgrammingResult.USB_NOT_CONNECTED:
                        self._update_ui(lambda: self.conn_status_label.config(text="[USB!]", foreground='red'))
                        self._show_error_dialog(
                            "USB Programmer Not Connected",
                            "The DC1613A USB-SMBus adapter is not detected.\n\n"
                            "Please check:\n"
                            "1. DC1613A is plugged into a USB port\n"
                            "2. USB cable is securely connected\n"
                            "3. Try a different USB port\n"
                            "4. Check Device Manager for FTDI device"
                        )
                    elif result.result == ProgrammingResult.BOARD_NOT_POWERED:
                        self._update_ui(lambda: self.conn_status_label.config(text="[PWR!]", foreground='orange'))
                        self._show_error_dialog(
                            "Board Not Powered",
                            "The target board is not responding.\n\n"
                            "Please check:\n"
                            "1. Board power supply is ON\n"
                            "2. Power LED on the board is lit\n"
                            "3. VIN voltage is within operating range\n"
                            "4. I2C wiring: SDA, SCL, GND connected"
                        )
                    elif result.result == ProgrammingResult.EEPROM_WRITE_PROTECTED:
                        self._show_error_dialog(
                            "EEPROM Write Protected",
                            "The device EEPROM is write-protected.\n\n"
                            "Please check:\n"
                            "1. WP (Write Protect) pin should be LOW\n"
                            "2. Check board schematic for WP connection"
                        )
                    elif result.result == ProgrammingResult.NACK_ERROR:
                        # Show the comprehensive NACK troubleshooting dialog
                        self._update_ui(lambda: self.conn_status_label.config(text="[NACK]", foreground='red'))
                        self._show_nack_troubleshooting_dialog()
                    
                # Check if we should retry for other errors
                elif retry_count < MAX_RETRIES:
                    self._log(f"[!] Attempt {retry_count+1} failed: {result.message}", 'warning')
                    self._log("Retrying with longer delay...", 'info')
                    self._update_ui(lambda: status_label.config(text="Retrying..."))
                    time.sleep(2)  # Brief pause before retry
                    return self._execute_programming(project_file, verify, progress_var, status_label, btn, device_type, retry_count + 1)
                
                else:
                    # Max retries reached
                    self._log(f"[X] FAILED after {MAX_RETRIES+1} attempts: {result.message}", 'error')
                    if result.details:
                        self._log(f"Details: {result.details[:300]}", 'warning')
                    self._update_ui(lambda: status_label.config(text=f"[X] FAILED - {result.message[:50]}"))
                    self._update_ui(lambda: btn.config(bg='#dc3545'))
                    
                    # Show generic error dialog
                    error_msg = result.message if len(result.message) < 200 else result.message[:200] + "..."
                    self._show_error_dialog("Programming Failed", error_msg)
            
        except Exception as e:
            self._log(f"✗ Error: {str(e)}", 'error')
            self._update_ui(lambda: status_label.config(text=f"✗ Error: {str(e)}"))
            
        finally:
            self.is_programming = False
            self._update_ui(lambda: btn.config(state=tk.NORMAL))
            # Reset button color after delay
            self.root.after(3000, lambda: btn.config(bg='#28a745'))
    
    def _verify_device(self, device_type: str):
        """Verify device without programming."""
        if device_type == 'controller':
            project_file = self.controller_project_var.get()
            progress_var = self.ctrl_progress_var
            status_label = self.ctrl_status_label
        else:
            project_file = self.sequencer_project_var.get()
            progress_var = self.seq_progress_var
            status_label = self.seq_status_label
        
        if not project_file:
            messagebox.showwarning("No Project", "Please select a project file first.")
            return
        
        self._log(f"Verifying {device_type}...", 'info')
        progress_var.set(30)
        status_label.config(text="Verifying...")
        
        thread = threading.Thread(
            target=self._execute_verify,
            args=(project_file, progress_var, status_label, device_type),
            daemon=True
        )
        thread.start()
    
    def _execute_verify(self, project_file, progress_var, status_label, device_type):
        """Execute verify in background."""
        try:
            result = self.cli.verify_only(project_file)
            
            self._update_ui(lambda: progress_var.set(100))
            
            if result.result == ProgrammingResult.SUCCESS:
                self._log(f"✓ Verification PASSED", 'success')
                self._update_ui(lambda: status_label.config(text="✓ Verification PASSED"))
            else:
                self._log(f"✗ Verification FAILED: {result.message}", 'error')
                self._update_ui(lambda: status_label.config(text=f"✗ Verification FAILED"))
                
        except Exception as e:
            self._log(f"Verify error: {e}", 'error')
            self._update_ui(lambda: status_label.config(text=f"Error: {e}"))
    
    def _read_device(self, device_type: str):
        """Read configuration from device (launches LTpowerPlay)."""
        if not self.cli.is_installed():
            messagebox.showerror("Error", "LTpowerPlay is not installed.")
            return
        
        messagebox.showinfo(
            "Read Configuration",
            "To read device configuration:\n\n"
            "1. LTpowerPlay will open\n"
            "2. Click 'Go Online' to connect to the device\n"
            "3. The current configuration will be read\n"
            "4. Save as a new project file\n\n"
            "Click OK to launch LTpowerPlay."
        )
        self._launch_ltpowerplay()
    
    def _quick_program(self):
        """Quick program the next board."""
        project_file = self.quick_project_var.get()
        
        if not project_file:
            messagebox.showwarning("No Project", "Please select a project file first.")
            return
        
        self.quick_program_btn.config(state=tk.DISABLED, bg='gray')
        self.quick_progress_var.set(0)
        self.quick_status_label.config(text="Programming...")
        
        thread = threading.Thread(target=self._execute_quick_program, args=(project_file,), daemon=True)
        thread.start()
    
    def _execute_quick_program(self, project_file):
        """Execute quick program in background."""
        try:
            self._update_ui(lambda: self.quick_progress_var.set(30))
            
            result = self.cli.program_and_verify(project_file)
            
            self._update_ui(lambda: self.quick_progress_var.set(100))
            
            self.quick_stats['total'] += 1
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            if result.result == ProgrammingResult.SUCCESS:
                self.quick_stats['passed'] += 1
                log_msg = f"[{timestamp}] Board #{self.quick_stats['total']}: ✓ PASS ({result.duration_seconds:.1f}s)\n"
                self._update_ui(lambda: self.quick_results_text.insert('end', log_msg))
                self._update_ui(lambda: self.quick_status_label.config(text="✓ PASS - Ready for next board"))
                self._update_ui(lambda: self.quick_program_btn.config(bg='#28a745'))
            else:
                self.quick_stats['failed'] += 1
                log_msg = f"[{timestamp}] Board #{self.quick_stats['total']}: ✗ FAIL - {result.message}\n"
                self._update_ui(lambda: self.quick_results_text.insert('end', log_msg))
                self._update_ui(lambda: self.quick_status_label.config(text=f"✗ FAIL - {result.message}"))
                self._update_ui(lambda: self.quick_program_btn.config(bg='#dc3545'))
            
            # Update stats
            self._update_ui(lambda: self.quick_total_label.config(text=str(self.quick_stats['total'])))
            self._update_ui(lambda: self.quick_pass_label.config(text=str(self.quick_stats['passed'])))
            self._update_ui(lambda: self.quick_fail_label.config(text=str(self.quick_stats['failed'])))
            
            self._update_ui(lambda: self.quick_results_text.see('end'))
            
        except Exception as e:
            self._log(f"Quick program error: {e}", 'error')
            
        finally:
            self._update_ui(lambda: self.quick_program_btn.config(state=tk.NORMAL))
            self.root.after(2000, lambda: self.quick_program_btn.config(bg='#28a745'))
    
    def _reset_quick_stats(self):
        """Reset quick program statistics."""
        self.quick_stats = {'total': 0, 'passed': 0, 'failed': 0}
        self.quick_total_label.config(text="0")
        self.quick_pass_label.config(text="0")
        self.quick_fail_label.config(text="0")
        self.quick_results_text.delete('1.0', 'end')
        self._log("Quick program stats reset", 'info')
    
    # ============ UI Helpers ============
    
    def _update_ui(self, func):
        """Thread-safe UI update."""
        self.root.after(0, func)
    
    def _update_connection_status(self, connected: bool, message: str):
        """Update the connection status indicator."""
        color = '#28a745' if connected else '#dc3545'
        self.connection_indicator.itemconfig('indicator', fill=color, outline=color)
        self.connection_label.config(text=message)
    
    def _log(self, message: str, tag: str = None):
        """Log a message to the output."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        def _insert():
            self.output_text.insert('end', f"[{timestamp}] ", 'timestamp')
            self.output_text.insert('end', f"{message}\n", tag)
            self.output_text.see('end')
        
        self.root.after(0, _insert)
        # Use ASCII-safe logging for console
        try:
            logger.info(message)
        except UnicodeEncodeError:
            logger.info(message.encode('ascii', 'replace').decode())
    
    def _clear_output(self):
        """Clear the output log."""
        self.output_text.delete('1.0', 'end')
    
    # ============ Tools & Utilities ============
    
    def _launch_ltpowerplay(self):
        """Launch LTpowerPlay GUI."""
        if not self.cli.is_installed():
            messagebox.showerror("Error", "LTpowerPlay is not installed.")
            return
        
        gui_exe = self.cli.install_path / "LTpowerPlay.exe"
        if gui_exe.exists():
            subprocess.Popen([str(gui_exe)])
            self._log("Launched LTpowerPlay GUI", 'info')
        else:
            messagebox.showerror("Error", "LTpowerPlay.exe not found")
    
    def _check_prerequisites(self):
        """Run and display prerequisites check."""
        results = self.prereq_checker.check_all()
        
        symbols = {
            PrerequisiteStatus.OK: "[OK]",
            PrerequisiteStatus.WARNING: "[!]",
            PrerequisiteStatus.MISSING: "[X]",
            PrerequisiteStatus.ERROR: "[X]"
        }
        
        msg_lines = ["Prerequisites Check Results", "=" * 40, ""]
        
        for r in results:
            msg_lines.append(f"{symbols[r.status]} {r.name}: {r.message}")
            if r.status != PrerequisiteStatus.OK:
                if r.help_url:
                    msg_lines.append(f"   -> {r.help_url}")
        
        all_ok, _ = self.prereq_checker.get_summary()
        msg_lines.append("")
        msg_lines.append("=" * 40)
        msg_lines.append("[OK] All prerequisites met!" if all_ok else "[!] Some items need attention")
        
        # Also log to output
        for line in msg_lines:
            self._log(line, 'success' if all_ok else 'warning')
        
        if all_ok:
            messagebox.showinfo("Prerequisites Check", "\n".join(msg_lines))
        else:
            messagebox.showwarning("Prerequisites Check", "\n".join(msg_lines))
    
    def _scan_devices(self):
        """Scan for connected devices."""
        self._log("Scanning for devices... (launching LTpowerPlay)", 'info')
        self._launch_ltpowerplay()
    
    def _open_projects_folder(self):
        """Open the projects folder."""
        path = self.project_manager.projects_folder
        path.mkdir(exist_ok=True)
        os.startfile(str(path))
    
    def _open_logs_folder(self):
        """Open the logs folder."""
        path = Path(__file__).parent.parent / "logs"
        path.mkdir(exist_ok=True)
        os.startfile(str(path))
    
    def _open_ltpowerplay_folder(self):
        """Open LTpowerPlay installation folder."""
        if self.cli.install_path:
            os.startfile(str(self.cli.install_path))
    
    def _show_about(self):
        """Show about dialog."""
        about = """LTC Controller & Sequencer Programmer

Version 1.0

Automated programming solution for:
• LTC Controllers (LTC3888, LTC3880, LTC3883)
• LTC Sequencers (LTC2937)

Based on Application Note AN145 - Option 1C
(Fully Automated Programming with LTpowerPlay CLI)

Uses official LTpowerPlay software from Analog Devices
for reliable, verified programming operations.

© 2026"""
        messagebox.showinfo("About", about)
    
    def run(self):
        """Start the application."""
        self.root.mainloop()


def main():
    """Entry point."""
    setup_logging()
    app = ControllerSequencerProgrammer()
    app.run()


if __name__ == "__main__":
    main()
