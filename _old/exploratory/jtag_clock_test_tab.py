"""
FPGA Test Suite - JTAG Clock Test Tab
Integrates JTAG programming and clock validation into the main GUI
"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import threading
import subprocess
import time
import re
from pathlib import Path

class JTAGClockTestTab(ttk.Frame):
    """
    JTAG Clock Test tab for automated FPGA programming and clock validation
    """
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.test_dir = Path(r"C:\PCIE-KX50_Validation\CLK_TEST")
        self.testing = False
        
        self._create_widgets()
    
    def _create_widgets(self):
        """Create the UI widgets"""
        # Configuration Section
        config_frame = ttk.LabelFrame(self, text="Configuration", padding=10)
        config_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Test directory
        ttk.Label(config_frame, text="Test Directory:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.dir_var = tk.StringVar(value=str(self.test_dir))
        dir_entry = ttk.Entry(config_frame, textvariable=self.dir_var, width=50)
        dir_entry.grid(row=0, column=1, sticky=tk.EW, padx=5, pady=2)
        ttk.Button(config_frame, text="Browse...", command=self._browse_dir).grid(row=0, column=2, pady=2)
        
        config_frame.columnconfigure(1, weight=1)
        
        # Status Section
        status_frame = ttk.LabelFrame(self, text="Status", padding=10)
        status_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.cable_status_var = tk.StringVar(value="❓ Cable not checked")
        ttk.Label(status_frame, textvariable=self.cable_status_var, font=('Arial', 10)).pack(anchor=tk.W)
        
        self.test_status_var = tk.StringVar(value="Ready")
        ttk.Label(status_frame, textvariable=self.test_status_var, font=('Arial', 10, 'bold')).pack(anchor=tk.W, pady=5)
        
        # Control Buttons
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.check_cable_btn = ttk.Button(btn_frame, text="Check JTAG Cable", command=self._check_cable)
        self.check_cable_btn.pack(side=tk.LEFT, padx=5)
        
        self.run_test_btn = ttk.Button(btn_frame, text="Run Full Test", command=self._run_test, state=tk.DISABLED)
        self.run_test_btn.pack(side=tk.LEFT, padx=5)
        
        self.program_only_btn = ttk.Button(btn_frame, text="Program Only", command=self._program_only, state=tk.DISABLED)
        self.program_only_btn.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(btn_frame, text="Stop", command=self._stop).pack(side=tk.LEFT, padx=5)
        
        # Progress
        self.progress = ttk.Progressbar(self, mode='indeterminate')
        self.progress.pack(fill=tk.X, padx=10, pady=5)
    
    def _browse_dir(self):
        """Browse for test directory"""
        directory = filedialog.askdirectory(initialdir=self.test_dir)
        if directory:
            self.dir_var.set(directory)
            self.test_dir = Path(directory)
    
    def _check_cable(self):
        """Check JTAG cable status"""
        def do_check():
            self.cable_status_var.set("🔍 Checking cable...")
            self.check_cable_btn.config(state=tk.DISABLED)
            self.progress.start()
            
            try:
                result = subprocess.run(
                    ['jtagconfig'],
                    capture_output=True,
                    text=True,
                    timeout=15
                )
                
                output = result.stdout + result.stderr
                
                if "No JTAG hardware available" in output or not output.strip():
                    self.cable_status_var.set("✗ No JTAG cable detected")
                    self.run_test_btn.config(state=tk.DISABLED)
                    self.program_only_btn.config(state=tk.DISABLED)
                    self.log("✗ JTAG cable not detected")
                    self.log("Troubleshooting:")
                    self.log("  • Check USB cable connection")
                    self.log("  • Verify board is powered on")
                    self.log("  • Try different USB port")
                    messagebox.showwarning("No Cable", "JTAG cable not detected\nCheck connections and try again")
                else:
                    # Parse cable info
                    cable_match = re.search(r'(\d+)\) (.+)', output)
                    if cable_match:
                        cable_name = cable_match.group(2).strip()
                        self.cable_status_var.set(f"✓ Cable detected: {cable_name}")
                    else:
                        self.cable_status_var.set("✓ JTAG cable detected")
                    
                    self.run_test_btn.config(state=tk.NORMAL)
                    self.program_only_btn.config(state=tk.NORMAL)
                    self.log("✓ JTAG cable detected")
                    self.log(output)
                    
            except subprocess.TimeoutExpired:
                self.cable_status_var.set("✗ Cable check timeout")
                self.log("✗ jtagconfig timeout - service may be hung")
            except Exception as e:
                self.cable_status_var.set(f"✗ Error: {e}")
                self.log(f"✗ Cable check error: {e}")
            finally:
                self.progress.stop()
                self.check_cable_btn.config(state=tk.NORMAL)
        
        threading.Thread(target=do_check, daemon=True).start()
    
    def _run_test(self):
        """Run the full test sequence"""
        def do_test():
            self.testing = True
            self.test_status_var.set("🔄 Running test...")
            self.run_test_btn.config(state=tk.DISABLED)
            self.program_only_btn.config(state=tk.DISABLED)
            self.check_cable_btn.config(state=tk.DISABLED)
            self.progress.start()
            
            try:
                self.log("="*60)
                self.log("JTAG CLOCK TEST - FULL SEQUENCE")
                self.log("="*60)
                
                # Step 1: Program FPGA
                if not self._program_fpga():
                    self.test_status_var.set("✗ Programming failed")
                    return
                
                time.sleep(2)  # Wait for FPGA to initialize
                
                # Step 2: Run clock test
                if self._run_clock_test():
                    self.test_status_var.set("✓ Test PASSED")
                    messagebox.showinfo("Success", "Clock test completed successfully!")
                else:
                    self.test_status_var.set("✗ Test FAILED")
                    messagebox.showwarning("Failed", "Clock test failed - check log for details")
                    
            except Exception as e:
                self.log(f"✗ Test error: {e}")
                self.test_status_var.set(f"✗ Error: {e}")
            finally:
                self.progress.stop()
                self.run_test_btn.config(state=tk.NORMAL)
                self.program_only_btn.config(state=tk.NORMAL)
                self.check_cable_btn.config(state=tk.NORMAL)
                self.testing = False
        
        threading.Thread(target=do_test, daemon=True).start()
    
    def _program_only(self):
        """Program FPGA without running test"""
        def do_program():
            self.testing = True
            self.test_status_var.set("🔄 Programming...")
            self.run_test_btn.config(state=tk.DISABLED)
            self.program_only_btn.config(state=tk.DISABLED)
            self.progress.start()
            
            try:
                if self._program_fpga():
                    self.test_status_var.set("✓ Programming complete")
                    messagebox.showinfo("Success", "FPGA programmed successfully")
                else:
                    self.test_status_var.set("✗ Programming failed")
                    
            finally:
                self.progress.stop()
                self.run_test_btn.config(state=tk.NORMAL)
                self.program_only_btn.config(state=tk.NORMAL)
                self.testing = False
        
        threading.Thread(target=do_program, daemon=True).start()
    
    def _program_fpga(self):
        """Program the FPGA with SOF file"""
        sof_file = self.test_dir / "clktest.sof"
        
        if not sof_file.exists():
            self.log(f"✗ SOF file not found: {sof_file}")
            return False
        
        self.log("\n--- Programming FPGA ---")
        self.log(f"SOF file: {sof_file.name}")
        
        cmd = ['quartus_pgm', '-m', 'JTAG', '-o', f'p;{sof_file.name}']
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.test_dir),
                capture_output=True,
                text=True,
                timeout=120
            )
            
            output = result.stdout + result.stderr
            self.log(output)
            
            if "Successful" in output or "100%" in output:
                self.log("✓ FPGA programming successful")
                return True
            else:
                self.log("✗ FPGA programming failed")
                return False
                
        except subprocess.TimeoutExpired:
            self.log("✗ Programming timeout")
            return False
        except Exception as e:
            self.log(f"✗ Programming error: {e}")
            return False
    
    def _run_clock_test(self):
        """Run the clock test TCL script"""
        tcl_script = self.test_dir / "clktest.tcl"
        
        if not tcl_script.exists():
            self.log(f"✗ TCL script not found: {tcl_script}")
            return False
        
        self.log("\n--- Running Clock Test ---")
        self.log("This may take 30-60 seconds...")
        
        cmd = ['system-console', f'--script={tcl_script.name}']
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.test_dir),
                capture_output=True,
                text=True,
                timeout=180
            )
            
            output = result.stdout + result.stderr
            self.log(output)
            
            # Parse results
            passed = 0
            failed = 0
            
            for line in output.split('\n'):
                match = re.search(r'RefClk\s+(\d+):\s+(PASS|FAIL)', line, re.IGNORECASE)
                if match:
                    clk_num = match.group(1)
                    status = match.group(2).upper()
                    if status == "PASS":
                        passed += 1
                        self.log(f"  ✓ RefClk {clk_num}: PASS")
                    else:
                        failed += 1
                        self.log(f"  ✗ RefClk {clk_num}: FAIL")
            
            self.log(f"\nSummary: {passed} PASSED, {failed} FAILED")
            
            # Save output
            timestamp = time.strftime("%Y.%m.%d-%H%M%S")
            output_file = self.test_dir / f"{timestamp}-output.txt"
            with open(output_file, 'w') as f:
                f.write(output)
            self.log(f"Output saved to: {output_file.name}")
            
            return failed == 0
            
        except subprocess.TimeoutExpired:
            self.log("✗ Clock test timeout")
            return False
        except Exception as e:
            self.log(f"✗ Clock test error: {e}")
            return False
    
    def _stop(self):
        """Stop current operation"""
        if self.testing:
            self.log("⚠ Stop requested - operation may still complete")
            self.testing = False
