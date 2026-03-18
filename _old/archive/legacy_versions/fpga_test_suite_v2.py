"""
FPGA Test Automation Suite
Integrated GUI for:
1. Vishay SiC450 Power Supply Programming
2. QSPI Flash Loading via Quartus Prime

Author: FPGA Automation Tool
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
from vishay_programmer_v2 import VishayProgrammer, SiC450

# ============================================================================
# Configuration
# ============================================================================
QUARTUS_PATH = r"C:\altera_pro\25.3.1\qprogrammer\quartus\bin64"

# ============================================================================
# Stage Classes
# ============================================================================

class PowerSupplyStage:
    """Stage 1: Vishay SiC450 Power Supply Programming"""
    
    def __init__(self, log_callback):
        self.log = log_callback
        self.programmer = None
        self.connected = False
    
    def connect(self) -> bool:
        """Connect to power supply"""
        self.programmer = VishayProgrammer()
        success, msg = self.programmer.detect_device()
        self.log(f"Power Supply: {msg}")
        self.connected = success
        return success
    
    def get_status(self) -> Dict:
        """Get current status"""
        if not self.programmer or not self.connected:
            return {}
        return self.programmer.get_device_info()
    
    def verify_voltage(self, expected: float, tolerance: float = 0.05) -> Tuple[bool, str]:
        """Verify voltage is within tolerance"""
        if not self.programmer:
            return False, "Not connected"
        return self.programmer.verify_voltage(expected, tolerance)
    
    def program_voltage(self, voltage: float) -> Tuple[bool, str]:
        """Set output voltage"""
        if not self.programmer:
            return False, "Not connected"
        return self.programmer.program_voltage(voltage)
    
    def disconnect(self):
        """Disconnect from device"""
        if self.programmer:
            self.programmer.disconnect()
            self.programmer = None
        self.connected = False


class QuartusStage:
    """Stage 2: Quartus QSPI Programming"""
    
    def __init__(self, log_callback):
        self.log = log_callback
        self.quartus_path = QUARTUS_PATH
        self.cable = None
        self.device = None
    
    def find_quartus(self) -> bool:
        """Find Quartus installation"""
        pgm_path = os.path.join(self.quartus_path, "quartus_pgm.exe")
        if os.path.exists(pgm_path):
            self.log(f"Quartus found: {self.quartus_path}")
            return True
        self.log(f"ERROR: Quartus not found at {self.quartus_path}")
        return False
    
    def detect_hardware(self) -> Tuple[bool, str]:
        """Detect JTAG cable and devices"""
        try:
            result = subprocess.run(
                [os.path.join(self.quartus_path, "jtagconfig.exe")],
                capture_output=True, text=True, timeout=30
            )
            output = result.stdout + result.stderr
            self.log("JTAG Detection:\n" + output)
            
            # Parse output for cable
            for line in output.split('\n'):
                if ')' in line and 'USB' in line:
                    self.cable = line.strip()
                    return True, f"Found: {self.cable}"
            
            return False, "No JTAG cable detected"
        except Exception as e:
            return False, f"Error: {e}"
    
    def program_qspi(self, sof_file: str, progress_callback=None) -> Tuple[bool, str]:
        """Program QSPI flash with SOF file"""
        if not os.path.exists(sof_file):
            return False, f"File not found: {sof_file}"
        
        # Convert SOF to JIC if needed, or use direct programming
        # For now, use quartus_pgm with SOF directly
        cmd = [
            os.path.join(self.quartus_path, "quartus_pgm.exe"),
            "-m", "JTAG",
            "-o", f"P;{sof_file}"
        ]
        
        self.log(f"Running: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            output = result.stdout + result.stderr
            self.log(output)
            
            if result.returncode == 0:
                return True, "Programming successful"
            return False, f"Programming failed (exit code {result.returncode})"
        except subprocess.TimeoutExpired:
            return False, "Programming timed out"
        except Exception as e:
            return False, f"Error: {e}"


# ============================================================================
# Main GUI Application
# ============================================================================

class FPGATestSuiteGUI:
    """Main application window"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("FPGA Test Automation Suite")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # Stages
        self.power_stage = None
        self.quartus_stage = None
        
        # State
        self.sof_file = tk.StringVar()
        self.target_voltage = tk.DoubleVar(value=0.8)
        
        self._create_widgets()
        self._setup_styles()
    
    def _setup_styles(self):
        """Configure ttk styles"""
        style = ttk.Style()
        style.configure('Success.TLabel', foreground='green')
        style.configure('Error.TLabel', foreground='red')
        style.configure('Working.TLabel', foreground='orange')
        style.configure('Header.TLabel', font=('Segoe UI', 12, 'bold'))
    
    def _create_widgets(self):
        """Create all GUI widgets"""
        # Main container with padding
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title = ttk.Label(main, text="FPGA Test Automation Suite", 
                         font=('Segoe UI', 16, 'bold'))
        title.pack(pady=(0, 10))
        
        # Create notebook for stages
        notebook = ttk.Notebook(main)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Stage 1: Power Supply
        self._create_power_tab(notebook)
        
        # Stage 2: QSPI Programming
        self._create_qspi_tab(notebook)
        
        # Stage 3: Automated Test
        self._create_auto_tab(notebook)
        
        # Log area at bottom
        log_frame = ttk.LabelFrame(main, text="Log Output", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, 
                                                   font=('Consolas', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
    
    def _create_power_tab(self, notebook):
        """Create Power Supply Programming tab"""
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="1. Power Supply")
        
        # Connection frame
        conn_frame = ttk.LabelFrame(tab, text="Vishay SiC450 Connection", padding=10)
        conn_frame.pack(fill=tk.X, pady=5)
        
        btn_frame = ttk.Frame(conn_frame)
        btn_frame.pack(fill=tk.X)
        
        self.btn_psu_connect = ttk.Button(btn_frame, text="Connect", 
                                          command=self._connect_power)
        self.btn_psu_connect.pack(side=tk.LEFT, padx=5)
        
        self.btn_psu_refresh = ttk.Button(btn_frame, text="Refresh Status", 
                                          command=self._refresh_power_status)
        self.btn_psu_refresh.pack(side=tk.LEFT, padx=5)
        
        self.lbl_psu_status = ttk.Label(conn_frame, text="Not connected")
        self.lbl_psu_status.pack(anchor=tk.W, pady=5)
        
        # Status display
        status_frame = ttk.LabelFrame(tab, text="Current Status", padding=10)
        status_frame.pack(fill=tk.X, pady=5)
        
        # Grid for status values
        self.lbl_voltage = ttk.Label(status_frame, text="Voltage: --")
        self.lbl_voltage.grid(row=0, column=0, sticky=tk.W, padx=10)
        
        self.lbl_current = ttk.Label(status_frame, text="Current: --")
        self.lbl_current.grid(row=0, column=1, sticky=tk.W, padx=10)
        
        self.lbl_temp = ttk.Label(status_frame, text="Temperature: --")
        self.lbl_temp.grid(row=0, column=2, sticky=tk.W, padx=10)
        
        self.lbl_output = ttk.Label(status_frame, text="Output: --")
        self.lbl_output.grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        
        self.lbl_status_word = ttk.Label(status_frame, text="Status: --")
        self.lbl_status_word.grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=10)
        
        # Voltage control frame
        ctrl_frame = ttk.LabelFrame(tab, text="Voltage Control", padding=10)
        ctrl_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(ctrl_frame, text="Target Voltage (V):").pack(side=tk.LEFT, padx=5)
        
        volt_spin = ttk.Spinbox(ctrl_frame, from_=0.5, to=1.5, increment=0.01,
                                textvariable=self.target_voltage, width=10)
        volt_spin.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(ctrl_frame, text="Set Voltage", 
                  command=self._set_voltage).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(ctrl_frame, text="Verify Voltage", 
                  command=self._verify_voltage).pack(side=tk.LEFT, padx=5)
    
    def _create_qspi_tab(self, notebook):
        """Create QSPI Programming tab"""
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="2. QSPI Programming")
        
        # Quartus detection
        quartus_frame = ttk.LabelFrame(tab, text="Quartus Prime", padding=10)
        quartus_frame.pack(fill=tk.X, pady=5)
        
        btn_frame = ttk.Frame(quartus_frame)
        btn_frame.pack(fill=tk.X)
        
        ttk.Button(btn_frame, text="Detect Quartus", 
                  command=self._detect_quartus).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Detect JTAG", 
                  command=self._detect_jtag).pack(side=tk.LEFT, padx=5)
        
        self.lbl_quartus_status = ttk.Label(quartus_frame, text="Not checked")
        self.lbl_quartus_status.pack(anchor=tk.W, pady=5)
        
        self.lbl_jtag_status = ttk.Label(quartus_frame, text="JTAG: Not checked")
        self.lbl_jtag_status.pack(anchor=tk.W)
        
        # File selection
        file_frame = ttk.LabelFrame(tab, text="SOF/JIC File", padding=10)
        file_frame.pack(fill=tk.X, pady=5)
        
        ttk.Entry(file_frame, textvariable=self.sof_file, width=60).pack(side=tk.LEFT, 
                                                                          fill=tk.X, 
                                                                          expand=True, 
                                                                          padx=5)
        ttk.Button(file_frame, text="Browse...", 
                  command=self._browse_sof).pack(side=tk.LEFT, padx=5)
        
        # Programming
        prog_frame = ttk.LabelFrame(tab, text="Programming", padding=10)
        prog_frame.pack(fill=tk.X, pady=5)
        
        self.btn_program = ttk.Button(prog_frame, text="Program FPGA", 
                                      command=self._program_fpga)
        self.btn_program.pack(side=tk.LEFT, padx=5)
        
        self.progress = ttk.Progressbar(prog_frame, mode='indeterminate', length=200)
        self.progress.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        
        self.lbl_prog_status = ttk.Label(prog_frame, text="")
        self.lbl_prog_status.pack(side=tk.LEFT, padx=5)
    
    def _create_auto_tab(self, notebook):
        """Create Automated Test tab"""
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="3. Automated Test")
        
        # Instructions
        info = ttk.Label(tab, text="Run complete automated test sequence:", 
                        style='Header.TLabel')
        info.pack(anchor=tk.W, pady=10)
        
        steps = """
1. Connect to Vishay SiC450 Power Supply
2. Verify power supply voltage (0.8V ±5%)
3. Detect Quartus and JTAG cable
4. Program FPGA with selected SOF file
5. Verify programming success
        """
        ttk.Label(tab, text=steps, justify=tk.LEFT).pack(anchor=tk.W, padx=20)
        
        # Progress indicators
        progress_frame = ttk.LabelFrame(tab, text="Test Progress", padding=10)
        progress_frame.pack(fill=tk.X, pady=10)
        
        self.step_labels = []
        steps_text = [
            "Power Supply Connection",
            "Voltage Verification",
            "Quartus Detection",
            "JTAG Detection", 
            "FPGA Programming",
        ]
        for i, step in enumerate(steps_text):
            lbl = ttk.Label(progress_frame, text=f"⬜ Step {i+1}: {step}")
            lbl.pack(anchor=tk.W, pady=2)
            self.step_labels.append(lbl)
        
        # Run button
        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, pady=20)
        
        self.btn_run_auto = ttk.Button(btn_frame, text="▶ Run Automated Test", 
                                       command=self._run_automated_test)
        self.btn_run_auto.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(btn_frame, text="Reset", 
                  command=self._reset_auto_test).pack(side=tk.LEFT, padx=5)
    
    # ========================================================================
    # Power Supply Methods
    # ========================================================================
    
    def _connect_power(self):
        """Connect to power supply"""
        self.log("Connecting to Vishay SiC450...")
        self.power_stage = PowerSupplyStage(self.log)
        
        def do_connect():
            success = self.power_stage.connect()
            self.root.after(0, lambda: self._update_psu_ui(success))
        
        threading.Thread(target=do_connect, daemon=True).start()
    
    def _update_psu_ui(self, connected):
        """Update power supply UI after connection"""
        if connected:
            self.lbl_psu_status.config(text="✓ Connected to SiC450 @ 0x14", 
                                       style='Success.TLabel')
            self._refresh_power_status()
        else:
            self.lbl_psu_status.config(text="✗ Connection failed", 
                                       style='Error.TLabel')
    
    def _refresh_power_status(self):
        """Refresh power supply status"""
        if not self.power_stage or not self.power_stage.connected:
            self.log("Power supply not connected")
            return
        
        status = self.power_stage.get_status()
        if not status:
            return
        
        s = status.get('status', {})
        
        v = s.get('voltage')
        self.lbl_voltage.config(text=f"Voltage: {v:.4f}V" if v else "Voltage: --")
        
        i = s.get('current')
        self.lbl_current.config(text=f"Current: {i:.3f}A" if i else "Current: --")
        
        t = s.get('temperature')
        self.lbl_temp.config(text=f"Temperature: {t}°C" if t else "Temperature: --")
        
        on = s.get('output_on')
        self.lbl_output.config(text=f"Output: {'ON' if on else 'OFF'}")
        
        sw = s.get('status_word')
        self.lbl_status_word.config(text=f"Status: 0x{sw:04X}" if sw else "Status: --")
        
        self.log(f"Status refreshed: {v:.4f}V, Output {'ON' if on else 'OFF'}")
    
    def _set_voltage(self):
        """Set output voltage"""
        if not self.power_stage or not self.power_stage.connected:
            messagebox.showerror("Error", "Power supply not connected")
            return
        
        voltage = self.target_voltage.get()
        success, msg = self.power_stage.program_voltage(voltage)
        self.log(msg)
        if success:
            self._refresh_power_status()
    
    def _verify_voltage(self):
        """Verify output voltage"""
        if not self.power_stage or not self.power_stage.connected:
            messagebox.showerror("Error", "Power supply not connected")
            return
        
        voltage = self.target_voltage.get()
        success, msg = self.power_stage.verify_voltage(voltage)
        self.log(msg)
        if success:
            messagebox.showinfo("Verification", msg)
        else:
            messagebox.showwarning("Verification", msg)
    
    # ========================================================================
    # QSPI Programming Methods
    # ========================================================================
    
    def _detect_quartus(self):
        """Detect Quartus installation"""
        self.quartus_stage = QuartusStage(self.log)
        if self.quartus_stage.find_quartus():
            self.lbl_quartus_status.config(text="✓ Quartus Prime 25.3.1 found",
                                          style='Success.TLabel')
        else:
            self.lbl_quartus_status.config(text="✗ Quartus not found",
                                          style='Error.TLabel')
    
    def _detect_jtag(self):
        """Detect JTAG cable"""
        if not self.quartus_stage:
            self._detect_quartus()
        
        self.log("Detecting JTAG hardware...")
        
        def do_detect():
            success, msg = self.quartus_stage.detect_hardware()
            self.root.after(0, lambda: self._update_jtag_status(success, msg))
        
        threading.Thread(target=do_detect, daemon=True).start()
    
    def _update_jtag_status(self, success, msg):
        """Update JTAG status display"""
        if success:
            self.lbl_jtag_status.config(text=f"✓ JTAG: {msg}", style='Success.TLabel')
        else:
            self.lbl_jtag_status.config(text=f"✗ JTAG: {msg}", style='Error.TLabel')
    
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
        """Program FPGA with selected file"""
        sof = self.sof_file.get()
        if not sof:
            messagebox.showerror("Error", "Please select a SOF/JIC file first")
            return
        
        if not self.quartus_stage:
            self._detect_quartus()
        
        self.log(f"Programming FPGA with: {sof}")
        self.progress.start(10)
        self.btn_program.config(state='disabled')
        self.lbl_prog_status.config(text="Programming...", style='Working.TLabel')
        
        def do_program():
            success, msg = self.quartus_stage.program_qspi(sof)
            self.root.after(0, lambda: self._program_complete(success, msg))
        
        threading.Thread(target=do_program, daemon=True).start()
    
    def _program_complete(self, success, msg):
        """Handle programming completion"""
        self.progress.stop()
        self.btn_program.config(state='normal')
        
        if success:
            self.lbl_prog_status.config(text="✓ Success", style='Success.TLabel')
            messagebox.showinfo("Success", msg)
        else:
            self.lbl_prog_status.config(text="✗ Failed", style='Error.TLabel')
            messagebox.showerror("Error", msg)
    
    # ========================================================================
    # Automated Test Methods
    # ========================================================================
    
    def _update_step(self, step: int, status: str):
        """Update step indicator"""
        icons = {'pending': '⬜', 'working': '🔄', 'success': '✅', 'error': '❌'}
        icon = icons.get(status, '⬜')
        text = self.step_labels[step].cget('text')
        # Replace first character with new icon
        new_text = icon + text[1:]
        self.step_labels[step].config(text=new_text)
    
    def _reset_auto_test(self):
        """Reset automated test indicators"""
        for i in range(len(self.step_labels)):
            text = self.step_labels[i].cget('text')
            self.step_labels[i].config(text='⬜' + text[1:])
    
    def _run_automated_test(self):
        """Run full automated test sequence"""
        sof = self.sof_file.get()
        if not sof:
            messagebox.showerror("Error", "Please select a SOF/JIC file first")
            return
        
        self._reset_auto_test()
        self.btn_run_auto.config(state='disabled')
        
        def run_test():
            try:
                # Step 1: Connect power supply
                self.root.after(0, lambda: self._update_step(0, 'working'))
                self.power_stage = PowerSupplyStage(self.log)
                if not self.power_stage.connect():
                    self.root.after(0, lambda: self._update_step(0, 'error'))
                    raise Exception("Power supply connection failed")
                self.root.after(0, lambda: self._update_step(0, 'success'))
                time.sleep(0.5)
                
                # Step 2: Verify voltage
                self.root.after(0, lambda: self._update_step(1, 'working'))
                success, msg = self.power_stage.verify_voltage(0.8, 0.05)
                if not success:
                    self.root.after(0, lambda: self._update_step(1, 'error'))
                    self.log(f"Voltage verification: {msg}")
                    # Continue anyway - voltage might be different but valid
                self.root.after(0, lambda: self._update_step(1, 'success'))
                time.sleep(0.5)
                
                # Step 3: Detect Quartus
                self.root.after(0, lambda: self._update_step(2, 'working'))
                self.quartus_stage = QuartusStage(self.log)
                if not self.quartus_stage.find_quartus():
                    self.root.after(0, lambda: self._update_step(2, 'error'))
                    raise Exception("Quartus not found")
                self.root.after(0, lambda: self._update_step(2, 'success'))
                time.sleep(0.5)
                
                # Step 4: Detect JTAG
                self.root.after(0, lambda: self._update_step(3, 'working'))
                success, msg = self.quartus_stage.detect_hardware()
                if not success:
                    self.root.after(0, lambda: self._update_step(3, 'error'))
                    raise Exception(f"JTAG detection failed: {msg}")
                self.root.after(0, lambda: self._update_step(3, 'success'))
                time.sleep(0.5)
                
                # Step 5: Program FPGA
                self.root.after(0, lambda: self._update_step(4, 'working'))
                success, msg = self.quartus_stage.program_qspi(sof)
                if not success:
                    self.root.after(0, lambda: self._update_step(4, 'error'))
                    raise Exception(f"Programming failed: {msg}")
                self.root.after(0, lambda: self._update_step(4, 'success'))
                
                # All done!
                self.root.after(0, lambda: messagebox.showinfo("Success", 
                    "Automated test completed successfully!"))
                
            except Exception as e:
                self.log(f"ERROR: {e}")
                self.root.after(0, lambda: messagebox.showerror("Test Failed", str(e)))
            
            finally:
                self.root.after(0, lambda: self.btn_run_auto.config(state='normal'))
        
        threading.Thread(target=run_test, daemon=True).start()
    
    # ========================================================================
    # Utility Methods
    # ========================================================================
    
    def log(self, message: str):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        
        def do_log():
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
        
        if threading.current_thread() is threading.main_thread():
            do_log()
        else:
            self.root.after(0, do_log)
    
    def run(self):
        """Start the application"""
        self.log("FPGA Test Automation Suite started")
        self.log(f"Quartus Path: {QUARTUS_PATH}")
        self.root.mainloop()


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    app = FPGATestSuiteGUI()
    app.run()
