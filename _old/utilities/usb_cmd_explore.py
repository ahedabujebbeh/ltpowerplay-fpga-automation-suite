"""
Deep dive into potential STORE mechanisms:
1. USB Control transfers (vendor-specific)
2. Different USB command bytes (not just 0x10)
3. Multi-stage write sequence
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

try:
    dev.set_configuration()
except:
    pass
dev.set_interface_altsetting(0, 2)

EP_OUT, EP_IN, ADDR = 0x02, 0x81, 0x14

def send(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_reg(reg, length=2):
    r = send([0x10, ADDR, 0x01, length, reg])
    if r and len(r) >= 2 + length and r[1] == 0x00:
        if length == 1:
            return r[2]
        return r[2] | (r[3] << 8)
    return None

def write_reg(reg, value, length=2):
    if length == 1:
        cmd = [0x10, ADDR, 0x02, 0x00, reg, value & 0xFF]
    else:
        cmd = [0x10, ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    return send(cmd)

def send_byte(reg):
    return send([0x10, ADDR, 0x01, 0x00, reg])

def restore():
    send_byte(0x16)
    time.sleep(0.2)

TEST_VOUT = 0x0200

print("="*60)
print("USB COMMAND EXPLORATION")
print("="*60)

restore()
initial = read_reg(0x21)
print(f"Initial NVM: 0x{initial:04X}")

# Exploration 1: Try different USB command bytes (first byte)
print("\n[1] Testing different USB command bytes...")
write_reg(0x21, TEST_VOUT)

usb_cmds = [0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x20, 0x30]
for usb_cmd in usb_cmds:
    # Try sending STORE via different USB commands
    cmd = [usb_cmd, ADDR, 0x01, 0x00, 0x15]  # PMBus STORE
    try:
        resp = send(cmd)
        print(f"    USB cmd 0x{usb_cmd:02X}: {cmd} -> {resp}")
    except Exception as e:
        print(f"    USB cmd 0x{usb_cmd:02X}: ERROR - {e}")
    time.sleep(0.2)

time.sleep(1.0)
restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Exploration 2: Try block write command
# SMBus Block Write format might be needed
print("\n[2] Testing SMBus Block Write format for STORE...")
write_reg(0x21, TEST_VOUT)

# Block write: [I2C_addr, reg, length, data...]
# Via VCB: [0x10, addr, ???, ???, reg, length, data...]
block_writes = [
    [0x10, ADDR, 0x02, 0x00, 0x15, 0x00],        # Block write with length=0
    [0x10, ADDR, 0x03, 0x00, 0x15, 0x00, 0x00],  # Block write with 2 zeros
    [0x10, ADDR, 0x04, 0x00, 0x15, 0x02, 0x00, 0x02],  # More complex
]
for cmd in block_writes:
    resp = send(cmd)
    print(f"    {cmd} -> {resp}")
    time.sleep(0.3)

time.sleep(1.0)
restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Exploration 3: Try USB Control Transfer for special commands
print("\n[3] Testing USB Control Transfers...")
try:
    # bmRequestType: 0x40 = vendor, device, OUT
    # bmRequestType: 0xC0 = vendor, device, IN
    for bRequest in [0x01, 0x02, 0x10, 0x15, 0x20]:
        try:
            # OUT transfer with STORE-like data
            data = bytes([ADDR, 0x15])  # Address + STORE cmd
            result = dev.ctrl_transfer(0x40, bRequest, 0, 0, data, 1000)
            print(f"    Ctrl OUT req=0x{bRequest:02X}: sent {len(data)} bytes")
        except Exception as e:
            print(f"    Ctrl OUT req=0x{bRequest:02X}: {e}")
        
        try:
            # IN transfer
            result = dev.ctrl_transfer(0xC0, bRequest, 0, 0, 64, 1000)
            print(f"    Ctrl IN req=0x{bRequest:02X}: {list(result)[:8]}")
        except Exception as e:
            pass
except Exception as e:
    print(f"    Control transfers: {e}")

# Exploration 4: Look at VCB packet format more carefully
# Maybe STORE needs a specific VCB wrapper
print("\n[4] VCB EEPROM-specific commands...")
write_reg(0x21, TEST_VOUT)

# Try VCB commands that might trigger EEPROM operations
# Based on the packet structure: [USB_CMD, I2C_ADDR, WR_LEN, RD_LEN, ...]
# Maybe there's a VCB-specific EEPROM command

# Try command 0x11 (might be EEPROM-related?)
vcb_cmds = [
    [0x11, 0x00],                           # Simple cmd 0x11
    [0x11, ADDR],                           # cmd 0x11 with address
    [0x11, ADDR, 0x15],                     # cmd 0x11 + STORE
    [0x11, ADDR, 0x01, 0x00, 0x15],         # cmd 0x11, standard format
    [0x12, ADDR, 0x01, 0x00, 0x15],         # cmd 0x12
    [0x13, ADDR, 0x01, 0x00, 0x15],         # cmd 0x13
]

for cmd in vcb_cmds:
    resp = send(cmd)
    print(f"    {cmd} -> {resp}")
    time.sleep(0.2)

time.sleep(1.0)
restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Exploration 5: Maybe there's a "commit" or "apply" sequence needed
print("\n[5] Testing commit/apply sequences...")
write_reg(0x21, TEST_VOUT)

# Clear write protect
write_reg(0x10, 0x00, 1)
time.sleep(0.5)

# Send STORE
send_byte(0x15)
time.sleep(0.5)

# Try various "commit" signals
commits = [
    ([0x10, ADDR, 0x01, 0x00, 0x01], "Soft reset"),  # Some kind of reset
    ([0x10, ADDR, 0x02, 0x00, 0x01, 0x80], "OPERATION=0x80"),  # Turn on
    ([0x10, ADDR, 0x02, 0x00, 0x01, 0x00], "OPERATION=0x00"),  # Turn off
    ([0x10, 0x00, 0x00, 0x00], "Broadcast empty"),
]

for cmd, desc in commits:
    resp = send(cmd)
    print(f"    {desc}: {resp}")
    time.sleep(0.3)

time.sleep(1.0)
restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Final
print("\n" + "="*60)
print("FINAL")
print("="*60)
restore()
final = read_reg(0x21)
print(f"NVM: 0x{final:04X} ({final/512:.3f}V)")
