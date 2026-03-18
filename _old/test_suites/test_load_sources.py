"""
Load config from the Sources: section of .sicConfig file
Then: Clear Faults -> Store User All
"""

import usb.core
import usb.util
import usb.backend.libusb1
import time
import re

VENDOR_ID = 0x205F
PRODUCT_ID = 0x0001
EP_OUT = 0x02
EP_IN = 0x81
I2C_ADDR = 0x14

LIBUSB_PATH = r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"

# PMBus register addresses
PMBUS_REGS = {
    'OPERATION': 0x01,
    'ON_OFF_CONFIG': 0x02,
    'CLEAR_FAULTS': 0x03,
    'WRITE_PROTECT': 0x10,
    'STORE_USER_ALL': 0x15,
    'RESTORE_USER_ALL': 0x12,
    'VOUT_MODE': 0x20,
    'VOUT_COMMAND': 0x21,
    'VOUT_TRIM': 0x22,
    'VOUT_CAL_OFFSET': 0x23,
    'VOUT_MAX': 0x24,
    'VOUT_MARGIN_HIGH': 0x25,
    'VOUT_MARGIN_LOW': 0x26,
    'VOUT_TRANSITION_RATE': 0x27,
    'VOUT_SCALE_LOOP': 0x29,
    'FREQUENCY_SWITCH': 0x33,
    'VIN_ON': 0x35,
    'VIN_OFF': 0x36,
    'INTERLEAVE': 0x37,
    'IOUT_OC_FAULT_LIMIT': 0x46,
    'IOUT_OC_FAULT_RESPONSE': 0x47,
    'IOUT_OC_WARN_LIMIT': 0x4A,
    'OT_FAULT_LIMIT': 0x4F,
    'OT_FAULT_RESPONSE': 0x50,
    'OT_WARN_LIMIT': 0x51,
    'VIN_OV_FAULT_LIMIT': 0x55,
    'VIN_OV_FAULT_RESPONSE': 0x56,
    'VIN_UV_WARN_LIMIT': 0x58,
    'IIN_OC_WARN_LIMIT': 0x5D,
    'POWER_GOOD_ON': 0x5E,
    'POWER_GOOD_OFF': 0x5F,
    'TON_DELAY': 0x60,
    'TON_RISE': 0x61,
    'TOFF_DELAY': 0x64,
    'TOFF_FALL': 0x65,
    'VOUT_OV_FAULT_LIMIT': 0x40,
    'VOUT_OV_FAULT_RESPONSE': 0x41,
    'VOUT_OV_WARN_LIMIT': 0x42,
    'VOUT_UV_WARN_LIMIT': 0x43,
    'VOUT_UV_FAULT_LIMIT': 0x44,
    'VOUT_UV_FAULT_RESPONSE': 0x45,
    'MFR_REVISION': 0x9B,
    'MFR_OP_MODE': 0xD5,
}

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

def parse_sicconfig(filepath):
    """Parse Sources: section from .sicConfig file"""
    registers = []
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Find the Sources: section
    sources_match = re.search(r'Sources:\s*\n((?:.*\n)*)', content)
    if not sources_match:
        return []
    
    sources_text = sources_match.group(1)
    
    # Parse each line: "  - NAME: 0xVALUE"
    for line in sources_text.split('\n'):
        match = re.match(r'\s*-\s*(\w+):\s*(0x[0-9A-Fa-f]+)', line)
        if match:
            name = match.group(1)
            value = int(match.group(2), 16)
            
            # Get the register address
            if name in PMBUS_REGS:
                reg_addr = PMBUS_REGS[name]
                # Determine length (1 or 2 bytes)
                length = 1 if value <= 0xFF else 2
                registers.append((reg_addr, name, value, length))
    
    return registers

# ============================================================

print("="*70)
print("LOAD CONFIG (Sources section) -> CLEAR FAULTS -> STORE USER ALL")
print("="*70)

# Load the 0V81 config (the different one)
config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V81_AHED.sicConfig"
print(f"\nLoading config: {config_path}")

registers = parse_sicconfig(config_path)
print(f"Found {len(registers)} registers to write:")
for reg_addr, name, value, length in registers:
    print(f"  0x{reg_addr:02X} {name} = 0x{value:04X} ({length} bytes)")

if not registers:
    print("ERROR: No registers found! Checking file...")
    with open(config_path, 'r') as f:
        content = f.read()
    print("\nFile content:")
    print(content)
    exit(1)

connect()

# Read initial state
print("\n[1] Initial state...")
vout_initial = read_reg(0x21)
print(f"    VOUT_COMMAND = 0x{vout_initial:04X}")

# Step 1: Write all registers from config
print(f"\n[2] LOADING {len(registers)} registers from config...")
for reg_addr, name, value, length in registers:
    # Skip command registers
    if name in ['CLEAR_FAULTS', 'STORE_USER_ALL', 'RESTORE_USER_ALL']:
        continue
    
    ok = write_reg(reg_addr, value, length)
    status = "OK" if ok else "FAIL"
    print(f"    0x{reg_addr:02X} {name} = 0x{value:04X} - {status}")
    time.sleep(0.02)

# Verify VOUT_COMMAND
vout_after = read_reg(0x21)
print(f"\n    VOUT_COMMAND after load = 0x{vout_after:04X}")

# Step 2: Clear Faults
print("\n[3] CLEAR FAULTS...")
ok = send_command(0x03)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.2)

# Step 3: Store User All
print("\n[4] STORE_USER_ALL...")
ok = send_command(0x15)
print(f"    Result: {'OK' if ok else 'Failed'}")
print("    Waiting 3 seconds for NVM write...")
time.sleep(3.0)

# Verification
print("\n[5] VERIFICATION: Write different value...")
test_val = 0x01FF
write_reg(0x21, test_val)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    Wrote 0x{test_val:04X}, read 0x{check:04X}")

print("\n[6] RESTORE_USER_ALL...")
ok = send_command(0x12)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.5)

final = read_reg(0x21)
print(f"    After RESTORE: 0x{final:04X}")

print("\n" + "="*70)
if final == vout_after:
    print(f"SUCCESS!!! NVM NOW CONTAINS 0x{vout_after:04X}")
else:
    print(f"STORE FAILED - expected 0x{vout_after:04X}, got 0x{final:04X}")
print("="*70)

release()
print("\nDone.")
