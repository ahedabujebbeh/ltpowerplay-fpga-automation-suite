"""
FPGA Test Automation Suite v3
Complete GUI for:
1. Vishay SiC450 Power Supply Programming (per test procedure)
2. QSPI Flash Loading via Quartus Prime

Test Procedure Steps:
- Load .sicConfig file
- Clear Faults
- Store User All
- Verify completion
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import subprocess
import os
import threading
import time
from pathlib import Path
from typing import Optional, Tuple, Dict

# Import our Vishay programmer
from vishay_programmer_v4 import VishayProgrammer

# ============================================================================
# Configuration
# ============================================================================
QUARTUS_PATH = r"C:\altera_pro\25.3.1\qprogrammer\quartus\bin64"
DEFAULT_CONFIG_PATH = r"C:\ITXR_Validation\POWER_SUPPLIES"

# ============================================================================
# Main GUI Application
# ============================================================================

class FPGATestSuiteGUI:
    """Main application window"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("FPGA Test Automation Suite v3")
        self.root.geometry("950x750")
        self.root.minsize(850, 650)
        
        # Programmer instance
        self.programmer = None
        
        # State variables
        self.config_file = tk.StringVar()
        self.sof_file = tk.StringVar()
        self.i2c_addr = tk.StringVar(value="0x14")
        
        self._create_widgets()
        self._setup_styles()
    
    def _setup_styles(self):
        """Configure ttk styles"""
        style = ttk.Style()
        style.configure('Success.TLabel', foreground='#00AA00', font=('Segoe UI', 10, 'bold'))
        style.configure('Error.TLabel', foreground='#CC0000', font=('Segoe UI', 10, 'bold'))
        style.configure('Working.TLabel', foreground='#CC8800', font=('Segoe UI', 10))
        style.configure('Header.TLabel', font=('Segoe UI', 12, 'bold'))
        style.configure('Status.TLabel', font=('Consolas', 10))
        style.configure('Big.TButton', font=('Segoe UI', 11, 'bold'), padding=10)
    
    def _create_widgets(self):
        """Create all GUI widgets"""
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_frame = ttk.Frame(main)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(title_frame, text="FPGA Test Automation Suite", 
                 font=('Segoe UI', 18, 'bold')).pack(side=tk.LEFT)
        
        # Notebook for stages
        notebook = ttk.Notebook(main)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Tab 1: Power Supply Programming
        self._create_power_tab(notebook)
        
        # Tab 2: QSPI Programming
        self._create_qspi_tab(notebook)
        
        # Log output
        log_frame = ttk.LabelFrame(main, text="Log Output", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, 
                                                   font=('Consolas', 9),
                                                   bg='#1e1e1e', fg='#d4d4d4',
                                                   insertbackground='white')
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Configure log tags
        self.log_text.tag_configure('success', foreground='#4ec9b0')
        self.log_text.tag_configure('error', foreground='#f14c4c')
        self.log_text.tag_configure('info', foreground='#569cd6')
        self.log_text.tag_configure('step', foreground='#dcdcaa')
    
    def _create_power_tab(self, notebook):
        """Create Power Supply Programming tab"""
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="⚡ Power Supply Programming")
        
        # ==================== Connection Section ====================
        conn_frame = ttk.LabelFrame(tab, text="Step 1: Connect to SiC450", padding=10)
        conn_frame.pack(fill=tk.X, pady=5)
        
        row1 = ttk.Frame(conn_frame)
        row1.pack(fill=tk.X)
        
        ttk.Label(row1, text="I2C Address:").pack(side=tk.LEFT, padx=(0, 5))
        addr_combo = ttk.Combobox(row1, textvariable=self.i2c_addr, width=8,
                                   values=["0x14", "0x15", "0x1E"])
        addr_combo.pack(side=tk.LEFT, padx=(0, 15))
        
        self.btn_connect = ttk.Button(row1, text="🔌 Connect", command=self._connect)
        self.btn_connect.pack(side=tk.LEFT, padx=5)
        
        self.btn_disconnect = ttk.Button(row1, text="Disconnect", command=self._disconnect)
        self.btn_disconnect.pack(side=tk.LEFT, padx=5)
        
        self.btn_refresh = ttk.Button(row1, text="🔄 Refresh", command=self._refresh_status)
        self.btn_refresh.pack(side=tk.LEFT, padx=5)
        
        self.lbl_conn_status = ttk.Label(conn_frame, text="Not connected")
        self.lbl_conn_status.pack(anchor=tk.W, pady=(5, 0))
        
        # Status display
        status_frame = ttk.LabelFrame(conn_frame, text="Live Status", padding=5)
        status_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Grid layout for status
        labels = [
            ("Vin:", "lbl_vin"), ("Vout:", "lbl_vout"), ("Iout:", "lbl_iout"),
            ("Temp:", "lbl_temp"), ("Power:", "lbl_pout"), ("Output:", "lbl_output")
        ]
        for i, (text, attr) in enumerate(labels):
            row, col = divmod(i, 3)
            ttk.Label(status_frame, text=text).grid(row=row, column=col*2, sticky=tk.E, padx=(10, 2))
            lbl = ttk.Label(status_frame, text="--", style='Status.TLabel', width=12)
            lbl.grid(row=row, column=col*2+1, sticky=tk.W, padx=(0, 10), pady=2)
            setattr(self, attr, lbl)
        
        # ==================== Config File Section ====================
        config_frame = ttk.LabelFrame(tab, text="Step 2: Load Configuration File (.sicConfig)", padding=10)
        config_frame.pack(fill=tk.X, pady=5)
        
        file_row = ttk.Frame(config_frame)
        file_row.pack(fill=tk.X)
        
        ttk.Entry(file_row, textvariable=self.config_file, width=70).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(file_row, text="📂 Browse...", command=self._browse_config).pack(side=tk.LEFT)
        
        self.lbl_config_status = ttk.Label(config_frame, text="No file selected")
        self.lbl_config_status.pack(anchor=tk.W, pady=(5, 0))
        
        # ==================== Programming Section ====================
        prog_frame = ttk.LabelFrame(tab, text="Step 3: Program & Store", padding=10)
        prog_frame.pack(fill=tk.X, pady=5)
        
        btn_row = ttk.Frame(prog_frame)
        btn_row.pack(fill=tk.X, pady=5)
        
        # Individual step buttons
        self.btn_load_config = ttk.Button(btn_row, text="1. Load Config", 
                                          command=self._load_config)
        self.btn_load_config.pack(side=tk.LEFT, padx=5)
        
        self.btn_clear_faults = ttk.Button(btn_row, text="2. Clear Faults", 
                                           command=self._clear_faults)
        self.btn_clear_faults.pack(side=tk.LEFT, padx=5)
        
        self.btn_store_user = ttk.Button(btn_row, text="3. Store User All", 
                                         command=self._store_user_all)
        self.btn_store_user.pack(side=tk.LEFT, padx=5)
        
        # Separator
        ttk.Separator(prog_frame, orient='horizontal').pack(fill=tk.X, pady=10)
        
        # Run all button
        self.btn_run_all = ttk.Button(prog_frame, text="▶ Run Full Programming Sequence",
                                      style='Big.TButton', command=self._run_full_sequence)
        self.btn_run_all.pack(pady=5)
        
        # Progress
        self.progress_frame = ttk.Frame(prog_frame)
        self.progress_frame.pack(fill=tk.X, pady=5)
        
        self.progress = ttk.Progressbar(self.progress_frame, mode='determinate', length=400)
        self.progress.pack(side=tk.LEFT, padx=5)
        
        self.lbl_progress = ttk.Label(self.progress_frame, text="")
        self.lbl_progress.pack(side=tk.LEFT, padx=10)
        
        # Result display
        self.lbl_result = ttk.Label(prog_frame, text="", font=('Segoe UI', 11))
        self.lbl_result.pack(pady=5)
    
    def _create_qspi_tab(self, notebook):
        """Create QSPI Programming tab"""
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="💾 QSPI Programming")
        
        # Quartus section
        quartus_frame = ttk.LabelFrame(tab, text="Quartus Prime Detection", padding=10)
        quartus_frame.pack(fill=tk.X, pady=5)
        
        btn_row = ttk.Frame(quartus_frame)
        btn_row.pack(fill=tk.X)
        
        ttk.Button(btn_row, text="Detect Quartus", command=self._detect_quartus).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_row, text="Detect JTAG", command=self._detect_jtag).pack(side=tk.LEFT, padx=5)
        
        self.lbl_quartus = ttk.Label(quartus_frame, text="Not checked")
        self.lbl_quartus.pack(anchor=tk.W, pady=(5, 0))
        
        self.lbl_jtag = ttk.Label(quartus_frame, text="JTAG: Not checked")
        self.lbl_jtag.pack(anchor=tk.W)
        
        # File selection
        file_frame = ttk.LabelFrame(tab, text="FPGA Programming File", padding=10)
        file_frame.pack(fill=tk.X, pady=5)
        
        file_row = ttk.Frame(file_frame)
        file_row.pack(fill=tk.X)
        
        ttk.Entry(file_row, textvariable=self.sof_file, width=70).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ttk.Button(file_row, text="📂 Browse...", command=self._browse_sof).pack(side=tk.LEFT)
        
        # Program button
        prog_frame = ttk.LabelFrame(tab, text="Programming", padding=10)
        prog_frame.pack(fill=tk.X, pady=5)
        
        self.btn_program = ttk.Button(prog_frame, text="▶ Program FPGA", 
                                      style='Big.TButton', command=self._program_fpga)
        self.btn_program.pack(pady=5)
        
        self.lbl_prog_result = ttk.Label(prog_frame, text="")
        self.lbl_prog_result.pack(pady=5)
    
    # ========================================================================
    # Power Supply Methods
    # ========================================================================
    
    def _get_i2c_addr(self) -> int:
        """Parse I2C address from string"""
        addr_str = self.i2c_addr.get()
        if addr_str.startswith('0x'):
            return int(addr_str, 16)
        return int(addr_str)
    
    def _connect(self):
        """Connect to power supply"""
        self.log("Connecting to Vishay SiC450...", 'info')
        
        addr = self._get_i2c_addr()
        self.programmer = VishayProgrammer(addr)
        self.programmer.set_log_callback(self.log)
        
        def do_connect():
            success, msg = self.programmer.detect_device()
            self.root.after(0, lambda: self._on_connect_result(success, msg))
        
        threading.Thread(target=do_connect, daemon=True).start()
    
    def _on_connect_result(self, success, msg):
        """Handle connection result"""
        if success:
            self.lbl_conn_status.config(text=f"✓ {msg}", style='Success.TLabel')
            self.log(f"✓ {msg}", 'success')
            self._refresh_status()
        else:
            self.lbl_conn_status.config(text=f"✗ {msg}", style='Error.TLabel')
            self.log(f"✗ {msg}", 'error')
    
    def _disconnect(self):
        """Disconnect from power supply"""
        if self.programmer:
            self.programmer.disconnect()
            self.programmer = None
        self.lbl_conn_status.config(text="Disconnected", style='')
        self._clear_status_display()
        self.log("Disconnected", 'info')
    
    def _clear_status_display(self):
        """Clear status display"""
        for attr in ['lbl_vin', 'lbl_vout', 'lbl_iout', 'lbl_temp', 'lbl_pout', 'lbl_output']:
            getattr(self, attr).config(text="--")
    
    def _refresh_status(self):
        """Refresh power supply status"""
        if not self.programmer or not self.programmer.is_connected():
            self.log("Not connected", 'error')
            return
        
        def do_refresh():
            info = self.programmer.get_device_info()
            self.root.after(0, lambda: self._update_status_display(info))
        
        threading.Thread(target=do_refresh, daemon=True).start()
    
    def _update_status_display(self, info):
        """Update status display with new data"""
        if not info:
            return
        
        status = info.get('status', {})
        
        vin = status.get('vin')
        self.lbl_vin.config(text=f"{vin:.2f}V" if vin else "--")
        
        vout = status.get('voltage')
        self.lbl_vout.config(text=f"{vout:.4f}V" if vout else "--")
        
        iout = status.get('current')
        self.lbl_iout.config(text=f"{iout:.3f}A" if iout else "--")
        
        temp = status.get('temperature')
        self.lbl_temp.config(text=f"{temp}°C" if temp else "--")
        
        pout = status.get('power')
        self.lbl_pout.config(text=f"{pout:.2f}W" if pout else "--")
        
        on = status.get('output_on')
        self.lbl_output.config(text="ON ✓" if on else "OFF")
    
    def _browse_config(self):
        """Browse for .sicConfig file"""
        initial_dir = DEFAULT_CONFIG_PATH if os.path.exists(DEFAULT_CONFIG_PATH) else "."
        filename = filedialog.askopenfilename(
            title="Select SiC450 Configuration File",
            initialdir=initial_dir,
            filetypes=[
                ("SiC Config Files", "*.sicConfig"),
                ("All Files", "*.*")
            ]
        )
        if filename:
            self.config_file.set(filename)
            self.lbl_config_status.config(text=f"Selected: {os.path.basename(filename)}")
    
    def _load_config(self):
        """Load configuration file"""
        if not self.programmer or not self.programmer.is_connected():
            messagebox.showerror("Error", "Please connect to power supply first")
            return
        
        config_path = self.config_file.get()
        if not config_path:
            messagebox.showerror("Error", "Please select a .sicConfig file")
            return
        
        self.log(f"Loading: {os.path.basename(config_path)}", 'step')
        success, msg = self.programmer.load_config_file(config_path)
        
        if success:
            self.lbl_config_status.config(text=f"✓ {msg}", style='Success.TLabel')
            self.log(f"✓ {msg}", 'success')
        else:
            self.lbl_config_status.config(text=f"✗ {msg}", style='Error.TLabel')
            self.log(f"✗ {msg}", 'error')
    
    def _clear_faults(self):
        """Clear faults"""
        if not self.programmer or not self.programmer.is_connected():
            messagebox.showerror("Error", "Please connect to power supply first")
            return
        
        self.log("Clearing faults...", 'step')
        success, msg = self.programmer.clear_faults()
        
        if success:
            self.log(f"✓ {msg}", 'success')
        else:
            self.log(f"✗ {msg}", 'error')
    
    def _store_user_all(self):
        """Store to user memory"""
        if not self.programmer or not self.programmer.is_connected():
            messagebox.showerror("Error", "Please connect to power supply first")
            return
        
        self.log("Storing to user memory...", 'step')
        
        def do_store():
            success, msg = self.programmer.store_user_all()
            self.root.after(0, lambda: self._on_store_result(success, msg))
        
        threading.Thread(target=do_store, daemon=True).start()
    
    def _on_store_result(self, success, msg):
        """Handle store result"""
        if success:
            self.log(f"✓ {msg}", 'success')
            messagebox.showinfo("Success", msg)
        else:
            self.log(f"✗ {msg}", 'error')
            messagebox.showerror("Error", msg)
    
    def _run_full_sequence(self):
        """Run the full programming sequence"""
        if not self.programmer or not self.programmer.is_connected():
            messagebox.showerror("Error", "Please connect to power supply first")
            return
        
        config_path = self.config_file.get()
        if not config_path:
            messagebox.showerror("Error", "Please select a .sicConfig file")
            return
        
        self.btn_run_all.config(state='disabled')
        self.progress['value'] = 0
        self.lbl_result.config(text="")
        
        def progress_callback(current, total, step_name):
            pct = (current / total) * 100
            self.root.after(0, lambda: self._update_progress(pct, step_name))
        
        def do_sequence():
            success, msg = self.programmer.run_full_programming_sequence(
                config_path, progress_callback
            )
            self.root.after(0, lambda: self._on_sequence_complete(success, msg))
        
        threading.Thread(target=do_sequence, daemon=True).start()
    
    def _update_progress(self, pct, step_name):
        """Update progress bar"""
        self.progress['value'] = pct
        self.lbl_progress.config(text=step_name)
    
    def _on_sequence_complete(self, success, msg):
        """Handle sequence completion"""
        self.btn_run_all.config(state='normal')
        self.progress['value'] = 100
        
        if success:
            self.lbl_result.config(text="✓ " + msg, style='Success.TLabel')
            self.lbl_progress.config(text="Done!")
            self.log(f"\n{'='*50}\n✓ {msg}\n{'='*50}", 'success')
            messagebox.showinfo("Success", msg)
        else:
            self.lbl_result.config(text="✗ " + msg, style='Error.TLabel')
            self.log(f"\n✗ {msg}", 'error')
            messagebox.showerror("Failed", msg)
        
        self._refresh_status()
    
    # ========================================================================
    # QSPI Methods
    # ========================================================================
    
    def _detect_quartus(self):
        """Detect Quartus installation"""
        pgm_path = os.path.join(QUARTUS_PATH, "quartus_pgm.exe")
        if os.path.exists(pgm_path):
            self.lbl_quartus.config(text="✓ Quartus Prime found", style='Success.TLabel')
            self.log("Quartus Prime detected", 'success')
        else:
            self.lbl_quartus.config(text="✗ Quartus not found", style='Error.TLabel')
            self.log(f"Quartus not found at {QUARTUS_PATH}", 'error')
    
    def _detect_jtag(self):
        """Detect JTAG cable"""
        self.log("Detecting JTAG hardware...", 'info')
        
        def do_detect():
            try:
                result = subprocess.run(
                    [os.path.join(QUARTUS_PATH, "jtagconfig.exe")],
                    capture_output=True, text=True, timeout=30
                )
                output = result.stdout + result.stderr
                self.root.after(0, lambda: self._on_jtag_result(output))
            except Exception as e:
                self.root.after(0, lambda: self._on_jtag_result(f"Error: {e}"))
        
        threading.Thread(target=do_detect, daemon=True).start()
    
    def _on_jtag_result(self, output):
        """Handle JTAG detection result"""
        self.log(output, 'info')
        
        if 'USB' in output and ')' in output:
            self.lbl_jtag.config(text="✓ JTAG cable detected", style='Success.TLabel')
        else:
            self.lbl_jtag.config(text="✗ No JTAG cable found", style='Error.TLabel')
    
    def _browse_sof(self):
        """Browse for SOF/JIC file"""
        filename = filedialog.askopenfilename(
            title="Select FPGA Programming File",
            filetypes=[
                ("FPGA Files", "*.sof;*.jic;*.pof"),
                ("SOF Files", "*.sof"),
                ("JIC Files", "*.jic"),
                ("All Files", "*.*")
            ]
        )
        if filename:
            self.sof_file.set(filename)
    
    def _program_fpga(self):
        """Program FPGA"""
        sof = self.sof_file.get()
        if not sof:
            messagebox.showerror("Error", "Please select a programming file")
            return
        
        self.log(f"Programming FPGA with: {os.path.basename(sof)}", 'step')
        self.btn_program.config(state='disabled')
        self.lbl_prog_result.config(text="Programming...", style='Working.TLabel')
        
        def do_program():
            try:
                cmd = [
                    os.path.join(QUARTUS_PATH, "quartus_pgm.exe"),
                    "-m", "JTAG", "-o", f"P;{sof}"
                ]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                output = result.stdout + result.stderr
                success = result.returncode == 0
                self.root.after(0, lambda: self._on_program_result(success, output))
            except Exception as e:
                self.root.after(0, lambda: self._on_program_result(False, str(e)))
        
        threading.Thread(target=do_program, daemon=True).start()
    
    def _on_program_result(self, success, output):
        """Handle programming result"""
        self.btn_program.config(state='normal')
        self.log(output, 'info')
        
        if success:
            self.lbl_prog_result.config(text="✓ Programming successful", style='Success.TLabel')
            messagebox.showinfo("Success", "FPGA programmed successfully")
        else:
            self.lbl_prog_result.config(text="✗ Programming failed", style='Error.TLabel')
            messagebox.showerror("Error", "Programming failed. Check log for details.")
    
    # ========================================================================
    # Utility Methods
    # ========================================================================
    
    def log(self, message: str, tag: str = None):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        
        def do_log():
            self.log_text.insert(tk.END, f"[{timestamp}] ", 'info')
            self.log_text.insert(tk.END, f"{message}\n", tag)
            self.log_text.see(tk.END)
        
        if threading.current_thread() is threading.main_thread():
            do_log()
        else:
            self.root.after(0, do_log)
    
    def run(self):
        """Start the application"""
        self.log("FPGA Test Automation Suite v3 started", 'info')
        self.log(f"Default config path: {DEFAULT_CONFIG_PATH}", 'info')
        self.root.mainloop()


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    app = FPGATestSuiteGUI()
    app.run()
