"""
Main GUI Window for LTpowerPlay Automation.

Provides a user-friendly interface for:
- Checking prerequisites
- Selecting and managing project files
- Programming and verifying devices
- Viewing logs and results
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import webbrowser
from pathlib import Path
from typing import Optional
import logging

# Import our modules
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.ltpowerplay_cli import LTpowerPlayCLI, ProgrammingResult
from core.project_manager import ProjectManager
from core.device_info import SUPPORTED_DEVICES
from utils.installer_check import PrerequisitesChecker, PrerequisiteStatus
from utils.logger import setup_logging, get_logger

logger = get_logger(__name__)


class LTpowerPlayAutomationGUI:
    """
    Main GUI application for LTpowerPlay automation.
    
    Implements Option 1C from AN145 with a user-friendly interface.
    """
    
    WINDOW_TITLE = "LTpowerPlay Automation Suite"
    WINDOW_SIZE = "900x700"
    
    def __init__(self):
        """Initialize the GUI application."""
        self.root = tk.Tk()
        self.root.title(self.WINDOW_TITLE)
        self.root.geometry(self.WINDOW_SIZE)
        
        # Initialize components
        self.cli = LTpowerPlayCLI()
        self.project_manager = ProjectManager()
        self.prerequisites_checker = PrerequisitesChecker()
        
        # Variables
        self.project_file_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")
        self.progress_var = tk.DoubleVar(value=0)
        
        # Build UI
        self._create_menu()
        self._create_main_layout()
        self._create_status_bar()
        
        # Initial checks
        self.root.after(500, self._initial_check)
    
    def _create_menu(self):
        """Create the menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Project...", command=self._browse_project)
        file_menu.add_command(label="Import Project...", command=self._import_project)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Tools menu
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Tools", menu=tools_menu)
        tools_menu.add_command(label="Check Prerequisites", command=self._check_prerequisites)
        tools_menu.add_command(label="View Logs Folder", command=self._open_logs_folder)
        tools_menu.add_separator()
        tools_menu.add_command(label="Open LTpowerPlay", command=self._open_ltpowerplay)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Download LTpowerPlay", 
                            command=lambda: webbrowser.open("https://www.analog.com/LTpowerPlay"))
        help_menu.add_command(label="Download FTDI Driver",
                            command=lambda: webbrowser.open("https://ftdichip.com/drivers/d2xx-drivers/"))
        help_menu.add_separator()
        help_menu.add_command(label="AN145 Documentation",
                            command=lambda: webbrowser.open("https://www.analog.com/media/en/technical-documentation/application-notes/an145f.pdf"))
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)
    
    def _create_main_layout(self):
        """Create the main window layout."""
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Programming tab
        self._create_programming_tab()
        
        # Prerequisites tab
        self._create_prerequisites_tab()
        
        # Logs tab
        self._create_logs_tab()
        
        # Devices tab
        self._create_devices_tab()
    
    def _create_programming_tab(self):
        """Create the main programming tab."""
        tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(tab, text="Programming")
        
        # Project file selection
        proj_frame = ttk.LabelFrame(tab, text="Project File", padding="10")
        proj_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Entry(proj_frame, textvariable=self.project_file_var, width=60).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(proj_frame, text="Browse...", command=self._browse_project).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(proj_frame, text="Validate", command=self._validate_project).pack(side=tk.LEFT)
        
        # Project info display
        info_frame = ttk.LabelFrame(tab, text="Project Information", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.project_info_text = tk.Text(info_frame, height=6, state=tk.DISABLED, wrap=tk.WORD)
        self.project_info_text.pack(fill=tk.X)
        
        # Action buttons
        action_frame = ttk.Frame(tab)
        action_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Large action buttons
        btn_style = {'width': 25, 'padding': 10}
        
        self.program_verify_btn = ttk.Button(
            action_frame, 
            text="▶ Program and Verify",
            command=self._program_and_verify,
            **btn_style
        )
        self.program_verify_btn.pack(side=tk.LEFT, padx=5)
        
        self.verify_only_btn = ttk.Button(
            action_frame,
            text="✓ Verify Only",
            command=self._verify_only,
            **btn_style
        )
        self.verify_only_btn.pack(side=tk.LEFT, padx=5)
        
        self.program_only_btn = ttk.Button(
            action_frame,
            text="⚡ Program Only",
            command=self._program_only,
            **btn_style
        )
        self.program_only_btn.pack(side=tk.LEFT, padx=5)
        
        # Progress bar
        progress_frame = ttk.Frame(tab)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.progress_bar = ttk.Progressbar(
            progress_frame, 
            variable=self.progress_var,
            maximum=100,
            mode='determinate'
        )
        self.progress_bar.pack(fill=tk.X)
        
        # Output/result area
        output_frame = ttk.LabelFrame(tab, text="Output", padding="10")
        output_frame.pack(fill=tk.BOTH, expand=True)
        
        self.output_text = scrolledtext.ScrolledText(output_frame, height=12, wrap=tk.WORD)
        self.output_text.pack(fill=tk.BOTH, expand=True)
        
        # Configure text tags for colored output
        self.output_text.tag_configure("success", foreground="green")
        self.output_text.tag_configure("error", foreground="red")
        self.output_text.tag_configure("warning", foreground="orange")
        self.output_text.tag_configure("info", foreground="blue")
    
    def _create_prerequisites_tab(self):
        """Create the prerequisites check tab."""
        tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(tab, text="Prerequisites")
        
        # Description
        desc_label = ttk.Label(
            tab,
            text="Check that all required components are installed for LTpowerPlay automation.\n"
                 "Based on Application Note AN145 - Option 1C (Command Line Interface).",
            wraplength=700
        )
        desc_label.pack(pady=(0, 10))
        
        # Check button
        ttk.Button(tab, text="Run Prerequisites Check", command=self._check_prerequisites).pack(pady=10)
        
        # Results frame
        results_frame = ttk.LabelFrame(tab, text="Results", padding="10")
        results_frame.pack(fill=tk.BOTH, expand=True)
        
        self.prereq_text = scrolledtext.ScrolledText(results_frame, height=15, wrap=tk.WORD)
        self.prereq_text.pack(fill=tk.BOTH, expand=True)
        
        # Download links frame
        links_frame = ttk.LabelFrame(tab, text="Download Links", padding="10")
        links_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(
            links_frame,
            text="Download LTpowerPlay",
            command=lambda: webbrowser.open("https://www.analog.com/LTpowerPlay")
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            links_frame,
            text="Download FTDI Driver",
            command=lambda: webbrowser.open("https://ftdichip.com/drivers/d2xx-drivers/")
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            links_frame,
            text="Install ftd2xx Package",
            command=self._install_ftd2xx
        ).pack(side=tk.LEFT, padx=5)
    
    def _create_logs_tab(self):
        """Create the logs viewer tab."""
        tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(tab, text="Logs")
        
        # Controls
        control_frame = ttk.Frame(tab)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(control_frame, text="Refresh", command=self._refresh_logs).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Clear", command=self._clear_logs).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Open Logs Folder", command=self._open_logs_folder).pack(side=tk.LEFT, padx=5)
        
        # Log display
        self.logs_text = scrolledtext.ScrolledText(tab, wrap=tk.WORD)
        self.logs_text.pack(fill=tk.BOTH, expand=True)
    
    def _create_devices_tab(self):
        """Create the supported devices information tab."""
        tab = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(tab, text="Supported Devices")
        
        # Description
        ttk.Label(
            tab,
            text="LTC Power System Management devices supported by LTpowerPlay:",
            wraplength=700
        ).pack(pady=(0, 10))
        
        # Treeview for devices
        columns = ("Part", "Description", "Channels", "Default Addr", "Demo Board")
        tree = ttk.Treeview(tab, columns=columns, show="headings", height=15)
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150 if col == "Description" else 100)
        
        tree.column("Description", width=250)
        
        # Populate with device info
        for part, info in SUPPORTED_DEVICES.items():
            tree.insert("", tk.END, values=(
                info.part_number,
                info.description[:40] + "..." if len(info.description) > 40 else info.description,
                info.channels,
                f"0x{info.default_address:02X}",
                info.demo_board
            ))
        
        tree.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
    
    def _create_status_bar(self):
        """Create the status bar at the bottom."""
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        ttk.Separator(status_frame, orient=tk.HORIZONTAL).pack(fill=tk.X)
        
        status_label = ttk.Label(status_frame, textvariable=self.status_var, padding="5")
        status_label.pack(side=tk.LEFT)
        
        # LTpowerPlay status indicator
        self.ltpp_status_label = ttk.Label(status_frame, text="LTpowerPlay: Checking...", padding="5")
        self.ltpp_status_label.pack(side=tk.RIGHT)
    
    def _initial_check(self):
        """Perform initial checks when the application starts."""
        if self.cli.is_installed():
            self.ltpp_status_label.config(text="LTpowerPlay: ✓ Installed")
            self._log_output("LTpowerPlay found and ready.", "success")
        else:
            self.ltpp_status_label.config(text="LTpowerPlay: ✗ Not Found")
            self._log_output("WARNING: LTpowerPlay is not installed!", "error")
            self._log_output("Please download from: https://www.analog.com/LTpowerPlay", "info")
            
            # Switch to prerequisites tab
            self.notebook.select(1)
    
    def _browse_project(self):
        """Open file dialog to select a project file."""
        initial_dir = str(self.project_manager.projects_folder)
        
        filepath = filedialog.askopenfilename(
            title="Select LTpowerPlay Project File",
            initialdir=initial_dir,
            filetypes=[
                ("LTpowerPlay Project", "*.proj"),
                ("All files", "*.*")
            ]
        )
        
        if filepath:
            self.project_file_var.set(filepath)
            self._update_project_info(filepath)
    
    def _import_project(self):
        """Import a project file to the projects folder."""
        filepath = filedialog.askopenfilename(
            title="Import LTpowerPlay Project File",
            filetypes=[("LTpowerPlay Project", "*.proj")]
        )
        
        if filepath:
            success, message = self.project_manager.import_project(filepath)
            if success:
                messagebox.showinfo("Import Successful", message)
                self._log_output(message, "success")
            else:
                messagebox.showerror("Import Failed", message)
                self._log_output(message, "error")
    
    def _validate_project(self):
        """Validate the selected project file."""
        filepath = self.project_file_var.get()
        if not filepath:
            messagebox.showwarning("No Project", "Please select a project file first.")
            return
        
        valid, message = self.project_manager.validate_project(filepath)
        if valid:
            messagebox.showinfo("Validation Result", f"✓ {message}")
            self._log_output(f"Project validated: {message}", "success")
        else:
            messagebox.showerror("Validation Failed", message)
            self._log_output(f"Validation failed: {message}", "error")
    
    def _update_project_info(self, filepath: str):
        """Update the project information display."""
        info = self.project_manager.get_project_info(filepath)
        
        self.project_info_text.config(state=tk.NORMAL)
        self.project_info_text.delete(1.0, tk.END)
        
        if info.is_valid:
            text = f"Project: {info.name}\n"
            text += f"Path: {info.filepath}\n"
            text += f"Modified: {info.modified}\n"
            text += f"Devices: {len(info.devices)}\n"
            
            if info.devices:
                text += "\nDevice List:\n"
                for d in info.devices:
                    text += f"  - {d.part_number} @ 0x{d.i2c_address:02X}\n"
        else:
            text = f"Invalid project file: {info.error_message}"
        
        self.project_info_text.insert(1.0, text)
        self.project_info_text.config(state=tk.DISABLED)
    
    def _program_and_verify(self):
        """Program and verify the device (AN145 Option 1C)."""
        self._run_programming_operation("program_and_verify")
    
    def _verify_only(self):
        """Verify device without programming."""
        self._run_programming_operation("verify_only")
    
    def _program_only(self):
        """Program device without verification."""
        self._run_programming_operation("program_only")
    
    def _run_programming_operation(self, operation: str):
        """Run a programming operation in a background thread."""
        filepath = self.project_file_var.get()
        
        if not filepath:
            messagebox.showwarning("No Project", "Please select a project file first.")
            return
        
        if not self.cli.is_installed():
            messagebox.showerror(
                "LTpowerPlay Not Found",
                "LTpowerPlay is not installed.\n\n"
                "Please download from:\nhttps://www.analog.com/LTpowerPlay"
            )
            return
        
        # Disable buttons during operation
        self._set_buttons_state(False)
        self.progress_var.set(0)
        self.status_var.set(f"Running {operation}...")
        
        # Create backup
        self.project_manager.create_backup(filepath)
        
        # Run in background thread
        thread = threading.Thread(
            target=self._execute_operation,
            args=(operation, filepath),
            daemon=True
        )
        thread.start()
    
    def _execute_operation(self, operation: str, filepath: str):
        """Execute the programming operation (runs in background thread)."""
        self._log_output(f"\n{'='*50}", "info")
        self._log_output(f"Starting {operation}...", "info")
        self._log_output(f"Project: {filepath}", "info")
        self._log_output(f"{'='*50}\n", "info")
        
        self.progress_var.set(25)
        
        # Execute operation
        if operation == "program_and_verify":
            result = self.cli.program_and_verify(filepath)
        elif operation == "verify_only":
            result = self.cli.verify_only(filepath)
        elif operation == "program_only":
            result = self.cli.program_only(filepath)
        else:
            self._log_output(f"Unknown operation: {operation}", "error")
            self._set_buttons_state(True)
            return
        
        self.progress_var.set(75)
        
        # Handle result
        if result.result == ProgrammingResult.SUCCESS:
            self._log_output(f"✓ {result.message}", "success")
            self._log_output(f"Duration: {result.duration_seconds:.2f} seconds", "info")
            self.status_var.set("Success!")
        else:
            self._log_output(f"✗ {result.message}", "error")
            if result.details:
                self._log_output(f"Details: {result.details}", "warning")
            self.status_var.set(f"Failed: {result.result.value}")
        
        self.progress_var.set(100)
        self._set_buttons_state(True)
    
    def _set_buttons_state(self, enabled: bool):
        """Enable or disable the action buttons."""
        state = tk.NORMAL if enabled else tk.DISABLED
        self.root.after(0, lambda: self.program_verify_btn.config(state=state))
        self.root.after(0, lambda: self.verify_only_btn.config(state=state))
        self.root.after(0, lambda: self.program_only_btn.config(state=state))
    
    def _log_output(self, message: str, tag: str = None):
        """Log a message to the output text area."""
        def _insert():
            self.output_text.insert(tk.END, message + "\n", tag)
            self.output_text.see(tk.END)
        
        self.root.after(0, _insert)
        logger.info(message)
    
    def _check_prerequisites(self):
        """Run prerequisites check and display results."""
        self.prereq_text.delete(1.0, tk.END)
        
        results = self.prerequisites_checker.check_all()
        
        status_symbols = {
            PrerequisiteStatus.OK: "✓",
            PrerequisiteStatus.WARNING: "⚠",
            PrerequisiteStatus.MISSING: "✗",
            PrerequisiteStatus.ERROR: "✗",
        }
        
        self.prereq_text.insert(tk.END, "Prerequisites Check Results\n")
        self.prereq_text.insert(tk.END, "=" * 50 + "\n\n")
        
        for result in results:
            symbol = status_symbols[result.status]
            line = f"{symbol} {result.name}: {result.message}\n"
            self.prereq_text.insert(tk.END, line)
            
            if result.status != PrerequisiteStatus.OK:
                if result.help_url:
                    self.prereq_text.insert(tk.END, f"   → Download: {result.help_url}\n")
                if result.install_command:
                    self.prereq_text.insert(tk.END, f"   → Run: {result.install_command}\n")
            
            self.prereq_text.insert(tk.END, "\n")
        
        all_ok, summary = self.prerequisites_checker.get_summary()
        
        self.prereq_text.insert(tk.END, "-" * 50 + "\n")
        if all_ok:
            self.prereq_text.insert(tk.END, "✓ All prerequisites satisfied! Ready to program devices.\n")
        else:
            self.prereq_text.insert(tk.END, "✗ Some prerequisites are missing. Please install before continuing.\n")
    
    def _install_ftd2xx(self):
        """Install the ftd2xx Python package."""
        import subprocess
        
        self.status_var.set("Installing ftd2xx...")
        
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "ftd2xx"], check=True)
            messagebox.showinfo("Success", "ftd2xx package installed successfully!")
            self._check_prerequisites()
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Error", f"Failed to install ftd2xx: {e}")
        
        self.status_var.set("Ready")
    
    def _refresh_logs(self):
        """Refresh the logs display."""
        # This would read from log files - simplified for now
        self.logs_text.delete(1.0, tk.END)
        self.logs_text.insert(tk.END, "Log refresh not yet implemented.\n")
        self.logs_text.insert(tk.END, f"Logs folder: {Path(__file__).parent.parent / 'logs'}\n")
    
    def _clear_logs(self):
        """Clear the logs display."""
        self.logs_text.delete(1.0, tk.END)
        self.output_text.delete(1.0, tk.END)
    
    def _open_logs_folder(self):
        """Open the logs folder in file explorer."""
        import os
        logs_path = Path(__file__).parent.parent / "logs"
        logs_path.mkdir(exist_ok=True)
        os.startfile(str(logs_path))
    
    def _open_ltpowerplay(self):
        """Open the LTpowerPlay GUI."""
        if self.cli.is_installed():
            import subprocess
            gui_exe = self.cli.install_path / "LTpowerPlay.exe"
            if gui_exe.exists():
                subprocess.Popen([str(gui_exe)])
            else:
                messagebox.showwarning("Not Found", "LTpowerPlay.exe not found in installation folder.")
        else:
            messagebox.showerror("Not Installed", "LTpowerPlay is not installed.")
    
    def _show_about(self):
        """Show the about dialog."""
        about_text = """LTpowerPlay Automation Suite

Automated programming solution for LTC PSM devices 
using LTpowerPlay Command Line Interface.

Based on Application Note AN145 - Option 1C
(Fully Automated Programming with LTpowerPlay CLI)

Supported Operations:
• Program and Verify (recommended)
• Verify Only
• Program Only

For more information, see AN145:
https://www.analog.com/AN145
"""
        messagebox.showinfo("About", about_text)
    
    def run(self):
        """Start the GUI application."""
        self.root.mainloop()


def main():
    """Entry point for the GUI application."""
    setup_logging()
    app = LTpowerPlayAutomationGUI()
    app.run()


if __name__ == "__main__":
    main()
