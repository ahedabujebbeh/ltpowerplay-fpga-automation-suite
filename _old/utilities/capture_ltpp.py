"""
Capture USB traffic while running LTPowerPlay
Uses USBPcap to capture FTDI traffic
"""
import subprocess
import time
import os

# Paths
USBPCAP = r"C:\Program Files\USBPcap\USBPcapCMD.exe"
LTPOWERPLAY = r"C:\Program Files (x86)\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
OUTPUT_FILE = r"C:\fpga_automation\ltpowerplay_capture.pcapng"

def list_usb_devices():
    """List USBPcap devices"""
    result = subprocess.run([USBPCAP, "--list"], capture_output=True, text=True)
    print("Available USB devices:")
    print(result.stdout)
    return result.stdout

def capture_and_run():
    """Start capture, run LTPowerPlay briefly, stop capture"""
    
    # First, find the right USB filter (device 1.5 from earlier capture)
    print("="*60)
    print("USB Traffic Capture for LTPowerPlay Protocol Analysis")
    print("="*60)
    
    list_usb_devices()
    
    print("\nTo capture traffic:")
    print(f"1. Run: {USBPCAP}")
    print(f"2. Start LTPowerPlay: {LTPOWERPLAY}")
    print("3. The traffic will show the protocol used")
    print()
    print("For now, let's try a simpler approach - use Python to start")
    print("LTPowerPlay in command-line mode if it supports it.")
    
    # Check if LTPowerPlay has command-line options
    print("\n--- Checking LTPowerPlay command-line options ---")
    try:
        result = subprocess.run([LTPOWERPLAY, "/?"], capture_output=True, text=True, timeout=5)
        print("Stdout:", result.stdout[:500] if result.stdout else "None")
        print("Stderr:", result.stderr[:500] if result.stderr else "None")
    except subprocess.TimeoutExpired:
        print("LTPowerPlay started (GUI mode, no CLI help)")
    except Exception as e:
        print(f"Error: {e}")
    
    # Check for LTPowerPlay SDK or API
    print("\n--- Looking for LTPowerPlay SDK/API ---")
    ltpp_dir = r"C:\Program Files (x86)\Analog Devices\LTpowerPlay"
    
    for root, dirs, files in os.walk(ltpp_dir):
        for f in files:
            if 'sdk' in f.lower() or 'api' in f.lower() or 'lib' in f.lower():
                print(f"  {os.path.join(root, f)}")
    
    # Look for any documentation
    print("\n--- Looking for documentation ---")
    for root, dirs, files in os.walk(ltpp_dir):
        for f in files:
            if f.endswith('.pdf') or f.endswith('.txt') or f.endswith('.doc') or f.endswith('.html'):
                print(f"  {os.path.join(root, f)}")


if __name__ == "__main__":
    capture_and_run()
