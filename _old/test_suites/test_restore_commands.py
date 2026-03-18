"""
Debug: Check if RESTORE commands actually do anything at all.
Maybe the issue is RESTORE not working, not STORE.

PMBus defines:
- RESTORE_DEFAULT_ALL (0x12) - Restore from default NVM
- STORE_USER_ALL (0x15) - Store to user NVM  
- RESTORE_USER_ALL (0x16) - Restore from user NVM

We might have been using wrong restore command!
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
    print(f"      Response: {resp.hex()}")
    return resp[0] == 0x10 if resp else False

# ============================================================

print("="*70)
print("DEBUG: Testing ALL Restore/Store commands")
print("="*70)

# PMBus store/restore commands
CMDS = {
    0x10: "RESTORE_DEFAULT_ALL",
    0x11: "STORE_DEFAULT_ALL", 
    0x12: "RESTORE_USER_ALL",
    0x13: "STORE_USER_ALL (OLD 0x13?)",
    0x14: "STORE_DEFAULT_CODE",
    0x15: "STORE_USER_ALL",
    0x16: "RESTORE_USER_ALL (ALT?)",
}

connect()

# Read current value
initial = read_reg(0x21)
print(f"\n[1] Current VOUT_COMMAND = 0x{initial:04X}")

# Try each RESTORE command to see what values they give
print("\n[2] Testing what each RESTORE command does...")

test_values_before = {}
for cmd in [0x10, 0x12, 0x16]:
    name = CMDS.get(cmd, f"CMD 0x{cmd:02X}")
    print(f"\n  Sending {name} (0x{cmd:02X})...")
    
    # First set a known different value
    write_reg(0x21, 0x01AA)
    time.sleep(0.1)
    before = read_reg(0x21)
    
    # Send restore
    ok = send_command(cmd)
    time.sleep(0.5)
    
    # Read after
    after = read_reg(0x21)
    changed = "CHANGED!" if after != before else "no change"
    print(f"      Before: 0x{before:04X}, After: 0x{after:04X} - {changed}")
    test_values_before[cmd] = after

print("\n" + "="*70)
print("[3] Now testing STORE sequence with CORRECT restore command")
print("="*70)

# Determine which restore actually works
working_restore = None
for cmd, after_val in test_values_before.items():
    # If restore changed the value from 0x01AA, it's working
    if after_val != 0x01AA:
        working_restore = cmd
        print(f"\n  Found working RESTORE: 0x{cmd:02X} ({CMDS.get(cmd, '?')})")
        break

if working_restore is None:
    print("\n  WARNING: No RESTORE command seems to work!")
    print("  All RESTORE commands left value at 0x01AA")
    
    # Maybe the device already has 0x01AA in NVM?
    print("\n  Checking if 0x01AA is actually stored in NVM...")
    print("  (If device was just programmed, it might actually have this value)")

# Try the full store sequence
print("\n[4] Full STORE test...")

VALUE_TO_STORE = 0x019F
VALUE_TO_OVERWRITE = 0x01BB

# Write the value we want to store
print(f"\n  Writing 0x{VALUE_TO_STORE:04X}...")
write_reg(0x21, VALUE_TO_STORE)
time.sleep(0.1)
verify = read_reg(0x21)
print(f"  Verify: 0x{verify:04X}")

# Clear faults
print("\n  Clear faults...")
send_command(0x03)
time.sleep(0.2)

# Try all STORE commands
for store_cmd in [0x15, 0x13, 0x11]:
    print(f"\n  Trying STORE cmd 0x{store_cmd:02X} ({CMDS.get(store_cmd, '?')})...")
    ok = send_command(store_cmd)
    print(f"  Store result: {'OK' if ok else 'Failed'}")
    time.sleep(2.0)
    
    # Overwrite RAM
    write_reg(0x21, VALUE_TO_OVERWRITE)
    time.sleep(0.1)
    check = read_reg(0x21)
    print(f"  RAM overwritten to: 0x{check:04X}")
    
    # Try all restore commands
    for restore_cmd in [0x12, 0x16, 0x10]:
        print(f"\n    Trying RESTORE 0x{restore_cmd:02X}...")
        send_command(restore_cmd)
        time.sleep(0.5)
        restored = read_reg(0x21)
        success = restored == VALUE_TO_STORE
        print(f"    After restore: 0x{restored:04X} - {'SUCCESS!' if success else 'no'}")
        
        if success:
            print(f"\n*** FOUND WORKING COMBO ***")
            print(f"STORE: 0x{store_cmd:02X}")
            print(f"RESTORE: 0x{restore_cmd:02X}")
            break
        
        # Reset for next test
        write_reg(0x21, VALUE_TO_OVERWRITE)
        time.sleep(0.1)

release()
print("\nDone.")
