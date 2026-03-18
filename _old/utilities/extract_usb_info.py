"""
Extract USB device info from pcapng
"""
import struct

filename = r"C:\ITXR_Validation\Wireshark.pcapng"

with open(filename, 'rb') as f:
    data = f.read()

print("="*70)
print("SEARCHING FOR USB DEVICE DESCRIPTORS")
print("="*70)

# Search for USB device descriptor signature
# Device descriptor starts with: 12 01 (length=18, type=device)
# followed by USB version, then class, subclass, protocol

i = 0
descriptors_found = []

while i < len(data) - 30:
    if data[i] == 0x12 and data[i+1] == 0x01:
        # Potential device descriptor
        desc = list(data[i:i+18])
        
        if len(desc) >= 18:
            # Parse descriptor
            # Bytes 8-9: idVendor (little endian)
            # Bytes 10-11: idProduct (little endian)
            if i + 11 < len(data):
                vid = data[i+8] | (data[i+9] << 8)
                pid = data[i+10] | (data[i+11] << 8)
                
                descriptors_found.append({
                    'offset': i,
                    'vid': vid,
                    'pid': pid,
                    'desc': desc
                })
    i += 1

print(f"Found {len(descriptors_found)} potential USB device descriptors")

# Show unique VID/PID combinations
vid_pids = set((d['vid'], d['pid']) for d in descriptors_found)
print(f"\nUnique VID/PID combinations: {len(vid_pids)}")

for vid, pid in sorted(vid_pids):
    print(f"  VID: 0x{vid:04X}, PID: 0x{pid:04X}")
    
    # Identify known manufacturers
    vendor_name = ""
    if vid == 0x0456:
        vendor_name = " (Analog Devices / Linear Technology)"
    elif vid == 0x0451:
        vendor_name = " (Texas Instruments)"
    elif vid == 0x10C4:
        vendor_name = " (Silicon Labs)"
    elif vid == 0x0403:
        vendor_name = " (FTDI)"
    elif vid == 0x04D8:
        vendor_name = " (Microchip)"
    
    if vendor_name:
        print(f"       {vendor_name}")

# Look for Linear/ADI adapters specifically
print("\n" + "="*70)
print("SEARCHING FOR LINEAR/ADI USB ADAPTERS")
print("="*70)

# Linear Technology / Analog Devices common VID
linear_vid = 0x0456

linear_devices = [(vid, pid) for vid, pid in vid_pids if vid == linear_vid]

if linear_devices:
    print(f"Found {len(linear_devices)} Linear/ADI devices:")
    for vid, pid in linear_devices:
        print(f"  VID: 0x{vid:04X}, PID: 0x{pid:04X}")
else:
    print("No Linear/ADI devices found with VID 0x0456")
    print("\nLooking for other I2C adapters...")
    
    # Check for other common I2C/SMBus adapters
    for vid, pid in sorted(vid_pids)[:10]:
        print(f"  Checking VID: 0x{vid:04X}, PID: 0x{pid:04X}")

print("\n" + "="*70)
print("NOTE: If no devices found, the adapter might be using HID protocol")
print("or the VID/PID is in a different part of the capture")
print("="*70)
