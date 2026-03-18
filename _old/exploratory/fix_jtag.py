"""
JTAG Server Fix - Resolves hanging jtagd/jtagserver issues
"""
import subprocess
import time
import sys
import os

def kill_jtag_processes():
    """Kill all JTAG-related processes"""
    print("Killing JTAG server processes...")
    
    processes = ['jtagserver.exe', 'jtagd.exe', 'quartus_pgm.exe', 'system-console.exe']
    
    for proc in processes:
        try:
            subprocess.run(['taskkill', '/F', '/IM', proc], 
                          capture_output=True, timeout=5)
        except:
            pass
    
    time.sleep(2)
    print("✓ Processes killed")

def check_quartus_in_path():
    """Check if Quartus is in PATH"""
    try:
        result = subprocess.run(['quartus_pgm', '--version'], 
                              capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version = result.stdout.split('\n')[0]
            print(f"✓ Quartus found: {version}")
            return True
    except:
        print("✗ Quartus not found in PATH")
        print("\nAdd Quartus to PATH:")
        print("  Set-Item Env:Path \"$Env:Path;C:\\intelFPGA_pro\\25.1\\quartus\\bin64\"")
        return False
    
    return False

def start_jtagd():
    """Start jtagd service"""
    print("\nStarting jtagd service...")
    
    # Try to find jtagconfig
    quartus_paths = [
        r"C:\intelFPGA_pro\25.1\quartus\bin64",
        r"C:\intelFPGA_pro\24.3\quartus\bin64",
        r"C:\intelFPGA\quartus\bin64",
    ]
    
    jtagconfig = None
    for path in quartus_paths:
        jtagconfig_path = os.path.join(path, "jtagconfig.exe")
        if os.path.exists(jtagconfig_path):
            jtagconfig = jtagconfig_path
            print(f"  Found jtagconfig: {jtagconfig}")
            break
    
    if not jtagconfig:
        print("  ⚠ Could not find jtagconfig.exe")
        return False
    
    try:
        # Start jtagd
        result = subprocess.run([jtagconfig], capture_output=True, text=True, timeout=10)
        print(result.stdout)
        return True
    except subprocess.TimeoutExpired:
        print("  ✗ jtagconfig timeout")
        return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False

def test_cable_detection():
    """Test if cable can be detected"""
    print("\nTesting cable detection...")
    
    try:
        # Use quartus_pgm with auto cable
        result = subprocess.run(
            ['quartus_pgm', '-c', '1', '--auto'],
            capture_output=True,
            text=True,
            timeout=15
        )
        
        output = result.stdout + result.stderr
        
        if "No cables" in output or "cable not detected" in output:
            print("✗ No cable detected")
            print("\nTroubleshooting:")
            print("  1. USB cable connected?")
            print("  2. Board powered on?")
            print("  3. Try different USB port")
            print("  4. Check Device Manager for USB-Blaster")
            return False
        else:
            print("✓ Cable detection test passed")
            print(output[:500])
            return True
            
    except subprocess.TimeoutExpired:
        print("✗ Cable detection timeout")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def check_usb_devices():
    """Check for USB devices that might be the cable"""
    print("\nChecking USB devices...")
    
    try:
        result = subprocess.run(
            ['powershell', '-Command', 
             'Get-PnpDevice | Where-Object {$_.FriendlyName -like "*Blaster*" -or $_.FriendlyName -like "*JTAG*"} | Select-Object Status, FriendlyName'],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        if "Blaster" in output or "JTAG" in output:
            print(output)
            return True
        else:
            print("  No USB-Blaster device found in Device Manager")
            return False
            
    except Exception as e:
        print(f"  Error checking USB: {e}")
        return False

def fix_jtag():
    """Main fix routine"""
    print("="*60)
    print("JTAG SERVER FIX")
    print("="*60)
    
    # Step 1: Kill processes
    kill_jtag_processes()
    
    # Step 2: Check Quartus
    if not check_quartus_in_path():
        return False
    
    # Step 3: Check USB devices
    check_usb_devices()
    
    # Step 4: Start jtagd
    start_jtagd()
    
    # Step 5: Test cable
    success = test_cable_detection()
    
    print("\n" + "="*60)
    if success:
        print("✓ JTAG FIX SUCCESSFUL")
        print("You can now run: quartus_pgm -l")
    else:
        print("✗ JTAG FIX INCOMPLETE")
        print("\nManual steps:")
        print("  1. Disconnect and reconnect USB cable")
        print("  2. Power cycle the FPGA board")
        print("  3. Check Device Manager for errors")
        print("  4. Reinstall USB-Blaster driver if needed")
    print("="*60)
    
    return success

if __name__ == '__main__':
    success = fix_jtag()
    sys.exit(0 if success else 1)
