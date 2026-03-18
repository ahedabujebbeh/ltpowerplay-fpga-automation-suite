"""
Test different STORE command packet structures.
Since RESTORE_USER_ALL is 0x16 (not standard 0x12), 
maybe STORE_USER_ALL needs a different format too.
"""

import usb.core
import usb.util
import usb.backend.libusb1
import time

VENDOR_ID = 0x205F
PRODUCT_ID = 0x0001
EP_OUT = 0x02
EP_IN = 0x81
I2C_ADDR = 0x14

LIBUSB_PATH = r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"

backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = None

def connect():
    global dev
    dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, backend=backend)
    dev.reset()
    time.sleep(0.5)
    dev.set_configuration()
    usb.util.claim_interface(dev, 0)
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
    time.sleep(0.2)
    try:
        dev.read(EP_IN, 64, timeout=100)
    except:
        pass

def release():
    global dev
    if dev:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)
        dev = None

def sr(d):
    dev.write(EP_OUT, bytes(d), timeout=1000)
    time.sleep(0.02)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def rd(r):
    resp = sr([0x10, I2C_ADDR, 0x01, 0x02, r])
    return resp[2] | (resp[3] << 8) if len(resp) >= 4 else None

def wr(r, v):
    sr([0x10, I2C_ADDR, 0x03, 0x00, r, v & 0xFF, (v >> 8) & 0xFF])

def cmd(c):
    return sr([0x10, I2C_ADDR, 0x01, 0x00, c])

# ============================================================

RESTORE_USER_ALL = 0x16
CLEAR_FAULTS = 0x03
VALUE_TO_STORE = 0x019F  # 0.81V

print("="*70)
print("Testing different STORE packet structures")
print("="*70)

connect()

# Get NVM content first
cmd(RESTORE_USER_ALL)
time.sleep(0.3)
nvm_val = rd(0x21)
print(f"\nCurrent NVM content: 0x{nvm_val:04X}")
print(f"Value to store: 0x{VALUE_TO_STORE:04X}")
print()

# Different packet formats to try for STORE
store_formats = [
    # Standard
    ("0x15 standard", [0x10, I2C_ADDR, 0x01, 0x00, 0x15]),
    
    # Maybe 0x17 is the real STORE (since 0x16 was RESTORE)
    ("0x17 (after 0x16)", [0x10, I2C_ADDR, 0x01, 0x00, 0x17]),
    
    # Different wr_len values
    ("0x15 wr=0", [0x10, I2C_ADDR, 0x00, 0x00, 0x15]),
    ("0x15 wr=2 +0x00", [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x00]),
    
    # Try as extended command with data
    ("0x15 wr=3 +data", [0x10, I2C_ADDR, 0x03, 0x00, 0x15, 0x00, 0x00]),
    
    # Maybe uses a different USB command byte
    ("USB 0x11, PMBus 0x15", [0x11, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB 0x12, PMBus 0x15", [0x12, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB 0x20, PMBus 0x15", [0x20, I2C_ADDR, 0x01, 0x00, 0x15]),
    
    # MFR commands
    ("MFR 0xF0", [0x10, I2C_ADDR, 0x01, 0x00, 0xF0]),
    ("MFR 0xF1", [0x10, I2C_ADDR, 0x01, 0x00, 0xF1]),
]

for name, pkt in store_formats:
    # Write value to RAM
    wr(0x21, VALUE_TO_STORE)
    time.sleep(0.05)
    
    # Clear faults
    cmd(CLEAR_FAULTS)
    time.sleep(0.1)
    
    # Try store
    try:
        resp = sr(pkt)
        resp_hex = resp.hex()[:8]
    except:
        resp_hex = "ERROR"
    
    time.sleep(2.0)  # Wait for NVM write
    
    # Overwrite RAM
    wr(0x21, 0x01EE)
    time.sleep(0.05)
    
    # Restore from NVM
    cmd(RESTORE_USER_ALL)
    time.sleep(0.3)
    
    # Check result
    after = rd(0x21)
    success = "*** SUCCESS! ***" if after == VALUE_TO_STORE else ""
    
    print(f"  {name}: resp={resp_hex} -> 0x{after:04X} {success}")
    
    if after == VALUE_TO_STORE:
        print(f"\n*** FOUND WORKING STORE: {name} ***")
        print(f"    Packet: {[f'0x{b:02X}' for b in pkt]}")
        break

# Restore to NVM value
print("\nRestoring from NVM...")
cmd(RESTORE_USER_ALL)
time.sleep(0.3)
final = rd(0x21)
print(f"Final value: 0x{final:04X}")

release()
print("\nDone.")
