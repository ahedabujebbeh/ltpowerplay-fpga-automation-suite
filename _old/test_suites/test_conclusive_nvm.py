"""
CONCLUSIVE NVM TEST

This script will:
1. Write a known value
2. Store to NVM
3. Write a DIFFERENT value to RAM
4. Restore from NVM
5. Check if original value came back

This tests NVM without requiring power cycle.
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
    if dev is None:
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

def send_recv(data):
    dev.write(EP_OUT, bytes(data), timeout=1000)
    time.sleep(0.02)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def read_reg(reg, length=2):
    resp = send_recv([0x10, I2C_ADDR, 0x01, length, reg])
    # Response: [status_lo, status_hi, data...]
    if len(resp) >= 4 and length == 2:
        return resp[2] | (resp[3] << 8)
    elif len(resp) >= 3 and length == 1:
        return resp[2]
    return None

def write_reg(reg, value, length=2):
    if length == 2:
        data = [0x10, I2C_ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    else:
        data = [0x10, I2C_ADDR, 0x02, 0x00, reg, value & 0xFF]
    resp = send_recv(data)
    return resp[0] == 0x10 if resp else False

def send_cmd(cmd):
    resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, cmd])
    return resp[0] == 0x10 if resp else False

# ============================================================

print("="*70)
print("CONCLUSIVE NVM STORE TEST")
print("="*70)

connect()

VALUE_A = 0x019F  # First test value
VALUE_B = 0x01A5  # Second test value (clearly different)

print(f"\nTest values: A = 0x{VALUE_A:04X}, B = 0x{VALUE_B:04X}")

# Read initial
initial = read_reg(0x21)
print(f"\n[1] Initial VOUT_COMMAND = 0x{initial:04X}")

# Step 1: Write VALUE_A to RAM
print(f"\n[2] Write VALUE_A (0x{VALUE_A:04X}) to RAM...")
write_reg(0x21, VALUE_A)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    Read back: 0x{check:04X}")
assert check == VALUE_A, f"RAM write failed! Got {check:04X}"

# Step 2: STORE to NVM
print(f"\n[3] STORE_USER_ALL...")
ok = send_cmd(0x15)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(1.0)  # Wait for NVM write

# Step 3: Write VALUE_B to RAM (overwrites RAM but not NVM)
print(f"\n[4] Write VALUE_B (0x{VALUE_B:04X}) to RAM (should overwrite RAM only)...")
write_reg(0x21, VALUE_B)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    Read back: 0x{check:04X}")
assert check == VALUE_B, f"RAM write failed! Got {check:04X}"
print(f"    RAM now has VALUE_B (0x{VALUE_B:04X})")

# Step 4: RESTORE from NVM
print(f"\n[5] RESTORE_USER_ALL (should restore VALUE_A from NVM)...")
ok = send_cmd(0x12)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.5)

# Step 5: Check what we got
restored = read_reg(0x21)
print(f"\n[6] After RESTORE: VOUT_COMMAND = 0x{restored:04X}")

print("\n" + "="*70)
if restored == VALUE_A:
    print("SUCCESS!!! NVM STORE IS WORKING!")
    print(f"VALUE_A (0x{VALUE_A:04X}) was stored to NVM and successfully restored!")
    print("The power supply configuration WILL persist after power cycle!")
elif restored == VALUE_B:
    print("NVM STORE FAILED!")
    print("Value stayed at VALUE_B - RESTORE didn't change anything.")
    print("This means NVM is either write-protected or store isn't working.")
else:
    print(f"UNEXPECTED RESULT!")
    print(f"Got 0x{restored:04X}, expected VALUE_A (0x{VALUE_A:04X}) or VALUE_B (0x{VALUE_B:04X})")
print("="*70)

# Cleanup - restore initial value
print(f"\n[7] Restoring initial value 0x{initial:04X}...")
write_reg(0x21, initial)
final = read_reg(0x21)
print(f"    Final: 0x{final:04X}")

release()
print("\nDone.")
