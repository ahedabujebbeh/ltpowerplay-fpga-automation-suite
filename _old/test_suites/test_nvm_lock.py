"""
Check for NVM/OTP lock status registers on SiC450

The device was previously programmed to 0x019A (0.8V).
If there's an NVM lock, that would explain why we can't write new values.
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

def rd(r, length=2):
    resp = sr([0x10, I2C_ADDR, 0x01, length, r])
    if length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    elif length == 1 and len(resp) >= 3:
        return resp[2]
    elif len(resp) >= 3:
        return resp[2:]
    return None

def wr(r, v, length=2):
    if length == 2:
        sr([0x10, I2C_ADDR, 0x03, 0x00, r, v & 0xFF, (v >> 8) & 0xFF])
    else:
        sr([0x10, I2C_ADDR, 0x02, 0x00, r, v & 0xFF])

def cmd(c):
    return sr([0x10, I2C_ADDR, 0x01, 0x00, c])

# ============================================================

print("="*70)
print("Checking SiC450 NVM/OTP Lock Status")
print("="*70)

connect()

# Key registers that might indicate lock status
lock_regs = [
    (0x10, 1, "WRITE_PROTECT"),
    (0x9B, 2, "MFR_REVISION"),
    (0xD0, 1, "MFR_CONFIG"),
    (0xD1, 1, "MFR_CONFIG2?"),
    (0xD2, 1, "MFR_CONFIG3?"),
    (0xD3, 1, "MFR_CONFIG4?"),
    (0xD4, 1, "MFR_CONFIG5?"),
    (0xD5, 1, "MFR_OP_MODE"),
    (0xD6, 1, "MFR_?"),
    (0xD7, 1, "MFR_?"),
    (0xD8, 1, "MFR_?"),
    (0xD9, 1, "MFR_?"),
    (0xDA, 1, "MFR_?"),
    (0xDB, 1, "MFR_?"),
    (0xDC, 1, "MFR_?"),
    (0xDD, 1, "MFR_?"),
    (0xDE, 1, "MFR_?"),
    (0xDF, 1, "MFR_?"),
    (0xE0, 1, "MFR_NVM_CTRL?"),
    (0xE1, 1, "MFR_NVM_STATUS?"),
    (0xE2, 1, "MFR_?"),
    (0xE3, 1, "MFR_?"),
    (0xE4, 1, "MFR_?"),
    (0xE5, 1, "MFR_?"),
]

print("\nReading potential lock/config registers:")
for reg, length, name in lock_regs:
    try:
        val = rd(reg, length)
        if val is not None:
            if length == 1:
                print(f"  0x{reg:02X} {name}: 0x{val:02X} (bin: {val:08b})")
            else:
                print(f"  0x{reg:02X} {name}: 0x{val:04X}")
    except Exception as e:
        print(f"  0x{reg:02X} {name}: Error - {e}")

# Check WRITE_PROTECT specifically
print("\n" + "="*70)
print("WRITE_PROTECT Analysis (0x10)")
print("="*70)
wp = rd(0x10, 1)
print(f"\nWRITE_PROTECT = 0x{wp:02X}")
print(f"  Bit 7: {(wp >> 7) & 1} - Write disable")
print(f"  Bit 6: {(wp >> 6) & 1}")
print(f"  Bit 5: {(wp >> 5) & 1} - Protect all")
print(f"  Bit 4: {(wp >> 4) & 1}")
print(f"  Bit 3: {(wp >> 3) & 1}")
print(f"  Bit 2-0: {wp & 0x07}")

# Try to clear WRITE_PROTECT
print("\nTrying to clear WRITE_PROTECT to 0x00...")
wr(0x10, 0x00, length=1)
time.sleep(0.1)
wp_after = rd(0x10, 1)
print(f"  After write: WRITE_PROTECT = 0x{wp_after:02X}")

# Try different write protect unlock values
print("\nTrying different WRITE_PROTECT values...")
for val in [0x00, 0x10, 0x20, 0x40, 0x55, 0xAA, 0xFF]:
    wr(0x10, val, length=1)
    time.sleep(0.05)
    readback = rd(0x10, 1)
    changed = "CHANGED" if readback == val else "same"
    print(f"  Write 0x{val:02X} -> Read 0x{readback:02X} ({changed})")

# Try a store after each WRITE_PROTECT value
print("\n" + "="*70)
print("Testing STORE with different WRITE_PROTECT values")
print("="*70)

RESTORE_USER_ALL = 0x16
VALUE_TO_STORE = 0x019F

for wp_val in [0x00, 0x10, 0x20, 0x40]:
    print(f"\n  WRITE_PROTECT = 0x{wp_val:02X}...")
    
    # Set WRITE_PROTECT
    wr(0x10, wp_val, length=1)
    time.sleep(0.1)
    
    # Write value
    wr(0x21, VALUE_TO_STORE)
    time.sleep(0.05)
    
    # Clear faults
    cmd(0x03)
    time.sleep(0.1)
    
    # Store
    cmd(0x15)
    time.sleep(2.0)
    
    # Overwrite
    wr(0x21, 0x01EE)
    time.sleep(0.05)
    
    # Restore
    cmd(RESTORE_USER_ALL)
    time.sleep(0.3)
    
    # Check
    result = rd(0x21)
    success = "SUCCESS!" if result == VALUE_TO_STORE else ""
    print(f"    After RESTORE: 0x{result:04X} {success}")
    
    if result == VALUE_TO_STORE:
        print(f"\n*** WRITE_PROTECT 0x{wp_val:02X} unlocked NVM write! ***")
        break

# Restore
print("\nRestoring...")
cmd(RESTORE_USER_ALL)
time.sleep(0.3)
wr(0x10, 0x00, length=1)  # Clear WRITE_PROTECT

release()
print("\nDone.")
