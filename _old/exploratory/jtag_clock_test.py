"""
JTAG Clock Test Automation
Automates the SI5391 clock chip programming and validation with proper error handling.
"""
import subprocess
import time
import sys
import os
import re
from pathlib import Path

class JTAGClockTester:
    def __init__(self, test_dir=r"C:\PCIE-KX50_Validation\CLK_TEST"):
        self.test_dir = Path(test_dir)
        self.sof_file = self.test_dir / "clktest.sof"
        self.tcl_script = self.test_dir / "clktest.tcl"
        
    def check_files_exist(self):
        """Verify required files exist"""
        print("="*60)
        print("Checking required files...")
        print("="*60)
        
        if not self.test_dir.exists():
            print(f"✗ Test directory not found: {self.test_dir}")
            return False
        
        if not self.sof_file.exists():
            print(f"✗ SOF file not found: {self.sof_file}")
            return False
        print(f"✓ SOF file found: {self.sof_file.name}")
        
        if not self.tcl_script.exists():
            print(f"✗ TCL script not found: {self.tcl_script}")
            return False
        print(f"✓ TCL script found: {self.tcl_script.name}")
        
        return True
    
    def check_jtag_cable(self, max_retries=3):
        """Check if JTAG cable is connected and detected"""
        print("\n" + "="*60)
        print("Checking JTAG cable connection...")
        print("="*60)
        
        for attempt in range(max_retries):
            try:
                # Run jtagconfig to detect cables
                result = subprocess.run(
                    ['jtagconfig'],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                output = result.stdout + result.stderr
                
                # Check if any cable is detected
                if "No JTAG hardware available" in output or "Unable to connect" in output:
                    print(f"✗ Attempt {attempt+1}/{max_retries}: No JTAG cable detected")
                    if attempt < max_retries - 1:
                        print("  Waiting 3 seconds before retry...")
                        time.sleep(3)
                    continue
                
                # Parse cable info
                cable_match = re.search(r'(\d+)\) (.+)', output)
                if cable_match:
                    cable_num = cable_match.group(1)
                    cable_name = cable_match.group(2)
                    print(f"✓ JTAG cable detected:")
                    print(f"  [{cable_num}] {cable_name}")
                    
                    # Check for devices on chain
                    device_matches = re.findall(r'(\w+)\s+\(0x[0-9A-F]+\)', output)
                    if device_matches:
                        print(f"  Devices on chain: {', '.join(device_matches)}")
                    
                    return True
                else:
                    print(f"✓ JTAG cable detected (parsing info...)")
                    print(output)
                    return True
                    
            except subprocess.TimeoutExpired:
                print(f"✗ Attempt {attempt+1}/{max_retries}: jtagconfig timeout")
                if attempt < max_retries - 1:
                    print("  Killing jtagd and retrying...")
                    subprocess.run(['killall', 'jtagd'], capture_output=True)
                    time.sleep(2)
            except Exception as e:
                print(f"✗ Attempt {attempt+1}/{max_retries}: Error checking JTAG: {e}")
                if attempt < max_retries - 1:
                    time.sleep(3)
        
        print("\n" + "!"*60)
        print("JTAG CABLE NOT DETECTED")
        print("!"*60)
        print("\nTroubleshooting:")
        print("  1. Ensure USB-Blaster cable is connected")
        print("  2. Check USB cable connection")
        print("  3. Verify FPGA board is powered on")
        print("  4. Try different USB port")
        print("  5. Restart Quartus jtagd service:")
        print("     > killall jtagd")
        print("     > jtagd")
        
        return False
    
    def program_fpga(self):
        """Program the FPGA with the SOF file"""
        print("\n" + "="*60)
        print("Programming FPGA...")
        print("="*60)
        
        cmd = [
            'quartus_pgm',
            '-m', 'JTAG',
            '-o', f'p;{self.sof_file.name}'
        ]
        
        print(f"Command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.test_dir),
                capture_output=True,
                text=True,
                timeout=120
            )
            
            output = result.stdout + result.stderr
            print(output)
            
            # Check for success indicators
            if "Successful" in output or "100%" in output:
                print("✓ FPGA programming successful")
                return True
            elif "Error" in output or "Failed" in output:
                print("✗ FPGA programming failed")
                if "cable not detected" in output.lower():
                    print("  Error: Programming cable not detected")
                return False
            else:
                print("⚠ Programming result unclear, checking return code...")
                return result.returncode == 0
                
        except subprocess.TimeoutExpired:
            print("✗ Programming timeout (exceeded 120 seconds)")
            return False
        except Exception as e:
            print(f"✗ Programming error: {e}")
            return False
    
    def run_clock_test(self):
        """Run the system-console TCL script for clock testing"""
        print("\n" + "="*60)
        print("Running Clock Test...")
        print("="*60)
        
        cmd = [
            'system-console',
            f'--script={self.tcl_script.name}'
        ]
        
        print(f"Command: {' '.join(cmd)}")
        print("\nThis may take 30-60 seconds...\n")
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.test_dir),
                capture_output=True,
                text=True,
                timeout=180
            )
            
            output = result.stdout + result.stderr
            print(output)
            
            # Parse results
            success = self.parse_test_results(output)
            
            # Save output to file
            timestamp = time.strftime("%Y.%m.%d-%H%M%S")
            output_file = self.test_dir / f"{timestamp}-output.txt"
            with open(output_file, 'w') as f:
                f.write(output)
            print(f"\n✓ Test output saved to: {output_file.name}")
            
            return success
            
        except subprocess.TimeoutExpired:
            print("✗ Clock test timeout (exceeded 180 seconds)")
            return False
        except Exception as e:
            print(f"✗ Clock test error: {e}")
            return False
    
    def parse_test_results(self, output):
        """Parse the test output for pass/fail status"""
        print("\n" + "="*60)
        print("TEST RESULTS")
        print("="*60)
        
        # Look for common success/failure patterns
        lines = output.split('\n')
        
        passed = 0
        failed = 0
        results = []
        
        for line in lines:
            # Pattern: "RefClk X: PASS" or "RefClk X: FAIL"
            match = re.search(r'RefClk\s+(\d+):\s+(PASS|FAIL)', line, re.IGNORECASE)
            if match:
                clk_num = match.group(1)
                status = match.group(2).upper()
                results.append((clk_num, status))
                if status == "PASS":
                    passed += 1
                    print(f"  ✓ RefClk {clk_num}: PASS")
                else:
                    failed += 1
                    print(f"  ✗ RefClk {clk_num}: FAIL")
            
            # Pattern: "X/Y clocks passed"
            match = re.search(r'(\d+)/(\d+)\s+clocks?\s+passed', line, re.IGNORECASE)
            if match:
                passed = int(match.group(1))
                total = int(match.group(2))
                failed = total - passed
        
        if results or passed > 0:
            print("\n" + "-"*60)
            print(f"Summary: {passed} PASSED, {failed} FAILED")
            print("-"*60)
            return failed == 0
        else:
            print("⚠ Could not parse test results from output")
            # Check for error messages
            if "error" in output.lower() or "fail" in output.lower():
                return False
            return True
    
    def run_full_test(self):
        """Run the complete test sequence"""
        print("\n" + "="*70)
        print("JTAG CLOCK TEST AUTOMATION")
        print("="*70)
        
        # Step 1: Check files
        if not self.check_files_exist():
            return False
        
        # Step 2: Check JTAG cable
        if not self.check_jtag_cable():
            return False
        
        # Step 3: Program FPGA
        if not self.program_fpga():
            print("\n✗ FPGA programming failed - aborting test")
            return False
        
        # Wait for FPGA to be ready
        print("\nWaiting for FPGA to initialize...")
        time.sleep(2)
        
        # Step 4: Run clock test
        success = self.run_clock_test()
        
        # Final result
        print("\n" + "="*70)
        if success:
            print("✓ CLOCK TEST COMPLETED SUCCESSFULLY")
        else:
            print("✗ CLOCK TEST FAILED")
        print("="*70)
        
        return success


def main():
    """Main entry point"""
    # Allow custom test directory as argument
    test_dir = sys.argv[1] if len(sys.argv) > 1 else r"C:\PCIE-KX50_Validation\CLK_TEST"
    
    tester = JTAGClockTester(test_dir)
    success = tester.run_full_test()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
