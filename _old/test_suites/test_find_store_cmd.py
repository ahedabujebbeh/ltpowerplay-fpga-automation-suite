"""
Try ALL possible STORE commands (0x11-0x1F range)
Since RESTORE was 0x16 instead of 0x12, STORE might also be different.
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
    status = resp[0] if resp else 0xFF
    return status == 0x10, resp.hex() if resp else "None"

# ============================================================

RESTORE_USER_ALL = 0x16  # Known working
CLEAR_FAULTS = 0x03

VALUE_TO_STORE = 0x019F
VALUE_TO_OVERWRITE = 0x01DD

print("="*70)
print("SEARCHING FOR CORRECT STORE COMMAND")
print("="*70)

connect()

# Get current NVM value
send_command(RESTORE_USER_ALL)
time.sleep(0.3)
nvm_original = read_reg(0x21)
print(f"\nNVM currently contains: 0x{nvm_original:04X}")
print(f"Value to store: 0x{VALUE_TO_STORE:04X}")
print("\nTrying all possible STORE commands in range 0x10-0x1F...\n")

# Try each possible STORE command
found = False
for store_cmd in range(0x10, 0x20):
    # Write the value
    write_reg(0x21, VALUE_TO_STORE)
    time.sleep(0.05)
    
    # Clear faults
    send_command(CLEAR_FAULTS)
    time.sleep(0.1)
    
    # Try store
    ok, resp = send_command(store_cmd)
    time.sleep(1.0)  # Wait for NVM
    
    # Overwrite RAM
    write_reg(0x21, VALUE_TO_OVERWRITE)
    time.sleep(0.05)
    
    # Restore from NVM
    send_command(RESTORE_USER_ALL)
    time.sleep(0.3)
    
    # Check result
    after = read_reg(0x21)
    success = (after == VALUE_TO_STORE)
    
    status_str = "*** SUCCESS! ***" if success else ""
    ack_str = "ACK" if ok else "NAK"
    print(f"  0x{store_cmd:02X}: {ack_str} resp={resp[:8]}... -> 0x{after:04X} {status_str}")
    
    if success:
        print(f"\n*** FOUND WORKING STORE COMMAND: 0x{store_cmd:02X} ***")
        found = True
        break

# Also try MFR range 0xF0-0xFF
if not found:
    print("\nTrying MFR range 0xF0-0xFF...")
    for store_cmd in range(0xF0, 0x100):
        write_reg(0x21, VALUE_TO_STORE)
        time.sleep(0.05)
        send_command(CLEAR_FAULTS)
        time.sleep(0.1)
        
        ok, resp = send_command(store_cmd)
        time.sleep(1.0)
        
        write_reg(0x21, VALUE_TO_OVERWRITE)
        time.sleep(0.05)
        send_command(RESTORE_USER_ALL)
        time.sleep(0.3)
        
        after = read_reg(0x21)
        success = (after == VALUE_TO_STORE)
        
        if ok:  # Only print if command acknowledged
            print(f"  0x{store_cmd:02X}: resp={resp[:8]}... -> 0x{after:04X} {'*** SUCCESS! ***' if success else ''}")
        
        if success:
            print(f"\n*** FOUND WORKING STORE COMMAND: 0x{store_cmd:02X} ***")
            found = True
            break

if not found:
    print("\n" + "="*70)
    print("NO WORKING STORE COMMAND FOUND")
    print("="*70)
    print("""
All commands tested but none stored to NVM.
The device may need a special sequence or have NVM write protection.

Since the device was previously programmed (NVM has 0x019A),
the STORE function does work - just not with the commands we're sending.

RECOMMENDATION:
1. Capture USB traffic from PowerUP when it does "Store User All"
2. Check if there's a GUI-specific sequence
""")

# Restore original NVM value
print("\nRestoring from NVM...")
send_command(RESTORE_USER_ALL)
time.sleep(0.3)
final = read_reg(0x21)
print(f"Final value: 0x{final:04X}")

release()
print("\nDone.")
