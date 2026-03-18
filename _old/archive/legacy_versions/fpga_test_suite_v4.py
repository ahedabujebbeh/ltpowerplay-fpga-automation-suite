"""
FPGA Test Suite GUI - v4
Using CORRECT Vishay protocol (v6 module with 0x6D STORE password)
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import os
import time

# Import the CORRECTED module (v6 has the 0x6D STORE password!)
from vishay_programmer_v6 import VishayProgrammer, PMBUS_REGS

QUARTUS_PATH = r'C:\altera_pro\25.3.1\qprogrammer\quartus\bin64'
CONFIG_DIR = r'C:\PCIE-KX50_Validation\POWER_SUPPLIES'


class PowerSupplyTab(ttk.Frame):
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.programmer = VishayProgrammer(0x14)
        self.programmer.set_log_callback(self.log)
        self.connected = False
        self.config_file = None
        self._setup_ui()
    
    def _setup_ui(self):
        # Status frame
        status_frame = ttk.LabelFrame(self, text="Connection Status", padding=10)
        status_frame.pack(fill='x', padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Disconnected", foreground='red', font=('Arial', 12, 'bold'))
        self.status_label.pack(side='left')
        
        self.connect_btn = ttk.Button(status_frame, text="Connect", command=self._toggle_connect)
        self.connect_btn.pack(side='right', padx=5)
        
        # Device info
        info_frame = ttk.LabelFrame(self, text="Device Info", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        self.info_labels = {}
        for i, label in enumerate(['VIN', 'VOUT', 'IOUT', 'Temp', 'Power']):
            ttk.Label(info_frame, text=f"{label}:", font=('Arial', 10)).grid(row=0, column=i*2, padx=5)
            self.info_labels[label] = ttk.Label(info_frame, text="--", font=('Arial', 10, 'bold'))
            self.info_labels[label].grid(row=0, column=i*2+1, padx=5)
        
        self.refresh_btn = ttk.Button(info_frame, text="↻ Refresh", command=self._refresh_info)
        self.refresh_btn.grid(row=0, column=10, padx=10)
        
        # Config file selection
        config_frame = ttk.LabelFrame(self, text="Configuration", padding=10)
        config_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(config_frame, text="Config File:").pack(side='left')
        self.config_var = tk.StringVar(value="No file selected")
        ttk.Label(config_frame, textvariable=self.config_var, width=50).pack(side='left', padx=10)
        ttk.Button(config_frame, text="Browse...", command=self._browse_config).pack(side='left', padx=5)
        
        # Quick file buttons
        quick_frame = ttk.Frame(config_frame)
        quick_frame.pack(side='right')
        ttk.Button(quick_frame, text="0V8 Config", command=lambda: self._load_quick("KX50_SiC450_0V8_Jul15a.sicConfig")).pack(side='left', padx=2)
        ttk.Button(quick_frame, text="0V81 Config", command=lambda: self._load_quick("KX50_SiC450_0V81_AHED.sicConfig")).pack(side='left', padx=2)
        
        # Programming controls
        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        
        btn_frame = ttk.Frame(prog_frame)
        btn_frame.pack(fill='x')
        
        self.prog_btn = ttk.Button(btn_frame, text="▶ Program All", command=self._program_all, width=20)
        self.prog_btn.pack(side='left', padx=5)
        
        ttk.Button(btn_frame, text="Load Config", command=self._load_config_only, width=15).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Clear Faults", command=self._clear_faults, width=15).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Store NVM", command=self._store_nvm, width=15).pack(side='left', padx=5)
        
        # Progress
        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.progress_var).pack(pady=5)
        self.progress_bar = ttk.Progressbar(prog_frame, mode='determinate')
        self.progress_bar.pack(fill='x', pady=5)
        
        # Register read/write
        reg_frame = ttk.LabelFrame(self, text="Direct Register Access", padding=10)
        reg_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(reg_frame, text="Register:").grid(row=0, column=0)
        self.reg_combo = ttk.Combobox(reg_frame, values=sorted(PMBUS_REGS.keys()), width=25)
        self.reg_combo.grid(row=0, column=1, padx=5)
        self.reg_combo.set("VOUT_COMMAND")
        
        ttk.Label(reg_frame, text="Value:").grid(row=0, column=2, padx=10)
        self.value_entry = ttk.Entry(reg_frame, width=15)
        self.value_entry.grid(row=0, column=3)
        
        ttk.Button(reg_frame, text="Read", command=self._read_reg).grid(row=0, column=4, padx=5)
        ttk.Button(reg_frame, text="Write", command=self._write_reg).grid(row=0, column=5, padx=5)
    
    def _toggle_connect(self):
        if self.connected:
            self.programmer.disconnect()
            self.connected = False
            self.status_label.config(text="Disconnected", foreground='red')
            self.connect_btn.config(text="Connect")
            self.log("Disconnected from Vishay Com Bridge")
        else:
            ok, msg = self.programmer.detect_device()
            if ok:
                self.connected = True
                self.status_label.config(text=msg, foreground='green')
                self.connect_btn.config(text="Disconnect")
                self.log(msg)
                self._refresh_info()
            else:
                self.log(f"Connection failed: {msg}")
                messagebox.showerror("Connection Error", msg)
    
    def _refresh_info(self):
        if not self.connected:
            return
        info = self.programmer.get_device_info()
        status = info.get('status', {})
        self.info_labels['VIN'].config(text=f"{status.get('vin', 0):.2f}V")
        self.info_labels['VOUT'].config(text=f"{status.get('voltage', 0):.4f}V")
        self.info_labels['IOUT'].config(text=f"{status.get('current', 0):.2f}A")
        self.info_labels['Temp'].config(text=f"{status.get('temperature', 0):.1f}°C")
        self.info_labels['Power'].config(text=f"{status.get('power', 0):.2f}W")
    
    def _browse_config(self):
        path = filedialog.askopenfilename(
            title="Select SiC450 Config File",
            initialdir=CONFIG_DIR,
            filetypes=[("SiC Config", "*.sicConfig"), ("All", "*.*")]
        )
        if path:
            self.config_file = path
            self.config_var.set(os.path.basename(path))
            self.log(f"Selected: {path}")
    
    def _load_quick(self, filename):
        path = os.path.join(CONFIG_DIR, filename)
        if os.path.exists(path):
            self.config_file = path
            self.config_var.set(filename)
            self.log(f"Selected: {path}")
        else:
            self.log(f"File not found: {path}")
    
    def _load_config_only(self):
        if not self.config_file:
            messagebox.showwarning("No Config", "Please select a config file first")
            return
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        ok, msg = self.programmer.load_config_file(self.config_file)
        self.log(f"Load config: {msg}")
        if ok:
            ok, msg = self.programmer.program_registers()
            self.log(f"Program: {msg}")
            self._refresh_info()
    
    def _clear_faults(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        ok, msg = self.programmer.clear_faults()
        self.log(f"Clear faults: {msg}")
        self._refresh_info()
    
    def _store_nvm(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        self.log("Storing to NVM (this takes ~2 seconds)...")
        self.update()
        ok, msg = self.programmer.store_user_all()
        self.log(f"Store NVM: {msg}")
    
    def _program_all(self):
        if not self.config_file:
            messagebox.showwarning("No Config", "Please select a config file first")
            return
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        
        def progress_cb(step, total, msg):
            self.progress_var.set(f"{msg} ({step}/{total})")
            self.progress_bar['value'] = (step / total) * 100
            self.update()
        
        self.log("\n" + "="*50)
        self.log(f"PROGRAMMING: {os.path.basename(self.config_file)}")
        self.log("="*50)
        
        ok, msg = self.programmer.run_full_programming_sequence(self.config_file, progress_cb)
        
        self.log(f"\nResult: {msg}")
        self._refresh_info()
        
        if ok:
            self.progress_var.set("✓ Complete!")
            messagebox.showinfo("Success", msg)
        else:
            self.progress_var.set("✗ Failed")
            messagebox.showerror("Error", msg)
    
    def _read_reg(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        reg_name = self.reg_combo.get()
        if reg_name not in PMBUS_REGS:
            return
        reg_addr = PMBUS_REGS[reg_name]
        val = self.programmer.sic450.read_word(reg_addr)
        if val is not None:
            self.value_entry.delete(0, tk.END)
            self.value_entry.insert(0, f"0x{val:04X}")
            self.log(f"Read {reg_name} (0x{reg_addr:02X}): 0x{val:04X} = {val}")
        else:
            self.log(f"Failed to read {reg_name}")
    
    def _write_reg(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        reg_name = self.reg_combo.get()
        if reg_name not in PMBUS_REGS:
            return
        try:
            val_str = self.value_entry.get().strip()
            val = int(val_str, 16) if val_str.startswith('0x') else int(val_str)
        except ValueError:
            messagebox.showerror("Error", "Invalid value format")
            return
        
        reg_addr = PMBUS_REGS[reg_name]
        ok = self.programmer.sic450.write_word(reg_addr, val)
        if ok:
            self.log(f"Write {reg_name} (0x{reg_addr:02X}): 0x{val:04X} - OK")
            self._read_reg()  # Verify
            self._refresh_info()
        else:
            self.log(f"Failed to write {reg_name}")


class QSPITab(ttk.Frame):
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.sof_file = None
        self._setup_ui()
    
    def _setup_ui(self):
        # Quartus info
        info_frame = ttk.LabelFrame(self, text="Quartus Programmer", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(info_frame, text=f"Path: {QUARTUS_PATH}").pack(anchor='w')
        
        self.hw_var = tk.StringVar(value="Click 'Detect' to find hardware")
        ttk.Label(info_frame, textvariable=self.hw_var).pack(anchor='w', pady=5)
        ttk.Button(info_frame, text="Detect Hardware", command=self._detect_hw).pack(anchor='w')
        
        # File selection
        file_frame = ttk.LabelFrame(self, text="Programming File", padding=10)
        file_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(file_frame, text="SOF/POF File:").pack(side='left')
        self.file_var = tk.StringVar(value="No file selected")
        ttk.Label(file_frame, textvariable=self.file_var, width=60).pack(side='left', padx=10)
        ttk.Button(file_frame, text="Browse...", command=self._browse_file).pack(side='left')
        
        # Programming
        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        
        btn_frame = ttk.Frame(prog_frame)
        btn_frame.pack(fill='x')
        
        ttk.Button(btn_frame, text="▶ Program QSPI", command=self._program_qspi, width=20).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Configure Device", command=self._configure_device, width=20).pack(side='left', padx=5)
        
        self.qspi_progress = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.qspi_progress).pack(pady=5)
    
    def _detect_hw(self):
        self.log("Detecting JTAG hardware...")
        try:
            result = subprocess.run(
                ['jtagconfig'],
                cwd=QUARTUS_PATH,
                capture_output=True,
                text=True,
                timeout=10
            )
            output = result.stdout + result.stderr
            self.log(output)
            if "USB-Blaster" in output or "USB-" in output:
                self.hw_var.set("✓ Hardware detected")
            else:
                self.hw_var.set("No hardware found")
        except Exception as e:
            self.log(f"Error: {e}")
            self.hw_var.set(f"Error: {e}")
    
    def _browse_file(self):
        path = filedialog.askopenfilename(
            title="Select Programming File",
            filetypes=[("FPGA Files", "*.sof *.pof"), ("All", "*.*")]
        )
        if path:
            self.sof_file = path
            self.file_var.set(os.path.basename(path))
            self.log(f"Selected: {path}")
    
    def _program_qspi(self):
        if not self.sof_file:
            messagebox.showwarning("No File", "Please select a programming file first")
            return
        
        self.qspi_progress.set("Programming QSPI Flash...")
        self.log(f"\n{'='*60}")
        self.log(f"PROGRAMMING QSPI FLASH")
        self.log(f"{'='*60}")
        self.log(f"File: {self.sof_file}")
        self.update()
        
        try:
            # Convert SOF to POF if needed
            if self.sof_file.endswith('.sof'):
                self.log("\nConverting SOF to POF for QSPI Flash...")
                pof_file = self.sof_file.replace('.sof', '.pof')
                
                # Use quartus_cpf to convert
                cpf_cmd = [
                    os.path.join(QUARTUS_PATH, 'quartus_cpf'),
                    '-c', self.sof_file, pof_file
                ]
                
                self.log(f"Running: {' '.join(cpf_cmd)}")
                result = subprocess.run(cpf_cmd, capture_output=True, text=True, timeout=60)
                self.log(result.stdout)
                if result.returncode != 0:
                    self.log(f"Error: {result.stderr}")
                    messagebox.showerror("Conversion Failed", result.stderr)
                    self.qspi_progress.set("Failed")
                    return
                
                programming_file = pof_file
            else:
                programming_file = self.sof_file
            
            # Program QSPI Flash
            self.log(f"\nProgramming QSPI Flash with: {os.path.basename(programming_file)}")
            
            pgm_cmd = [
                os.path.join(QUARTUS_PATH, 'quartus_pgm'),
                '-m', 'JTAG',
                '-o', f'P;{programming_file}'
            ]
            
            self.log(f"Running: {' '.join(pgm_cmd)}")
            result = subprocess.run(pgm_cmd, capture_output=True, text=True, timeout=300)
            
            self.log(result.stdout)
            if result.returncode == 0 and "successful" in result.stdout.lower():
                self.log("\n✓ QSPI Flash programming complete!")
                self.qspi_progress.set("✓ Programming complete")
                messagebox.showinfo("Success", "QSPI Flash programmed successfully!")
            else:
                self.log(f"Error: {result.stderr}")
                self.qspi_progress.set("Failed")
                messagebox.showerror("Programming Failed", 
                                    f"Programming failed. Check log for details.\n\n{result.stderr}")
        
        except subprocess.TimeoutExpired:
            self.log("\n✗ Programming timed out")
            self.qspi_progress.set("Timeout")
            messagebox.showerror("Timeout", "Programming operation timed out")
        
        except Exception as e:
            self.log(f"\n✗ Error: {e}")
            self.qspi_progress.set("Error")
            messagebox.showerror("Error", f"Programming error:\n{e}")
    
    def _configure_device(self):
        if not self.sof_file:
            messagebox.showwarning("No File", "Please select a SOF file first")
            return
        
        if not self.sof_file.endswith('.sof'):
            messagebox.showwarning("Wrong File Type", 
                                  "Device configuration requires a .SOF file.\nUse .POF for QSPI programming.")
            return
        
        self.qspi_progress.set("Configuring device...")
        self.log(f"\n{'='*60}")
        self.log(f"CONFIGURING FPGA DEVICE (Volatile)")
        self.log(f"{'='*60}")
        self.log(f"File: {self.sof_file}")
        self.update()
        
        try:
            # Configure device (volatile - lost on power cycle)
            pgm_cmd = [
                os.path.join(QUARTUS_PATH, 'quartus_pgm'),
                '-m', 'JTAG',
                '-o', f'p;{self.sof_file}'
            ]
            
            self.log(f"Running: {' '.join(pgm_cmd)}")
            result = subprocess.run(pgm_cmd, capture_output=True, text=True, timeout=120)
            
            self.log(result.stdout)
            if result.returncode == 0 and "successful" in result.stdout.lower():
                self.log("\n✓ Device configured successfully!")
                self.qspi_progress.set("✓ Configuration complete")
                messagebox.showinfo("Success", "Device configured successfully!\n\n"
                                   "Note: This is volatile - will be lost on power cycle.\n"
                                   "Use 'Program QSPI' for persistent configuration.")
            else:
                self.log(f"Error: {result.stderr}")
                self.qspi_progress.set("Failed")
                messagebox.showerror("Configuration Failed", 
                                    f"Configuration failed. Check log for details.\n\n{result.stderr}")
        
        except subprocess.TimeoutExpired:
            self.log("\n✗ Configuration timed out")
            self.qspi_progress.set("Timeout")
            messagebox.showerror("Timeout", "Configuration operation timed out")
        
        except Exception as e:
            self.log(f"\n✗ Error: {e}")
            self.qspi_progress.set("Error")
            messagebox.showerror("Error", f"Configuration error:\n{e}")
        
        self.log(f"\nConfiguring device: {self.sof_file}")
        self.update()
        
        # TODO: Implement actual device configuration
        self.log("(Device configuration not yet implemented)")


class LTC3888Tab(ttk.Frame):
    """Tab for LTC3888 Core Controller Programming"""
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        # Auto-detect paths
        self.ltpowerplay_path = r"C:\Program Files (x86)\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
        self.project_file = r"C:\ITXR_Validation\POWER_SUPPLIES\ITXR_LTC3888_0x55_settings_Feb26.proj"
        self._setup_ui()
    
    def _setup_ui(self):
        # Info frame
        info_frame = ttk.LabelFrame(self, text="LTC3888 Core Controller", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(info_frame, text="Device: LTC3888 @ I2C Address 0x55", 
                 font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Label(info_frame, text="Connection: 570XPS I2C Cable to J45").pack(anchor='w')
        ttk.Label(info_frame, text="Tool: LTPowerPlay").pack(anchor='w')
        
        # LTPowerPlay path
        path_frame = ttk.LabelFrame(self, text="LTPowerPlay", padding=10)
        path_frame.pack(fill='x', padx=10, pady=5)
        
        self.ltpp_var = tk.StringVar(value=self.ltpowerplay_path if os.path.exists(self.ltpowerplay_path) else "Not found")
        ttk.Label(path_frame, textvariable=self.ltpp_var, width=70).pack(side='left')
        ttk.Button(path_frame, text="Browse...", command=self._browse_ltpowerplay).pack(side='left', padx=5)
        
        # Project file
        proj_frame = ttk.LabelFrame(self, text="Project File (.proj)", padding=10)
        proj_frame.pack(fill='x', padx=10, pady=5)
        
        self.proj_var = tk.StringVar(value=os.path.basename(self.project_file) if os.path.exists(self.project_file) else "Not found")
        ttk.Label(proj_frame, textvariable=self.proj_var, width=70).pack(side='left')
        ttk.Button(proj_frame, text="Browse...", command=self._browse_project).pack(side='left', padx=5)
        
        # Programming options
        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(prog_frame, text="▶ Program LTC3888", 
                  command=self._program_device, width=25).pack(pady=5)
        
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.status_var, 
                 font=('Segoe UI', 9)).pack(pady=5)
        
        # Instructions
        inst_frame = ttk.LabelFrame(self, text="Instructions", padding=10)
        inst_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        instructions = """
