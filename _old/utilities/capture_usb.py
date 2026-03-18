"""
USB Traffic Capture using Windows ETW (Event Tracing for Windows)
No additional software needed!

This captures USB traffic while you use PowerUP, then we analyze it.
"""
import subprocess
import time
import os

print("="*60)
print("USB TRAFFIC CAPTURE (Windows ETW)")
print("="*60)
print("""
This will:
1. Start USB tracing
2. You use PowerUP to do a STORE operation
3. Stop tracing
4. Convert the log for analysis

NOTE: This requires Administrator privileges!
""")

# ETW provider GUIDs for USB
USB_PROVIDERS = [
    "Microsoft-Windows-USB-USBPORT",
    "Microsoft-Windows-USB-USBHUB", 
    "Microsoft-Windows-USB-USBHUB3",
]

TRACE_FILE = r"C:\fpga_automation\usb_trace.etl"
TEXT_FILE = r"C:\fpga_automation\usb_trace.txt"

def start_trace():
    print("\n[1] Starting USB trace...")
    # Stop any existing trace
    subprocess.run(["logman", "stop", "usbtrace", "-ets"], 
                   capture_output=True)
    
    # Start new trace
    cmd = [
        "logman", "start", "usbtrace",
        "-p", "Microsoft-Windows-USB-USBPORT",
        "-o", TRACE_FILE,
        "-ets"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print("    USB trace started!")
        return True
    else:
        print(f"    Error: {result.stderr}")
        print("    Try running as Administrator!")
        return False

def stop_trace():
    print("\n[3] Stopping USB trace...")
    subprocess.run(["logman", "stop", "usbtrace", "-ets"], 
                   capture_output=True)
    print("    Trace stopped.")
    
    if os.path.exists(TRACE_FILE):
        print(f"    Trace saved to: {TRACE_FILE}")
        # Convert to text
        print("\n[4] Converting trace to text...")
        subprocess.run([
            "tracerpt", TRACE_FILE, 
            "-o", TEXT_FILE,
            "-of", "CSV",
            "-summary", r"C:\fpga_automation\usb_summary.txt"
        ], capture_output=True)
        print(f"    Text output: {TEXT_FILE}")
        return True
    return False

if __name__ == "__main__":
    print("\nStarting capture in 3 seconds...")
    time.sleep(3)
    
    if start_trace():
        print("\n" + "="*60)
        print("[2] TRACE IS RUNNING!")
        print("="*60)
        print("""
NOW:
1. Open PowerUP
2. Connect to your device
3. Change a value (like VOUT)  
4. Click STORE / Save to NVM
5. Come back here and press Enter
""")
        input("Press Enter when done with PowerUP...")
        
        stop_trace()
        
        print("\n" + "="*60)
        print("CAPTURE COMPLETE")
        print("="*60)
        print(f"""
Files created:
- {TRACE_FILE} (raw trace)
- {TEXT_FILE} (readable CSV)

To analyze, look for packets to device 0x205F:0x0001
""")
    else:
        print("\nFailed to start trace. Run as Administrator.")
