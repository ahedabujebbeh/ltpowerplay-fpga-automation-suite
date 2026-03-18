"""
Test the CORRECT sequence: Load Config -> Clear Faults -> Store User All

The user confirmed:
1. Device was previously programmed to 0.8V (0x019A) - this IS a programmed value, not factory
2. The correct procedure is: Load Config, Clear Faults, THEN Store User All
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
    """Send a PMBus command (like CLEAR_FAULTS, STORE_USER_ALL)"""
    resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, cmd])
    return resp[0] == 0x10 if resp else False

# ============================================================

print("="*70)
print("TEST: Load Config -> Clear Faults -> Store User All")
print("="*70)

connect()

# PMBus commands
CLEAR_FAULTS = 0x03
STORE_USER_ALL = 0x15
RESTORE_USER_ALL = 0x12

VALUE_A = 0x019F  # New value (0.81V)
VALUE_B = 0x01A5  # Different value for verification

# Read initial state
print("\n[1] Initial state...")
vout = read_reg(0x21)
status_byte = read_reg(0x78, 1)
status_word = read_reg(0x79, 2)
status_vout = read_reg(0x7A, 1)
status_cml = read_reg(0x7E, 1)

print(f"    VOUT_COMMAND = 0x{vout:04X}")
print(f"    STATUS_BYTE  = 0x{status_byte:02X}" if status_byte is not None else "    STATUS_BYTE: N/A")
print(f"    STATUS_WORD  = 0x{status_word:04X}" if status_word is not None else "    STATUS_WORD: N/A")
print(f"    STATUS_VOUT  = 0x{status_vout:02X}" if status_vout is not None else "    STATUS_VOUT: N/A")
print(f"    STATUS_CML   = 0x{status_cml:02X}" if status_cml is not None else "    STATUS_CML: N/A")

# Step 1: "Load Config" - Write VALUE_A 
print(f"\n[2] LOAD CONFIG: Writing 0x{VALUE_A:04X} to VOUT_COMMAND...")
ok = write_reg(0x21, VALUE_A)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.1)
check = read_reg(0x21)
print(f"    Verify: 0x{check:04X}")

# Step 2: CLEAR FAULTS
print("\n[3] CLEAR FAULTS (0x03)...")
ok = send_command(CLEAR_FAULTS)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.1)

# Check status after clear
status_byte = read_reg(0x78, 1)
print(f"    STATUS_BYTE after clear = 0x{status_byte:02X}" if status_byte is not None else "    STATUS_BYTE: N/A")

# Step 3: STORE USER ALL
print("\n[4] STORE_USER_ALL (0x15)...")
ok = send_command(STORE_USER_ALL)
print(f"    Result: {'OK' if ok else 'Failed'}")
print("    Waiting 2 seconds for NVM write...")
time.sleep(2.0)

# Verify by writing different value then restoring
print(f"\n[5] VERIFICATION: Write different value 0x{VALUE_B:04X}...")
write_reg(0x21, VALUE_B)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    RAM now has: 0x{check:04X}")

print("\n[6] RESTORE_USER_ALL (0x12) to verify NVM content...")
ok = send_command(RESTORE_USER_ALL)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.5)

final = read_reg(0x21)
print(f"    After RESTORE: 0x{final:04X}")

print("\n" + "="*70)
if final == VALUE_A:
    print("SUCCESS!!! STORE WORKED!")
    print(f"Value 0x{VALUE_A:04X} was stored to NVM and restored correctly!")
    print("The sequence Load Config -> Clear Faults -> Store User All WORKS!")
elif final == VALUE_B:
    print("STORE STILL FAILED")
    print("Value stayed at VALUE_B - RESTORE didn't restore from NVM")
    print("\nLet me try a few more things...")
else:
    print(f"UNEXPECTED: Got 0x{final:04X}")
print("="*70)

# If it failed, try additional approaches
if final != VALUE_A:
    print("\n[7] Trying: Clear Faults TWICE then Store...")
    
    # Write value
    write_reg(0x21, VALUE_A)
    time.sleep(0.1)
    
    # Clear faults twice
    send_command(CLEAR_FAULTS)
    time.sleep(0.2)
    send_command(CLEAR_FAULTS)
    time.sleep(0.2)
    
    # Store
    send_command(STORE_USER_ALL)
    time.sleep(2.0)
    
    # Test
    write_reg(0x21, VALUE_B)
    time.sleep(0.1)
    send_command(RESTORE_USER_ALL)
    time.sleep(0.5)
    check = read_reg(0x21)
    print(f"    After double-clear STORE: 0x{check:04X} - {'SUCCESS!' if check == VALUE_A else 'Failed'}")
    
    if check != VALUE_A:
        print("\n[8] Trying: OPERATION OFF, Clear Faults, Store, OPERATION ON...")
        
        # Turn off
        write_reg(0x01, 0x00, length=1)  # OPERATION = OFF
        time.sleep(0.2)
        
        # Write value
        write_reg(0x21, VALUE_A)
        time.sleep(0.1)
        
        # Clear faults
        send_command(CLEAR_FAULTS)
        time.sleep(0.2)
        
        # Store
        send_command(STORE_USER_ALL)
        time.sleep(2.0)
        
        # Turn back on
        write_reg(0x01, 0x80, length=1)  # OPERATION = ON
        time.sleep(0.2)
        
        # Test
        write_reg(0x21, VALUE_B)
        time.sleep(0.1)
        send_command(RESTORE_USER_ALL)
        time.sleep(0.5)
        check = read_reg(0x21)
        print(f"    After OFF/Store/ON: 0x{check:04X} - {'SUCCESS!' if check == VALUE_A else 'Failed'}")

# Restore to original
print("\n[9] Restoring to 0x019A...")
write_reg(0x21, 0x019A)
final = read_reg(0x21)
print(f"    Final: 0x{final:04X}")

release()
print("\nDone.")