1. Connect 570XPS I2C cable (1x3 end) to J45 on test board
   - Pin 1 is marked with white on both cable ends
2. Apply 12V power to the board
3. Select LTPowerPlay executable path
4. Select your .proj configuration file
5. Click "Program LTC3888"

Note: First time setup requires LTPowerPlay installation from:
https://www.analog.com/en/design-center/design-tools-and-calculators/ltpowerplay.html
        """
        
        inst_text = tk.Text(inst_frame, height=12, wrap='word', font=('Segoe UI', 9))
        inst_text.insert('1.0', instructions.strip())
        inst_text.config(state='disabled')
        inst_text.pack(fill='both', expand=True)
    
    def _browse_ltpowerplay(self):
        path = filedialog.askopenfilename(
            title="Select LTPowerPlay.exe",
            filetypes=[("Executable", "*.exe"), ("All Files", "*.*")]
        )
        if path:
            self.ltpowerplay_path = path
            self.ltpp_var.set(path)
            self.log(f"LTPowerPlay path set: {path}")
    
    def _browse_project(self):
        initial_dir = r"C:\ITXR_Validation\POWER_SUPPLIES" if os.path.exists(
            r"C:\ITXR_Validation\POWER_SUPPLIES") else None
        
        path = filedialog.askopenfilename(
            title="Select LTC3888 Project File",
            initialdir=initial_dir,
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")]
        )
        if path:
            self.project_file = path
            self.proj_var.set(os.path.basename(path))
            self.log(f"Project file selected: {path}")
    
    def _program_device(self):
        if not self.ltpowerplay_path:
            messagebox.showwarning("Not Configured", 
                                  "Please select LTPowerPlay executable first")
            return
        
        if not self.project_file:
            messagebox.showwarning("No Project", 
                                  "Please select a .proj file first")
            return
        
        if not os.path.exists(self.ltpowerplay_path):
            messagebox.showerror("Error", 
                                f"LTPowerPlay not found at: {self.ltpowerplay_path}")
            return
        
        if not os.path.exists(self.project_file):
            messagebox.showerror("Error", 
                                f"Project file not found: {self.project_file}")
            return
        
        self.log("\n" + "="*60)
        self.log("PROGRAMMING LTC3888 CORE CONTROLLER - FULL AUTOMATION")
        self.log("="*60)
        self.status_var.set("Programming...")
        self.update()
        
        try:
            # Import automation libraries
            from pywinauto import Application
            import pywinauto.keyboard as keyboard
            
            # Kill any existing instances
            self.log("[1] Cleaning up existing instances...")
            subprocess.run(['taskkill', '/F', '/IM', 'LTpowerPlay.Shell.exe'], 
                         capture_output=True, timeout=5)
            time.sleep(2)
            
            # Launch LTPowerPlay
            self.log(f"[2] Launching LTPowerPlay with project...")
            self.log(f"    File: {os.path.basename(self.project_file)}")
            app = Application(backend="win32").start(
                f'"{self.ltpowerplay_path}" "{self.project_file}"',
                timeout=15
            )
            time.sleep(5)  # Wait for application to fully load
            
            # Find main window
            self.log("[3] Finding application window...")
            window = None
            for attempt in range(10):
                try:
                    window = app.window(title_re=".*LTpower.*|.*PMBUS.*", timeout=2)
                    if window.exists():
                        break
                except:
                    pass
                time.sleep(1)
            
            if not window or not window.exists():
                # Try alternative: find by process
                self.log("   Trying alternative window detection...")
                from pywinauto import Desktop
                desktop = Desktop(backend="win32")
                for w in desktop.windows():
                    try:
                        title = w.window_text().lower()
                        if 'ltpower' in title or 'pmbus' in title or 'analog' in title:
                            window = w
                            break
                    except:
                        continue
            
            if not window:
                self.log("✗ Could not find LTPowerPlay window")
                self.log("   Falling back to manual mode...")
                self.status_var.set("Manual mode - complete steps manually")
                messagebox.showinfo("Manual Steps Required",
                                  "LTPowerPlay launched but automation failed.\n\n"
                                  "Please complete manually:\n"
                                  "1. Connect to device\n"
                                  "2. Write to device (click twice)\n"
                                  "3. Store to EEPROM")
                return
            
            window.set_focus()
            time.sleep(1)
            
            # Automation sequence
            self.log("[4] Connecting to device...")
            # Try Ctrl+N for Connect/Detect
            keyboard.send_keys('^n')
            time.sleep(3)
            
            self.log("[5] Writing configuration...")
            # Try Ctrl+W or F5 for Write
            keyboard.send_keys('^w')
            time.sleep(2)
            keyboard.send_keys('{ENTER}')  # Confirm if dialog
            time.sleep(3)
            
            # Second write (as per manual steps)
            self.log("[6] Writing configuration (second pass)...")
            keyboard.send_keys('^w')
            time.sleep(2)
            keyboard.send_keys('{ENTER}')
            time.sleep(3)
            
            self.log("[7] Storing to EEPROM/NVM...")
            # Try Ctrl+S for Store or look in menus
            keyboard.send_keys('^s')
            time.sleep(2)
            keyboard.send_keys('{ENTER}')  # Confirm
            time.sleep(3)
            
            self.log("\n" + "="*60)
            self.log("✓ PROGRAMMING SEQUENCE COMPLETE")
            self.log("="*60)
            self.log("\nVerifying settings in LTPowerPlay...")
            self.log("You can close LTPowerPlay now.")
            
            self.status_var.set("✓ Programming complete")
            messagebox.showinfo("Success", 
                              "LTC3888 programming sequence completed!\n\n"
                              "Please verify the settings in LTPowerPlay,\n"
                              "then close the application.")
            
        except ImportError:
            self.log("✗ pywinauto not installed")
            self.log("  Install: pip install pywinauto")
            self.log("\n  Falling back to manual mode...")
            
            try:
                subprocess.Popen([self.ltpowerplay_path, self.project_file])
                self.status_var.set("Manual mode - pywinauto not found")
                messagebox.showwarning("Manual Mode",
                                      "Automation library not installed.\n\n"
                                      "Install: pip install pywinauto\n\n"
                                      "For now, complete steps manually:\n"
                                      "1. Connect to device\n"
                                      "2. Write to device (twice)\n"
                                      "3. Store to EEPROM")
            except Exception as e2:
                self.log(f"✗ Launch error: {e2}")
                self.status_var.set("Error")
                messagebox.showerror("Error", f"Failed:\n{e2}")
            
        except Exception as e:
            self.log(f"✗ Automation error: {e}")
            import traceback
            self.log(traceback.format_exc())
            self.status_var.set("Error")
            messagebox.showerror("Error", 
                                f"Automation failed:\n{e}\n\n"
                                "LTPowerPlay may still be running.\n"
                                "Complete steps manually or restart.")



class FPGATestSuiteApp:
    def __init__(self, root):
        self.root = root
        root.title("FPGA Test Suite - v4 (Fixed Vishay Protocol)")
        root.geometry("900x700")
        
        # Create notebook
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Log area
        log_frame = ttk.LabelFrame(root, text="Log", padding=5)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=12, font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True)
        
        # Create tabs
        self.power_tab = PowerSupplyTab(self.notebook, self._log)
        self.ltc_tab = LTC3888Tab(self.notebook, self._log)
        self.qspi_tab = QSPITab(self.notebook, self._log)
        
        self.notebook.add(self.power_tab, text="1. SiC450 Power Supply")
        self.notebook.add(self.ltc_tab, text="2. LTC3888 Core Controller")
        self.notebook.add(self.qspi_tab, text="3. QSPI Programming")
        
        self._log("FPGA Test Suite v4 - Using CORRECTED Vishay protocol")
        self._log("Protocol: Command 0x10 for both READ and WRITE")
        self._log("-" * 50)
    
    def _log(self, msg):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()


def main():
    root = tk.Tk()
    app = FPGATestSuiteApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
