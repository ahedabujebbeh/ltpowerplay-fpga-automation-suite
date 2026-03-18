"""
Direct JTAG Programming - Bypasses jtagd server
Uses direct cable specification to avoid server hangs
"""
import subprocess
import sys
import time
from pathlib import Path

def try_programming_all_cables(sof_file, max_cable_index=5):
    """
    Try programming with each possible cable index
    This bypasses the need for jtagd server discovery
    """
    print("="*60)
    print("Direct JTAG Programming (Bypass Server)")
    print("="*60)
    
    if not Path(sof_file).exists():
        print(f"✗ SOF file not found: {sof_file}")
        return False
    
    print(f"\nSOF file: {sof_file}")
    print(f"Trying cable indices 1-{max_cable_index}...\n")
    
    for cable_idx in range(1, max_cable_index + 1):
        print(f"Attempting cable {cable_idx}...")
        
        cmd = [
            'quartus_pgm',
            '-c', str(cable_idx),
            '-m', 'JTAG',
            '-o', f'p;{Path(sof_file).name}'
        ]
        
        try:
            result = subprocess.run(
                cmd,
                cwd=str(Path(sof_file).parent),
                capture_output=True,
                text=True,
                timeout=30  # 30 second timeout per attempt
            )
            
            output = result.stdout + result.stderr
            
            # Check for success
            if "successful" in output.lower() or "100%" in output:
                print(f"✓ SUCCESS with cable {cable_idx}")
                print(output)
                return True
            
            # Check for specific errors
            if "cable not detected" in output.lower():
                print(f"  Cable {cable_idx}: Not detected")
            elif "no device" in output.lower():
                print(f"  Cable {cable_idx}: No device on chain")
            elif "error" in output.lower():
                print(f"  Cable {cable_idx}: Error occurred")
                if "-c" in sys.argv or "--verbose" in sys.argv:
                    print(output[:500])
            else:
                print(f"  Cable {cable_idx}: Unknown result")
                
        except subprocess.TimeoutExpired:
            print(f"  Cable {cable_idx}: Timeout (likely hung on server)")
            # Kill any hung processes
            try:
                subprocess.run(['taskkill', '/F', '/IM', 'quartus_pgm.exe'], 
                             capture_output=True, timeout=5)
            except:
                pass
            time.sleep(1)
            
        except Exception as e:
            print(f"  Cable {cable_idx}: Exception - {e}")
    
    print("\n" + "="*60)
    print("✗ Programming failed with all cable indices")
    print("="*60)
    print("\nTroubleshooting:")
    print("  1. Ensure USB cable is connected")
    print("  2. Check board is powered on")
    print("  3. Verify USB-Blaster driver in Device Manager")
    print("  4. Try power cycling the board")
    print("  5. Disconnect/reconnect USB cable")
    
    return False

def main():
    test_dir = Path(r"C:\PCIE-KX50_Validation\CLK_TEST")
    sof_file = test_dir / "clktest.sof"
    
    # Kill any hung processes first
    print("Cleaning up hung processes...")
    for proc in ['jtagserver.exe', 'jtagd.exe', 'quartus_pgm.exe']:
        try:
            subprocess.run(['taskkill', '/F', '/IM', proc], 
                         capture_output=True, timeout=3)
        except:
            pass
    time.sleep(2)
    
    success = try_programming_all_cables(str(sof_file))
    
    if success:
        print("\n" + "="*60)
        print("Would you like to run the clock test? (yes/no)")
        print("="*60)
        response = input("> ").strip().lower()
        
        if response in ['yes', 'y']:
            print("\nRunning clock test...")
            tcl_script = test_dir / "clktest.tcl"
            try:
                result = subprocess.run(
                    ['system-console', f'--script={tcl_script.name}'],
                    cwd=str(test_dir),
                    timeout=180
                )
                return result.returncode == 0
            except Exception as e:
                print(f"Clock test error: {e}")
                return False
    
    return success

if __name__ == '__main__':
    success = main()
    input("\nPress Enter to exit...")
    sys.exit(0 if success else 1)
