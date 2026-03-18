"""
FPGA Test Suite - Complete Automation Tool
==========================================
Stages:
1. Vishay Power Supply Programming (SiC450 via PMBus)
2. QSPI Loading (Quartus Programmer)
3. Clock Test (Future)
4. DDR5 Test (Future)
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD
import subprocess
import os
import sys
from pathlib import Path
import threading

# Import Vishay programmer module
try:
    from vishay_programmer import VishayComBridge, check_bridge_connected, program_sic450
    VISHAY_AVAILABLE = True
except ImportError:
    VISHAY_AVAILABLE = False
    print("Warning: vishay_programmer module not found")


class FPGATestSuite:
    def __init__(self, root):
        self.root = root
        self.root.title("FPGA Test Suite - Power Supply + QSPI Loading")
        self.root.geometry("800x700")
        self.root.resizable(True, True)
        
        # State variables
        self.quartus_path = None
        self.quartus_exe = None
        self.cable_index = None
        self.jic_file_path = None
        self.vishay_config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V8_Jul15a.sicConfig"
        
        # Configure style
        style = ttk.Style()
        style.theme_use('clam')
        
        # Main container
        main_frame = ttk.Frame(root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_label = ttk.Label(
            main_frame, 
            text="FPGA Test Suite - Complete Board Automation",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 15))
        
        # Create notebook for stages
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Setup all stages
        self.setup_stage_vishay()      # Stage 1: Power Supply
        self.setup_stage_hardware()    # Stage 2: Hardware Setup
        self.setup_stage_quartus()     # Stage 3: Quartus Detection
        self.setup_stage_file()        # Stage 4: File Selection
        self.setup_stage_program()     # Stage 5: Programming
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            main_frame, 
            variable=self.progress_var,
            maximum=100,
            length=760
        )
        self.progress_bar.pack(pady=10)
        
        # Status label
        self.status_label = ttk.Label(
            main_frame,
            text="Ready to begin - Start with Power Supply Programming",
            font=('Arial', 10)
        )
        self.status_label.pack(pady=5)
        
        # Initialize
        self.detect_quartus()
        
    # =========================================================================
    # Stage 1: Vishay Power Supply Programming
    # =========================================================================
    
    def setup_stage_vishay(self):
        """Stage 1: Vishay Power Supply Programming"""
        frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(frame, text="1. Power Supply")
        
        # Title
        title = ttk.Label(
            frame,
            text="SiC450 Power Supply Programming",
            font=('Arial', 12, 'bold')
        )
        title.pack(anchor='w', pady=(0, 10))
        
        # Status frame
        status_frame = ttk.LabelFrame(frame, text="Vishay Com Bridge Status", padding="10")
        status_frame.pack(fill='x', pady=10)
        
        self.vishay_status_label = ttk.Label(
            status_frame,
            text="Checking for Vishay Com Bridge...",
            foreground='gray'
        )
        self.vishay_status_label.pack(anchor='w', pady=5)
        
        # Check status
        self.root.after(500, self.check_vishay_bridge)
        
        # Config file frame
        config_frame = ttk.LabelFrame(frame, text="Configuration File", padding="10")
        config_frame.pack(fill='x', pady=10)
        
        self.vishay_config_label = ttk.Label(
            config_frame,
            text=f"Config: {os.path.basename(self.vishay_config_path)}",
            wraplength=700
        )
        self.vishay_config_label.pack(anchor='w', pady=5)
        
        browse_config_btn = ttk.Button(
            config_frame,
            text="Select Different Config File",
            command=self.browse_vishay_config
        )
        browse_config_btn.pack(pady=5)
        
        # I2C Address
        addr_frame = ttk.Frame(config_frame)
        addr_frame.pack(fill='x', pady=5)
        ttk.Label(addr_frame, text="I2C Address:").pack(side='left')
        self.i2c_addr_var = tk.StringVar(value="0x14")
        self.i2c_addr_entry = ttk.Entry(addr_frame, textvariable=self.i2c_addr_var, width=10)
        self.i2c_addr_entry.pack(side='left', padx=5)
        
        # Log display
        log_frame = ttk.LabelFrame(frame, text="Programming Log", padding="10")
        log_frame.pack(fill='both', expand=True, pady=10)
        
        scroll_frame = ttk.Frame(log_frame)
        scroll_frame.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(scroll_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.vishay_log = tk.Text(
            scroll_frame,
            height=10,
            width=80,
            yscrollcommand=scrollbar.set,
            font=('Consolas', 9),
            state='disabled'
        )
        self.vishay_log.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.vishay_log.yview)
        
        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', pady=10)
        
        self.vishay_program_btn = ttk.Button(
            btn_frame,
            text="▶ Program Power Supply",
            command=self.start_vishay_programming,
            state='disabled'
        )
        self.vishay_program_btn.pack(side='left', padx=5)
        
        self.vishay_skip_btn = ttk.Button(
            btn_frame,
            text="Skip → Hardware Setup",
            command=lambda: self.notebook.select(1)
        )
        self.vishay_skip_btn.pack(side='left', padx=5)
        
        self.vishay_next_btn = ttk.Button(
            btn_frame,
            text="Continue → Hardware Setup",
            command=lambda: self.notebook.select(1),
            state='disabled'
        )
        self.vishay_next_btn.pack(side='right', padx=5)
        
    def check_vishay_bridge(self):
        """Check if Vishay Com Bridge is connected."""
        if not VISHAY_AVAILABLE:
            self.vishay_status_label.config(
                text="✗ Vishay programmer module not available",
                foreground='red'
            )
            return
        
        try:
            if check_bridge_connected():
                self.vishay_status_label.config(
                    text="✓ Vishay Com Bridge detected (VID:205F PID:0001)",
                    foreground='green'
                )
                self.vishay_program_btn.config(state='normal')
                
                # Check if config file exists
                if os.path.exists(self.vishay_config_path):
                    self.vishay_config_label.config(
                        text=f"✓ Config: {self.vishay_config_path}",
                        foreground='green'
                    )
                else:
                    self.vishay_config_label.config(
                        text=f"✗ Config file not found: {self.vishay_config_path}",
                        foreground='red'
                    )
            else:
                self.vishay_status_label.config(
                    text="✗ Vishay Com Bridge not found - is it plugged in?",
                    foreground='red'
                )
        except Exception as e:
            self.vishay_status_label.config(
                text=f"✗ Error checking Vishay bridge: {e}",
                foreground='red'
            )
    
    def browse_vishay_config(self):
        """Browse for Vishay config file."""
        file_path = filedialog.askopenfilename(
            title="Select SiC450 Configuration File",
            filetypes=[("SiC Config files", "*.sicConfig"), ("All files", "*.*")],
            initialdir=r"C:\PCIE-KX50_Validation\POWER_SUPPLIES"
        )
        if file_path:
            self.vishay_config_path = file_path
            self.vishay_config_label.config(
                text=f"✓ Config: {file_path}",
                foreground='green'
            )
    
    def start_vishay_programming(self):
        """Start Vishay power supply programming."""
        if not VISHAY_AVAILABLE:
            messagebox.showerror("Error", "Vishay programmer module not available")
            return
        
        if not os.path.exists(self.vishay_config_path):
            messagebox.showerror("Error", f"Config file not found:\n{self.vishay_config_path}")
            return
        
        self.vishay_program_btn.config(state='disabled')
        self.vishay_skip_btn.config(state='disabled')
        
        # Clear log
        self.vishay_log.config(state='normal')
        self.vishay_log.delete(1.0, tk.END)
        self.vishay_log.config(state='disabled')
        
        # Run in thread
        thread = threading.Thread(target=self._vishay_program_thread)
        thread.daemon = True
        thread.start()
    
    def _vishay_program_thread(self):
        """Thread function for Vishay programming."""
        try:
            # Get I2C address
            addr_str = self.i2c_addr_var.get()
            i2c_addr = int(addr_str, 16) if addr_str.startswith('0x') else int(addr_str)
            
            # Create bridge
            bridge = VishayComBridge(i2c_addr)
            bridge.set_callback(self._vishay_callback)
            
            if not bridge.connect():
                self.root.after(0, self._vishay_failed)
                return
            
            success = bridge.program_from_file(self.vishay_config_path)
            bridge.disconnect()
            
            if success:
                self.root.after(0, self._vishay_success)
            else:
                self.root.after(0, self._vishay_failed)
                
        except Exception as e:
            self.root.after(0, lambda: self._vishay_error(str(e)))
    
    def _vishay_callback(self, message, progress=None):
        """Callback for Vishay programmer progress."""
        self.root.after(0, lambda: self._vishay_log(message))
        if progress is not None:
            self.root.after(0, lambda: self.progress_var.set(progress * 0.2))  # 20% of total
    
    def _vishay_log(self, message):
        """Add message to Vishay log."""
        self.vishay_log.config(state='normal')
        self.vishay_log.insert('end', message + '\n')
        self.vishay_log.see('end')
        self.vishay_log.config(state='disabled')
    
    def _vishay_success(self):
        """Vishay programming success."""
        self._vishay_log("\n✓ Power supply programming complete!")
        self.status_label.config(text="Power supply programmed successfully")
        self.progress_var.set(20)
        self.vishay_next_btn.config(state='normal')
        self.vishay_skip_btn.config(state='normal')
        messagebox.showinfo("Success", "Power supply programming completed successfully!")
    
    def _vishay_failed(self):
        """Vishay programming failed."""
        self._vishay_log("\n✗ Power supply programming failed!")
        self.status_label.config(text="Power supply programming failed")
        self.vishay_program_btn.config(state='normal')
        self.vishay_skip_btn.config(state='normal')
        messagebox.showerror("Failed", "Power supply programming failed.\nCheck log for details.")
    
    def _vishay_error(self, error):
        """Vishay programming error."""
        self._vishay_log(f"\n✗ Error: {error}")
        self.status_label.config(text="Error during programming")
        self.vishay_program_btn.config(state='normal')
        self.vishay_skip_btn.config(state='normal')
        messagebox.showerror("Error", f"Error during programming:\n{error}")
    
    # =========================================================================
    # Stage 2: Hardware Setup
    # =========================================================================
    
    def setup_stage_hardware(self):
        """Stage 2: Hardware Configuration"""
        frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(frame, text="2. Hardware")
        
        title = ttk.Label(
            frame,
            text="Hardware Configuration Checklist",
            font=('Arial', 12, 'bold')
        )
        title.pack(anchor='w', pady=(0, 10))
        
        # Checklist
        self.hw_check_vars = []
        checks = [
            "1. Configure mode selection jumper (J38, J39, J40)",
            "2. Remove the jumper from J13",
            "3. Connect USB-C cable between board and PC",
            "4. Power on the board",
            "5. Verify power supply voltage is correct"
        ]
        
        for text in checks:
            var = tk.BooleanVar()
            self.hw_check_vars.append(var)
            check = ttk.Checkbutton(
                frame, text=text, variable=var,
                command=self.check_hardware_complete
            )
            check.pack(anchor='w', pady=5, padx=10)
        
        ttk.Label(
            frame,
            text="⚠ Complete all steps before proceeding",
            foreground='orange',
            font=('Arial', 10, 'italic')
        ).pack(pady=15)
        
        self.hw_next_btn = ttk.Button(
            frame,
            text="Hardware Ready → Quartus Setup",
            command=lambda: [self.notebook.select(2), self.progress_var.set(40)],
            state='disabled'
        )
        self.hw_next_btn.pack(pady=10)
    
    def check_hardware_complete(self):
        """Check if all hardware items are checked."""
        all_checked = all(var.get() for var in self.hw_check_vars)
        self.hw_next_btn.config(state='normal' if all_checked else 'disabled')
    
    # =========================================================================
    # Stage 3: Quartus Setup
    # =========================================================================
    
    def setup_stage_quartus(self):
        """Stage 3: Quartus Connection"""
        frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(frame, text="3. Quartus")
        
        title = ttk.Label(
            frame,
            text="Quartus Programmer Setup",
            font=('Arial', 12, 'bold')
        )
        title.pack(anchor='w', pady=(0, 10))
        
        # Quartus path
        path_frame = ttk.LabelFrame(frame, text="Quartus Installation", padding="10")
        path_frame.pack(fill='x', pady=10)
        
        self.quartus_label = ttk.Label(path_frame, text="Detecting...", wraplength=700)
        self.quartus_label.pack(anchor='w')
        
        ttk.Button(
            path_frame, text="Browse for Quartus",
            command=self.browse_quartus
        ).pack(pady=5)
        
        # USB Blaster
        usb_frame = ttk.LabelFrame(frame, text="USB Blaster Detection", padding="10")
        usb_frame.pack(fill='x', pady=10)
        
        self.usb_label = ttk.Label(usb_frame, text="Not checked", foreground='gray')
        self.usb_label.pack(anchor='w', pady=5)
        
        self.check_usb_btn = ttk.Button(
            usb_frame, text="Check USB Blaster",
            command=self.check_usb_blaster
        )
        self.check_usb_btn.pack(pady=5)
        
        self.quartus_next_btn = ttk.Button(
            frame,
            text="USB Blaster Connected → File Selection",
            command=lambda: [self.notebook.select(3), self.progress_var.set(60)],
            state='disabled'
        )
        self.quartus_next_btn.pack(pady=15)
    
    def detect_quartus(self):
        """Detect Quartus installation."""
        paths = [
            r"C:\altera_pro\25.3.1\qprogrammer\quartus\bin64",
            r"C:\altera_pro\25.1\qprogrammer\quartus\bin64",
            r"C:\intelFPGA\25.1\quartus\bin64",
            r"C:\intelFPGA_lite\25.1\quartus\bin64",
        ]
        
        for path in paths:
            exe = os.path.join(path, "quartus_pgm.exe")
            if os.path.exists(exe):
                self.quartus_path = path
                self.quartus_exe = "quartus_pgm.exe"
                self.quartus_label.config(
                    text=f"✓ Found: {path}",
                    foreground='green'
                )
                return
        
        self.quartus_label.config(
            text="✗ Quartus not found - please browse manually",
            foreground='orange'
        )
    
    def browse_quartus(self):
        """Browse for Quartus installation."""
        path = filedialog.askdirectory(title="Select Quartus bin64 Directory")
        if path:
            exe = os.path.join(path, "quartus_pgm.exe")
            if os.path.exists(exe):
                self.quartus_path = path
                self.quartus_exe = "quartus_pgm.exe"
                self.quartus_label.config(text=f"✓ Found: {path}", foreground='green')
            else:
                messagebox.showerror("Error", "quartus_pgm.exe not found in selected directory")
    
    def check_usb_blaster(self):
        """Check for USB Blaster."""
        if not self.quartus_path:
            messagebox.showerror("Error", "Quartus path not set")
            return
        
        self.usb_label.config(text="Checking...", foreground='orange')
        self.check_usb_btn.config(state='disabled')
        
        thread = threading.Thread(target=self._check_usb_thread)
        thread.daemon = True
        thread.start()
    
    def _check_usb_thread(self):
        """Thread to check USB Blaster."""
        try:
            jtagconfig = os.path.join(self.quartus_path, "jtagconfig.exe")
            result = subprocess.run([jtagconfig], capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            
            for line in output.split('\n'):
                line = line.strip()
                if line and line[0].isdigit() and ')' in line:
                    if "USB" in line or "JTAG" in line:
                        self.cable_index = line.split(')')[0].strip()
                        self.root.after(0, lambda l=line: self._usb_found(l))
                        return
            
            self.root.after(0, lambda: self._usb_not_found(output))
        except Exception as e:
            self.root.after(0, lambda: self._usb_error(str(e)))
    
    def _usb_found(self, line):
        self.usb_label.config(text=f"✓ {line}", foreground='green')
        self.quartus_next_btn.config(state='normal')
        self.check_usb_btn.config(state='normal')
    
    def _usb_not_found(self, output):
        self.usb_label.config(text=f"✗ Not found: {output[:100]}", foreground='red')
        self.check_usb_btn.config(state='normal')
    
    def _usb_error(self, error):
        self.usb_label.config(text=f"✗ Error: {error}", foreground='red')
        self.check_usb_btn.config(state='normal')
    
    # =========================================================================
    # Stage 4: File Selection
    # =========================================================================
    
    def setup_stage_file(self):
        """Stage 4: File Selection"""
        frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(frame, text="4. File")
        
        title = ttk.Label(
            frame,
            text="Select Programming File (.jic)",
            font=('Arial', 12, 'bold')
        )
        title.pack(anchor='w', pady=(0, 10))
        
        # Drag and drop area
        drop_frame = ttk.LabelFrame(frame, text="Drag & Drop .jic File Here", padding="30")
        drop_frame.pack(fill='both', expand=True, pady=10)
        
        self.drop_label = ttk.Label(
            drop_frame,
            text="📁\n\nDrag and drop your .jic file here\nor click Browse",
            font=('Arial', 11),
            foreground='gray',
            justify='center'
        )
        self.drop_label.pack(expand=True, fill='both')
        
        # Register drag and drop
        self.drop_label.drop_target_register(DND_FILES)
        self.drop_label.dnd_bind('<<Drop>>', self.on_file_drop)
        
        ttk.Button(frame, text="Browse for .jic File", command=self.browse_file).pack(pady=10)
        
        self.file_label = ttk.Label(frame, text="No file selected", foreground='gray')
        self.file_label.pack(pady=5)
        
        self.file_next_btn = ttk.Button(
            frame,
            text="Begin Programming →",
            command=self.start_programming,
            state='disabled'
        )
        self.file_next_btn.pack(pady=10)
    
    def on_file_drop(self, event):
        """Handle file drop."""
        file_path = event.data.strip('{}')
        self.set_jic_file(file_path)
    
    def browse_file(self):
        """Browse for .jic file."""
        file_path = filedialog.askopenfilename(
            title="Select .jic File",
            filetypes=[("JEDEC files", "*.jic"), ("All files", "*.*")]
        )
        if file_path:
            self.set_jic_file(file_path)
    
    def set_jic_file(self, file_path):
        """Set the selected .jic file."""
        if not file_path.lower().endswith('.jic'):
            messagebox.showerror("Error", "Please select a .jic file")
            return
        
        if not os.path.exists(file_path):
            messagebox.showerror("Error", f"File not found: {file_path}")
            return
        
        self.jic_file_path = file_path
        self.file_label.config(text=f"✓ {os.path.basename(file_path)}", foreground='green')
        self.drop_label.config(text=f"✓\n\n{os.path.basename(file_path)}", foreground='green')
        self.file_next_btn.config(state='normal')
        self.progress_var.set(80)
    
    # =========================================================================
    # Stage 5: Programming
    # =========================================================================
    
    def setup_stage_program(self):
        """Stage 5: Programming"""
        frame = ttk.Frame(self.notebook, padding="15")
        self.notebook.add(frame, text="5. Program")
        
        title = ttk.Label(
            frame,
            text="FPGA Programming Status",
            font=('Arial', 12, 'bold')
        )
        title.pack(anchor='w', pady=(0, 10))
        
        # Log display
        log_frame = ttk.LabelFrame(frame, text="Programming Log", padding="10")
        log_frame.pack(fill='both', expand=True, pady=10)
        
        scroll_frame = ttk.Frame(log_frame)
        scroll_frame.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(scroll_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.prog_log = tk.Text(
            scroll_frame,
            height=15,
            width=80,
            yscrollcommand=scrollbar.set,
            font=('Consolas', 9),
            state='disabled'
        )
        self.prog_log.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.prog_log.yview)
        
        self.completion_label = ttk.Label(frame, text="", font=('Arial', 11, 'bold'))
        self.completion_label.pack(pady=10)
        
        self.done_btn = ttk.Button(frame, text="✓ Close", command=self.root.quit, state='disabled')
        self.done_btn.pack(pady=5)
    
    def start_programming(self):
        """Start FPGA programming."""
        if not self.jic_file_path or not self.quartus_path:
            messagebox.showerror("Error", "Missing file or Quartus path")
            return
        
        self.notebook.select(4)
        self.file_next_btn.config(state='disabled')
        
        thread = threading.Thread(target=self._program_thread)
        thread.daemon = True
        thread.start()
    
    def _program_thread(self):
        """Thread for FPGA programming."""
        self.root.after(0, lambda: self._prog_log("Starting FPGA programming..."))
        self.root.after(0, lambda: self._prog_log(f"File: {self.jic_file_path}"))
        self.root.after(0, lambda: self._prog_log("=" * 60))
        
        try:
            quartus_pgm = os.path.join(self.quartus_path, self.quartus_exe)
            cable = self.cable_index or "1"
            
            cmd = [quartus_pgm, "-c", cable, "-m", "JTAG", "-o", f"p;{self.jic_file_path}"]
            
            self.root.after(0, lambda: self._prog_log(f"\nCommand: {' '.join(cmd)}\n"))
            
            process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1
            )
            
            for line in process.stdout:
                self.root.after(0, lambda l=line: self._prog_log(l.rstrip()))
            
            process.wait()
            
            if process.returncode == 0:
                self.root.after(0, self._prog_success)
            else:
                self.root.after(0, lambda: self._prog_failed(process.returncode))
                
        except Exception as e:
            self.root.after(0, lambda: self._prog_error(str(e)))
    
    def _prog_log(self, message):
        """Add to programming log."""
        self.prog_log.config(state='normal')
        self.prog_log.insert('end', message + '\n')
        self.prog_log.see('end')
        self.prog_log.config(state='disabled')
    
    def _prog_success(self):
        """Programming success."""
        self._prog_log("\n" + "=" * 60)
        self._prog_log("✓ PROGRAMMING COMPLETED SUCCESSFULLY!")
        self.completion_label.config(text="✓ FPGA Programmed Successfully!", foreground='green')
        self.progress_var.set(100)
        self.done_btn.config(state='normal')
        messagebox.showinfo("Success", "FPGA programming completed!")
    
    def _prog_failed(self, code):
        """Programming failed."""
        self._prog_log(f"\n✗ Failed with error code: {code}")
        self.completion_label.config(text="✗ Programming Failed", foreground='red')
        self.done_btn.config(state='normal')
        messagebox.showerror("Failed", f"Programming failed with code {code}")
    
    def _prog_error(self, error):
        """Programming error."""
        self._prog_log(f"\n✗ Error: {error}")
        self.completion_label.config(text="✗ Error", foreground='red')
        self.done_btn.config(state='normal')
        messagebox.showerror("Error", f"Error: {error}")


def main():
    root = TkinterDnD.Tk()
    app = FPGATestSuite(root)
    root.mainloop()


if __name__ == "__main__":
    main()
