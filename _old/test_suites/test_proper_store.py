"""
Proper STORE test with correct response parsing
Response format: [status_low, status_high, data...]
Status 0x0010 or 0x1000 = success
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
    
    try:
        dev.reset()
        time.sleep(0.5)
    except:
        pass
    
    try:
        dev.set_configuration()
    except:
        pass
    
    try:
        usb.util.claim_interface(dev, 0)
    except:
        pass
    
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
    time.sleep(0.2)
    
    # Flush
    try:
        dev.read(EP_IN, 64, timeout=100)
    except:
        pass

def release():
    global dev
    if dev:
        try:
            usb.util.release_interface(dev, 0)
            usb.util.dispose_resources(dev)
        except:
            pass
        dev = None

def send_recv(data, read_len=64):
    """Send and receive, returns raw response"""
    dev.write(EP_OUT, bytes(data), timeout=1000)
    time.sleep(0.02)
    return bytes(dev.read(EP_IN, read_len, timeout=1000))

def parse_response(resp):
    """Parse response: first 2 bytes = status, rest = data"""
    if len(resp) < 2:
        return None, None
    status = resp[0] | (resp[1] << 8)
    data = resp[2:] if len(resp) > 2 else b''
    return status, data

def read_reg(reg, length=2):
    """Read a PMBus register"""
    data = [0x10, I2C_ADDR, 0x01, length, reg]
    resp = send_recv(data)
    status, reg_data = parse_response(resp)
    
    if status != 0x0010:
        return None
    
    if length == 1 and len(reg_data) >= 1:
        return reg_data[0]
    elif length == 2 and len(reg_data) >= 2:
        return reg_data[0] | (reg_data[1] << 8)
    return None

def write_reg(reg, value, length=2):
    """Write a PMBus register"""
    if length == 2:
        data = [0x10, I2C_ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    else:
        data = [0x10, I2C_ADDR, 0x02, 0x00, reg, value & 0xFF]
    resp = send_recv(data)
    status, _ = parse_response(resp)
    return status == 0x0010

def send_command(cmd):
    """Send a PMBus send-byte command (like STORE, RESTORE)"""
    data = [0x10, I2C_ADDR, 0x01, 0x00, cmd]
    resp = send_recv(data)
    status, _ = parse_response(resp)
    return status == 0x0010

# ============================================================

print("="*70)
print("PROPER STORE TEST (with correct response parsing)")
print("="*70)

connect()

# Read initial value
print("\n[1] Reading current values...")
vout_cmd = read_reg(0x21)  # VOUT_COMMAND
vout_mode = read_reg(0x20, 1)  # VOUT_MODE
status_byte = read_reg(0x78, 1)  # STATUS_BYTE

print(f"    VOUT_COMMAND = 0x{vout_cmd:04X}" if vout_cmd else "    VOUT_COMMAND: Failed")
print(f"    VOUT_MODE    = 0x{vout_mode:02X}" if vout_mode else "    VOUT_MODE: Failed")
print(f"    STATUS_BYTE  = 0x{status_byte:02X}" if status_byte else "    STATUS_BYTE: Failed")

# Factory value is 0x019A, so let's check what we have
initial_val = vout_cmd
if initial_val == 0x01A0:
    print("\n    Value is 0x01A0 (not factory default)")
    print("    This might be from a previous test...")
elif initial_val == 0x019A:
    print("\n    Value is factory default 0x019A")

# Let's first try to RESTORE to see what's in NVM
print("\n[2] Testing RESTORE_USER_ALL to see what's in NVM...")
restore_ok = send_command(0x12)  # RESTORE_USER_ALL
time.sleep(0.3)
print(f"    RESTORE_USER_ALL: {'OK' if restore_ok else 'Failed'}")

vout_after_restore = read_reg(0x21)
print(f"    VOUT_COMMAND after RESTORE = 0x{vout_after_restore:04X}" if vout_after_restore else "    Failed")

print(f"\n    NVM appears to contain: 0x{vout_after_restore:04X}")

# Now write a clearly different value
test_val = 0x019F  # 0.81V from the config file
print(f"\n[3] Writing test value 0x{test_val:04X} to RAM...")
ok = write_reg(0x21, test_val)
print(f"    Write result: {'OK' if ok else 'Failed'}")
time.sleep(0.1)

verify = read_reg(0x21)
print(f"    Verify: VOUT_COMMAND = 0x{verify:04X}" if verify else "    Failed")

if verify != test_val:
    print("    ERROR: RAM write didn't work!")
    release()
    exit(1)

# Now try STORE_USER_ALL
print("\n[4] Sending STORE_USER_ALL (0x15)...")
store_ok = send_command(0x15)
print(f"    STORE_USER_ALL: {'OK' if store_ok else 'Failed'}")

# Wait for NVM write
print("    Waiting 1 second for NVM write...")
time.sleep(1.0)

# Read to verify RAM still has value
verify2 = read_reg(0x21)
print(f"    After STORE, VOUT_COMMAND = 0x{verify2:04X}" if verify2 else "    Failed")

# Now the real test - RESTORE and check
print("\n[5] Testing if STORE worked - doing RESTORE_USER_ALL...")
restore2_ok = send_command(0x12)
print(f"    RESTORE_USER_ALL: {'OK' if restore2_ok else 'Failed'}")
time.sleep(0.3)

final_val = read_reg(0x21)
print(f"    After RESTORE, VOUT_COMMAND = 0x{final_val:04X}" if final_val else "    Failed")

# Check if it worked
if final_val == test_val:
    print("\n" + "="*70)
    print("SUCCESS!!! STORE_USER_ALL WORKED!")
    print("="*70)
    print(f"Value 0x{test_val:04X} was stored to NVM and restored correctly!")
else:
    print("\n" + "="*70)
    print("STORE DID NOT WORK")
    print("="*70)
    print(f"Expected: 0x{test_val:04X}")
    print(f"Got:      0x{final_val:04X}")
    
    # Let's try some other approaches
    print("\n[6] Trying alternative approaches...")
    
    # Maybe need to set WRITE_PROTECT first
    print("\n    Trying with WRITE_PROTECT = 0x00...")
    write_reg(0x10, 0x00, length=1)  # Disable write protect
    time.sleep(0.1)
    
    # Re-write the test value
    write_reg(0x21, test_val)
    time.sleep(0.1)
    
    # Try STORE again
    store_ok = send_command(0x15)
    print(f"    STORE: {'OK' if store_ok else 'Failed'}")
    time.sleep(1.0)
    
    # Restore and check
    send_command(0x12)
    time.sleep(0.3)
    check = read_reg(0x21)
    print(f"    After RESTORE: 0x{check:04X}" if check else "    Failed")
    
    if check == test_val:
        print("\n*** WRITE_PROTECT was the issue! ***")
    else:
        # Try MFR store
        print("\n    Trying MFR STORE commands...")
        
        # Re-write
        write_reg(0x21, test_val)
        time.sleep(0.1)
        
        for mfr_cmd in [0xF0, 0xFC]:
            print(f"\n    Trying MFR 0x{mfr_cmd:02X}...")
            ok = send_command(mfr_cmd)
            print(f"    Command: {'OK' if ok else 'Failed'}")
            time.sleep(1.0)
            
            send_command(0x12)  # RESTORE
            time.sleep(0.3)
            check = read_reg(0x21)
            print(f"    After RESTORE: 0x{check:04X}" if check else "    Failed")
            
            if check == test_val:
                print(f"\n*** MFR COMMAND 0x{mfr_cmd:02X} WORKS! ***")
                break

# Restore to factory-ish value
print("\n[7] Restoring to 0x019A (factory)...")
write_reg(0x21, 0x019A)
final_check = read_reg(0x21)
print(f"    Final: VOUT_COMMAND = 0x{final_check:04X}" if final_check else "    Failed")

release()
print("\nDone.")
