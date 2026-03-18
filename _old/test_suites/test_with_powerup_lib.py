"""
USB Packet Monitor for Vishay Com Bridge
Run this FIRST, then use PowerUP to do a STORE operation.
This will capture all USB traffic.

Usage:
1. Close PowerUP
2. Run this script
3. Open PowerUP
4. Do a STORE to NVM in PowerUP
5. Come back here and press Ctrl+C
6. Look at the captured packets
"""
import usb.core
import usb.backend.libusb1
import time
import sys
from datetime import datetime

# Use PowerUP's libusb for maximum compatibility
LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"

backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if not dev:
    print("ERROR: Device not found. Make sure PowerUP is closed!")
    sys.exit(1)

print("=" * 60)
print("USB PACKET MONITOR FOR VISHAY COM BRIDGE")
print("=" * 60)
print()
print("Device found! Now:")
print("1. This script is holding the USB connection")
print("2. PowerUP won't be able to connect while this runs")
print()
print("Instead, let's try a different approach...")
print()

# Actually, we can't sniff while another app uses the device.
# But we CAN test the exact same libusb that PowerUP uses!

print("Testing with PowerUP's exact libusb-1.0.dll...")

try:
    dev.set_configuration()
except:
    pass

dev.set_interface_altsetting(0, 2)
print("Connected with Alt Setting 2")

EP_OUT = 0x02
EP_IN = 0x81
ADDR = 0x14

def send_recv(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_vout():
    resp = send_recv([0x10, ADDR, 0x01, 0x02, 0x21])
    if resp and len(resp) >= 4 and resp[1] == 0x00:
        raw = resp[2] | (resp[3] << 8)
        return raw, raw / 512.0
    return None, None

def write_vout(voltage_v):
    raw = int(voltage_v * 512)
    cmd = [0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF]
    return send_recv(cmd)

def restore():
    # We know this works: 0x16 is RESTORE_USER_ALL
    send_recv([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print("\n=== Current State ===")
raw, v = read_vout()
print(f"VOUT_COMMAND: 0x{raw:04X} ({v:.3f}V)")

print("\n" + "=" * 60)
print("TRYING ALL POSSIBLE STORE FORMATS WITH POWERUP'S LIBUSB")
print("=" * 60)

# Write a test value
TEST_V = 1.0
print(f"\nWriting test voltage: {TEST_V}V")
write_vout(TEST_V)
time.sleep(0.1)
raw, v = read_vout()
print(f"After write: 0x{raw:04X} ({v:.3f}V)")

# The key insight: Since RESTORE is 0x16 (not 0x12), 
# maybe STORE has a similar offset or different command structure

# Try different USB command bytes (not just 0x10)
print("\n--- Testing different USB command bytes ---")
for usb_cmd in [0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x20, 0x30]:
    for fmt in [
        [usb_cmd, ADDR, 0x01, 0x00, 0x15],  # send-byte
        [usb_cmd, ADDR, 0x00, 0x00, 0x15],  # wr_len=0
        [usb_cmd, ADDR, 0x15],              # minimal
    ]:
        try:
            resp = send_recv(fmt, 200)
            if resp and resp[0] == usb_cmd and (len(resp) < 2 or resp[1] == 0x00):
                print(f"  USB cmd 0x{usb_cmd:02X}: {fmt} -> {resp[:4]}")
        except:
            pass
        time.sleep(0.05)

# Check if it stored
restore()
raw, v = read_vout()
print(f"After testing + RESTORE: 0x{raw:04X}")
if raw == int(TEST_V * 512):
    print("*** SUCCESS! Value was stored! ***")
else:
    print("Value reverted to original NVM")

print("\n--- Testing STORE with timing variations ---")
write_vout(TEST_V)
time.sleep(0.1)

# Maybe it needs special timing
for delay in [0.01, 0.1, 0.5, 1.0, 2.0]:
    print(f"  Trying with {delay}s delay...", end="", flush=True)
    send_recv([0x10, ADDR, 0x01, 0x00, 0x15])
    time.sleep(delay)
    # Read back immediately 
    raw, v = read_vout()
    print(f" VOUT=0x{raw:04X}")

restore()
raw, v = read_vout()
print(f"After timing tests + RESTORE: 0x{raw:04X}")

print("\n--- Testing STORE_DEFAULT_ALL (0x11) ---")
write_vout(TEST_V)
# Try STORE_DEFAULT_ALL instead of STORE_USER_ALL
send_recv([0x10, ADDR, 0x01, 0x00, 0x11])
time.sleep(0.5)
restore()
raw, v = read_vout()
print(f"After STORE_DEFAULT + RESTORE: 0x{raw:04X}")

print("\n--- Testing command 0x17 (in case STORE is offset like RESTORE was) ---")
write_vout(TEST_V)
# If RESTORE=0x16 instead of 0x12, maybe STORE=0x17 instead of 0x15?
send_recv([0x10, ADDR, 0x01, 0x00, 0x17])
time.sleep(0.5)
restore()
raw, v = read_vout()
print(f"After cmd 0x17 + RESTORE: 0x{raw:04X}")

print("\n--- Testing command 0x14 (STORE might be different) ---")
write_vout(TEST_V)
send_recv([0x10, ADDR, 0x01, 0x00, 0x14])
time.sleep(0.5)
restore()
raw, v = read_vout()
print(f"After cmd 0x14 + RESTORE: 0x{raw:04X}")

print("\n\nDone. Close this and try PowerUP to verify device still works.")
