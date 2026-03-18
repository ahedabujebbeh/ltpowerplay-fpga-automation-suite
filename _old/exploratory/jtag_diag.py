"""
Quick JTAG diagnostic tool
Checks JTAG cable status and provides troubleshooting info
"""
import subprocess
import sys

def check_jtag_status():
    """Quick JTAG cable diagnostic"""
    print("="*60)
    print("JTAG Cable Diagnostic")
    print("="*60)
    
    # Check jtagconfig
    print("\n1. Running jtagconfig...")
    try:
        result = subprocess.run(
            ['jtagconfig'],
            capture_output=True,
            text=True,
            timeout=15
        )
        
        output = result.stdout + result.stderr
        
        if "No JTAG hardware available" in output or not output.strip():
            print("   ✗ No JTAG hardware detected")
            print("\nTroubleshooting:")
            print("  • Check USB cable is connected")
            print("  • Verify board is powered on")
            print("  • Try different USB port")
            print("  • Check USB-Blaster driver installed")
            
            # Try to restart jtagd
            print("\n2. Attempting to restart jtagd service...")
            try:
                subprocess.run(['jtagconfig', '--stop'], capture_output=True, timeout=5)
                subprocess.run(['jtagconfig', '--start'], capture_output=True, timeout=5)
                print("   ✓ jtagd service restarted")
                
                # Try again
                print("\n3. Retrying detection...")
                result2 = subprocess.run(['jtagconfig'], capture_output=True, text=True, timeout=15)
                output2 = result2.stdout + result2.stderr
                
                if "No JTAG hardware available" not in output2 and output2.strip():
                    print("   ✓ JTAG cable now detected!")
                    print("\n" + output2)
                else:
                    print("   ✗ Still no JTAG cable detected")
                    
            except Exception as e:
                print(f"   Error restarting service: {e}")
        else:
            print("   ✓ JTAG hardware detected")
            print("\n" + output)
            
    except subprocess.TimeoutExpired:
        print("   ✗ jtagconfig timeout")
        print("   The jtagd service may be hung. Try:")
        print("   > taskkill /F /IM jtagd.exe")
        print("   > jtagconfig")
    except FileNotFoundError:
        print("   ✗ jtagconfig not found")
        print("   Quartus may not be installed or not in PATH")
    except Exception as e:
        print(f"   ✗ Error: {e}")
    
    # Check quartus_pgm
    print("\n" + "="*60)
    print("Checking Quartus Programmer...")
    try:
        result = subprocess.run(['quartus_pgm', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"   ✓ {version_line}")
        else:
            print("   ⚠ quartus_pgm found but version check failed")
    except FileNotFoundError:
        print("   ✗ quartus_pgm not found in PATH")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Check system-console
    print("\n" + "="*60)
    print("Checking System Console...")
    try:
        result = subprocess.run(['system-console', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0] if result.stdout else "Version check OK"
            print(f"   ✓ {version_line}")
        else:
            print("   ⚠ system-console found but version check failed")
    except FileNotFoundError:
        print("   ✗ system-console not found in PATH")
    except Exception as e:
        print(f"   Error: {e}")
    
    print("\n" + "="*60)
    print("Diagnostic complete")
    print("="*60)

if __name__ == '__main__':
    check_jtag_status()
