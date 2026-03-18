"""
Instructions to capture USB traffic from PowerUP software

To figure out how PowerUP sends STORE_USER_ALL, we need to capture USB traffic.

Option 1: Use Wireshark with USBPcap
=========================================
1. Install USBPcap: https://desowin.org/usbpcap/
2. Open Wireshark
3. Select USBPcap interface
4. Start capture
5. Open PowerUP, do a Store User All
6. Stop capture
7. Filter by: usb.device_address == [device_address]
8. Look for bulk OUT transfers with different content than what we've tried

Option 2: Use USBlyzer (commercial but has trial)
================================================
1. Install USBlyzer
2. Start capture on the Vishay device
3. Do Store User All in PowerUP
4. Examine the captured data

Option 3: Use API Monitor (free)
================================
1. Download API Monitor: http://www.rohitab.com/apimonitor
2. Monitor WinUsb functions
3. Hook: WinUsb_WritePipe, WinUsb_ReadPipe
4. Run PowerUP and do Store User All
5. See what data is sent

What to look for:
- Any USB bulk OUT data that's different from [0x10, 0x14, 0x01, 0x00, 0x15]
- Any control transfers before/after the store
- Any specific sequence of commands

The captured data would reveal if PowerUP:
1. Uses a different USB command byte
2. Sends an unlock sequence first
3. Uses a different endpoint or interface
4. Sends additional data with the STORE command
"""

print(__doc__)

# Also check if there are any .dll files related to the Com Bridge
import os
import glob

print("\n" + "="*60)
print("Searching for Vishay/Com Bridge related DLLs...")
print("="*60)

search_paths = [
    r"C:\Program Files\Vishay*",
    r"C:\Program Files (x86)\Vishay*",
    r"C:\Users\*\AppData\*\Vishay*",
]

for pattern in search_paths:
    matches = glob.glob(pattern)
    for m in matches:
        print(f"\nFound: {m}")
        for root, dirs, files in os.walk(m):
            for f in files:
                if f.endswith('.dll') or f.endswith('.exe'):
                    print(f"  {os.path.join(root, f)}")
