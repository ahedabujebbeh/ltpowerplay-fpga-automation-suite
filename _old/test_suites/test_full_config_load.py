"""
Load the FULL config file, then Clear Faults, then Store User All

Maybe the device needs ALL registers written from the config, not just VOUT_COMMAND.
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

def write_block(reg, data_bytes):
    """Write block data to a register"""
    wr_len = 1 + len(data_bytes)  # cmd + data
    pkt = [0x10, I2C_ADDR, wr_len, 0x00, reg] + list(data_bytes)
    resp = send_recv(pkt)
    return resp[0] == 0x10 if resp else False

def send_command(cmd):
    resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, cmd])
    return resp[0] == 0x10 if resp else False

def parse_sicconfig(filepath):
    """Parse a .sicConfig file and return register writes"""
    registers = []
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Parse format: CMD: 0xXX - NAME
    #               DATA: 0xXX 0xXX ...
    pattern = r'CMD:\s*(0x[0-9A-Fa-f]+)\s*-\s*(\w+)\s*DATA:\s*((?:0x[0-9A-Fa-f]+\s*)+)'
    
    for match in re.finditer(pattern, content):
        cmd = int(match.group(1), 16)
        name = match.group(2)
        data_str = match.group(3)
        data_bytes = [int(x, 16) for x in data_str.split()]
        registers.append((cmd, name, data_bytes))
    
    return registers

# ============================================================

print("="*70)
print("LOAD FULL CONFIG -> CLEAR FAULTS -> STORE USER ALL")
print("="*70)

# Load and parse the config file
config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V81_AHED.sicConfig"
print(f"\nLoading config: {config_path}")

try:
    registers = parse_sicconfig(config_path)
    print(f"Found {len(registers)} registers to write")
except Exception as e:
    print(f"Error loading config: {e}")
    print("\nTrying to read config file directly...")
    with open(config_path, 'r') as f:
        print(f.read()[:2000])
    exit(1)

connect()

# Read initial VOUT_COMMAND
print("\n[1] Initial state...")
vout_initial = read_reg(0x21)
print(f"    VOUT_COMMAND = 0x{vout_initial:04X}" if vout_initial else "    Failed")

# Step 1: Load ALL registers from config
print(f"\n[2] LOADING CONFIG ({len(registers)} registers)...")
for cmd, name, data in registers:
    if len(data) == 1:
        ok = write_reg(cmd, data[0], length=1)
    elif len(data) == 2:
        val = data[0] | (data[1] << 8)
        ok = write_reg(cmd, val, length=2)
    else:
        ok = write_block(cmd, data)
    
    status = "OK" if ok else "FAIL"
    print(f"    0x{cmd:02X} {name}: {[f'0x{b:02X}' for b in data]} - {status}")
    time.sleep(0.02)

# Verify VOUT_COMMAND changed
vout_after_load = read_reg(0x21)
print(f"\n    VOUT_COMMAND after load = 0x{vout_after_load:04X}" if vout_after_load else "    Failed")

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

# VERIFY by writing different value then restoring
print("\n[5] VERIFICATION...")
test_val = 0x01AA  # Clearly different
write_reg(0x21, test_val)
time.sleep(0.1)
check = read_reg(0x21)
print(f"    Wrote 0x{test_val:04X}, read back 0x{check:04X}")

print("\n[6] RESTORE_USER_ALL...")
ok = send_command(0x12)
print(f"    Result: {'OK' if ok else 'Failed'}")
time.sleep(0.5)

final = read_reg(0x21)
print(f"    After RESTORE: 0x{final:04X}")

print("\n" + "="*70)
if final == vout_after_load:
    print("SUCCESS!!! FULL CONFIG LOAD + STORE WORKED!")
    print(f"NVM now contains the config value 0x{vout_after_load:04X}")
elif final == test_val:
    print("STORE STILL FAILED")
    print("RESTORE didn't change the value back")
else:
    print(f"Got 0x{final:04X}, expected config value 0x{vout_after_load:04X}")
print("="*70)

release()
print("\nDone.")
