"""
Investigate MFR_NVM registers - 0xE0 might control NVM write access

0xE0 MFR_NVM_CTRL = 0xCB (11001011)
0xE1 MFR_NVM_STATUS = 0xFF (11111111)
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

def rd(r, length=1):
    resp = sr([0x10, I2C_ADDR, 0x01, length, r])
    if length == 1 and len(resp) >= 3:
        return resp[2]
    elif length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    return None

def wr(r, v, length=1):
    if length == 2:
        sr([0x10, I2C_ADDR, 0x03, 0x00, r, v & 0xFF, (v >> 8) & 0xFF])
    else:
        sr([0x10, I2C_ADDR, 0x02, 0x00, r, v & 0xFF])

def cmd(c):
    return sr([0x10, I2C_ADDR, 0x01, 0x00, c])

# ============================================================

RESTORE_USER_ALL = 0x16
CLEAR_FAULTS = 0x03
STORE_USER_ALL = 0x15
VALUE_TO_STORE = 0x019F

print("="*70)
print("Investigating MFR_NVM registers")
print("="*70)

connect()

# Read NVM-related registers
print("\nMFR NVM Registers:")
print(f"  0xE0 MFR_NVM_CTRL?:   0x{rd(0xE0):02X}")
print(f"  0xE1 MFR_NVM_STATUS?: 0x{rd(0xE1):02X}")
print(f"  0xE2 MFR_?:           0x{rd(0xE2):02X}")
print(f"  0xE3 MFR_?:           0x{rd(0xE3):02X}")

# Try writing to 0xE0 to enable NVM write
print("\n" + "="*70)
print("Trying to modify MFR_NVM_CTRL (0xE0) to enable NVM write")
print("="*70)

# Different values to try for NVM unlock
nvm_unlock_values = [
    0x00,  # Clear all bits
    0x01,  # Enable write bit?
    0x02,  # 
    0x04,  # 
    0x08,  # 
    0x10,  # 
    0x80,  # Enable NVM?
    0xFF,  # All bits
    0xCA,  # Original - 1
    0xCC,  # Original + 1
    0x4B,  # Flip bit 7
    0x8B,  # Different pattern
]

for nvm_val in nvm_unlock_values:
    print(f"\n  Setting 0xE0 = 0x{nvm_val:02X}...")
    wr(0xE0, nvm_val)
    time.sleep(0.1)
    
    readback = rd(0xE0)
    print(f"    Readback: 0x{readback:02X}")
    
    # Now try the store sequence
    wr(0x10, 0x00)  # Clear WRITE_PROTECT
    time.sleep(0.05)
    
    wr(0x21, VALUE_TO_STORE, length=2)  # Write VOUT_COMMAND
    time.sleep(0.05)
    
    cmd(CLEAR_FAULTS)  # Clear faults
    time.sleep(0.1)
    
    cmd(STORE_USER_ALL)  # Store to NVM
    time.sleep(2.0)
    
    wr(0x21, 0x01EE, length=2)  # Overwrite RAM
    time.sleep(0.05)
    
    cmd(RESTORE_USER_ALL)  # Restore from NVM
    time.sleep(0.3)
    
    result = rd(0x21, 2)
    success = "*** SUCCESS! ***" if result == VALUE_TO_STORE else ""
    print(f"    After RESTORE: 0x{result:04X} {success}")
    
    if result == VALUE_TO_STORE:
        print(f"\n*** NVM unlock value found: 0xE0 = 0x{nvm_val:02X} ***")
        break

# Also try writing to 0xE1
print("\n" + "="*70)
print("Trying MFR_NVM_STATUS (0xE1)")
print("="*70)

for nvm_val in [0x00, 0x01, 0x80, 0xFF]:
    print(f"\n  Setting 0xE1 = 0x{nvm_val:02X}...")
    wr(0xE1, nvm_val)
    time.sleep(0.1)
    
    readback = rd(0xE1)
    print(f"    Readback: 0x{readback:02X}")
    
    wr(0x21, VALUE_TO_STORE, length=2)
    time.sleep(0.05)
    cmd(CLEAR_FAULTS)
    time.sleep(0.1)
    cmd(STORE_USER_ALL)
    time.sleep(2.0)
    
    wr(0x21, 0x01EE, length=2)
    time.sleep(0.05)
    cmd(RESTORE_USER_ALL)
    time.sleep(0.3)
    
    result = rd(0x21, 2)
    success = "*** SUCCESS! ***" if result == VALUE_TO_STORE else ""
    print(f"    After RESTORE: 0x{result:04X} {success}")
    
    if result == VALUE_TO_STORE:
        print(f"\n*** NVM unlock via 0xE1 = 0x{nvm_val:02X} ***")
        break

# Restore
print("\nRestoring...")
cmd(RESTORE_USER_ALL)
time.sleep(0.3)

release()
print("\nDone.")
