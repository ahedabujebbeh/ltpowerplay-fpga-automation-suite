"""
Try scanning for NVM unlock registers.

The SiC450 might have a specific MFR register that needs to be written
to unlock NVM writes. Let me scan through MFR registers (0xD0-0xFF)
and try different unlock values.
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
    if not dev:
        raise Exception("Device not found")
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
    time.sleep(0.015)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def rd(r, length=1):
    resp = sr([0x10, I2C_ADDR, 0x01, length, r])
    if length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    elif length == 1 and len(resp) >= 3:
        return resp[2]
    return None

def wr(r, v, length=1):
    if length == 2:
        sr([0x10, I2C_ADDR, 0x03, 0x00, r, v & 0xFF, (v >> 8) & 0xFF])
    else:
        sr([0x10, I2C_ADDR, 0x02, 0x00, r, v & 0xFF])

def cmd(c):
    return sr([0x10, I2C_ADDR, 0x01, 0x00, c])

RESTORE = 0x16
CLEAR_FAULTS = 0x03
STORE = 0x15
VALUE = 0x019F

def quick_store_test(wait=1.5):
    """Quick test if store works"""
    wr(0x21, VALUE, length=2)
    time.sleep(0.03)
    cmd(CLEAR_FAULTS)
    time.sleep(0.05)
    cmd(STORE)
    time.sleep(wait)
    wr(0x21, 0x01EE, length=2)
    time.sleep(0.03)
    cmd(RESTORE)
    time.sleep(0.2)
    return rd(0x21, length=2) == VALUE

print("="*70)
print("SCANNING FOR NVM UNLOCK REGISTERS")
print("="*70)

connect()

# Check current NVM
cmd(RESTORE)
time.sleep(0.3)
nvm = rd(0x21, length=2)
print(f"\nCurrent NVM: 0x{nvm:04X}")

# Read all MFR registers first
print("\n[1] Current MFR register values:")
mfr_regs = {}
for reg in range(0xD0, 0x100):
    try:
        val = rd(reg)
        if val is not None:
            mfr_regs[reg] = val
            if val != 0xFF:  # Only show non-0xFF values
                print(f"  0x{reg:02X} = 0x{val:02X}")
    except:
        pass

# Common unlock patterns to try
unlock_values = [0x00, 0x01, 0x55, 0xAA, 0x5A, 0xA5, 0xFF, 0x12, 0x21, 0x15, 0x51]

print("\n[2] Trying to unlock NVM via MFR registers...")

# Try each MFR register with different unlock values
found = False
for reg in [0xD0, 0xD1, 0xD2, 0xD5, 0xE0, 0xE1, 0xF0, 0xF1, 0xFE, 0xFF]:
    if found:
        break
    original = mfr_regs.get(reg, 0xFF)
    print(f"\n  Testing 0x{reg:02X} (original=0x{original:02X})...")
    
    for unlock in unlock_values:
        wr(reg, unlock)
        time.sleep(0.05)
        
        if quick_store_test(wait=1.0):
            print(f"\n*** FOUND UNLOCK: Write 0x{unlock:02X} to 0x{reg:02X} ***")
            found = True
            break
        
        # Restore original value
        wr(reg, original)
        time.sleep(0.03)

# Try specific sequences
if not found:
    print("\n[3] Trying specific unlock sequences...")
    
    sequences = [
        # Vishay unlock?
        [(0xD0, 0x00), (0xD1, 0x00)],
        [(0xE0, 0x00), (0xE1, 0x00)],
        [(0xF0, 0x55), (0xF1, 0xAA)],
        [(0xFE, 0x5A), (0xFF, 0xA5)],
        
        # Common manufacturer unlocks
        [(0xD0, 0x12), (0xD1, 0x34)],
        [(0xD0, 0xAB), (0xD1, 0xCD)],
    ]
    
    for seq in sequences:
        # Apply sequence
        for reg, val in seq:
            wr(reg, val)
            time.sleep(0.03)
        
        if quick_store_test(wait=1.0):
            print(f"*** FOUND SEQUENCE: {[(hex(r), hex(v)) for r, v in seq]} ***")
            found = True
            break
        
        # Restore
        for reg, val in seq:
            original = mfr_regs.get(reg, 0xFF)
            wr(reg, original)
            time.sleep(0.03)

# Try WRITE_PROTECT variations with STORE
if not found:
    print("\n[4] Trying WRITE_PROTECT variations...")
    
    for wp_val in [0x00, 0x40, 0x80]:
        wr(0x10, wp_val)  # WRITE_PROTECT
        time.sleep(0.05)
        
        if quick_store_test(wait=1.5):
            print(f"*** WRITE_PROTECT=0x{wp_val:02X} enables STORE! ***")
            found = True
            break
        
        wr(0x10, 0x00)
        time.sleep(0.03)

# Restore
print("\nRestoring...")
cmd(RESTORE)
time.sleep(0.3)
final = rd(0x21, length=2)
print(f"Final: 0x{final:04X}")

release()
print("\nDone.")
