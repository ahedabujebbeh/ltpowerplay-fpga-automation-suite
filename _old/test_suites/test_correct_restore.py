"""
CORRECT STORE TEST - Using 0x16 for RESTORE_USER_ALL

Discovery:
- 0x16 = RESTORE_USER_ALL (correct)
- 0x12 = probably RESTORE_DEFAULT_ALL
- NVM currently has 0x019A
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

def send_recv(data, wait_ms=20):
    dev.write(EP_OUT, bytes(data), timeout=1000)
    time.sleep(wait_ms / 1000.0)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def read_reg(reg, length=2):
    resp = send_recv([0x10, I2C_ADDR, 0x01, length, reg])
    if length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    elif length == 1 and len(resp) >= 3:
        return resp[2]
    return None

def write_reg(reg, value, length=2):
    if length == 2:
        data = [0x10, I2C_ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    else:
        data = [0x10, I2C_ADDR, 0x02, 0x00, reg, value & 0xFF]
    resp = send_recv(data)
    return resp[0] == 0x10 if resp else False

def send_command(cmd):
    resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, cmd])
    return resp[0] == 0x10 if resp else False

# ============================================================
# PMBus commands - CORRECTED!
CLEAR_FAULTS = 0x03
STORE_USER_ALL = 0x15
RESTORE_USER_ALL = 0x16  # CORRECTED! Not 0x12!
# ============================================================

print("="*70)
print("CORRECT STORE TEST - Using 0x16 for RESTORE_USER_ALL")
print("="*70)

connect()

# Check current NVM content
print("\n[1] Check current NVM content...")
restore_ok = send_command(RESTORE_USER_ALL)
time.sleep(0.5)
nvm_value = read_reg(0x21)
print(f"    NVM contains: 0x{nvm_value:04X} (this is the 0.8V config)")

# Set up test
VALUE_TO_STORE = 0x019F  # 0.81V
VALUE_TO_OVERWRITE = 0x01CC  # Clearly different

# Write value to store
print(f"\n[2] Write value to store: 0x{VALUE_TO_STORE:04X}...")
write_reg(0x21, VALUE_TO_STORE)
time.sleep(0.1)
verify = read_reg(0x21)
print(f"    Verify: 0x{verify:04X}")

# Clear faults
print("\n[3] Clear faults...")
send_command(CLEAR_FAULTS)
time.sleep(0.2)

# STORE USER ALL
print("\n[4] STORE_USER_ALL (0x15)...")
ok = send_command(STORE_USER_ALL)
print(f"    Result: {'OK' if ok else 'Failed'}")
print("    Waiting 3 seconds for NVM write...")
time.sleep(3.0)

# Overwrite RAM with different value
print(f"\n[5] Overwrite RAM with 0x{VALUE_TO_OVERWRITE:04X}...")
write_reg(0x21, VALUE_TO_OVERWRITE)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    RAM now: 0x{check:04X}")

# Restore from user NVM
print("\n[6] RESTORE_USER_ALL (0x16)...")
ok = send_command(RESTORE_USER_ALL)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.5)

# Check result
final = read_reg(0x21)
print(f"\n[7] FINAL CHECK: VOUT_COMMAND = 0x{final:04X}")

print("\n" + "="*70)
if final == VALUE_TO_STORE:
    print("SUCCESS!!! NVM STORE IS WORKING!")
    print(f"Value 0x{VALUE_TO_STORE:04X} was stored and restored correctly!")
    print("")
    print("The correct commands are:")
    print("  STORE_USER_ALL = 0x15")
    print("  RESTORE_USER_ALL = 0x16")
elif final == nvm_value:
    print(f"STORE FAILED - NVM still has old value 0x{nvm_value:04X}")
elif final == VALUE_TO_OVERWRITE:
    print(f"BOTH STORE AND RESTORE FAILED - RAM wasn't touched")
else:
    print(f"UNEXPECTED - got 0x{final:04X}")
print("="*70)

release()
print("\nDone.")
