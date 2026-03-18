"""
USB Command 0x11 Investigation
This seems to be a special VCB command that returns different data.
Let's explore what it does and if it can help with STORE.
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
print("USB COMMAND 0x11 DEEP DIVE")
print("="*60)

restore()
initial = read_reg(0x21)
print(f"Initial NVM: 0x{initial:04X}")

# Explore 0x11 command with different parameters
print("\n[1] Exploring 0x11 command variants...")

# Different lengths and parameters
variants = [
    [0x11],
    [0x11, 0x00],
    [0x11, 0x14],  # Our I2C address
    [0x11, 0x00, 0x00],
    [0x11, 0x14, 0x00],
    [0x11, 0x14, 0x15],  # Address + STORE
    [0x11, 0x14, 0x01],
    [0x11, 0x14, 0x01, 0x00],
    [0x11, 0x14, 0x01, 0x00, 0x15],
    [0x11, 0x14, 0x00, 0x00, 0x15],  # wr_len=0, rd_len=0
    [0x11, 0x14, 0x02, 0x00, 0x15],  # wr_len=2
    [0x11, 0x14, 0x03, 0x00, 0x15],  # wr_len=3
]

for v in variants:
    resp = send(v)
    print(f"    {v} -> {resp}")
    time.sleep(0.1)

# Maybe 0x11 is a "config/control" command for the VCB itself
print("\n[2] Exploring 0x11 as VCB control command...")

# The response [17, 0, 4, 0] - maybe byte 2-3 (0x0004) is a mode or config
# Let's try writing to it
control_tests = [
    [0x11, 0x14, 0x01, 0x00, 0x15],  # Current working
    [0x11, 0x00, 0x01, 0x00, 0x15],  # With broadcast address
    [0x11, 0x7C, 0x01, 0x00, 0x15],  # With group address
]

for cmd in control_tests:
    resp = send(cmd)
    print(f"    {cmd} -> {resp}")

# Try 0x11 with various PMBus commands
print("\n[3] Testing 0x11 with different PMBus registers...")
pmbus_regs = [0x00, 0x01, 0x10, 0x15, 0x16, 0x21, 0x46, 0x99]
for reg in pmbus_regs:
    cmd = [0x11, ADDR, 0x01, 0x00, reg]
    resp = send(cmd)
    print(f"    PMBus 0x{reg:02X}: {resp}")

# Check if 0x11 command followed by 0x10 does something special
print("\n[4] Testing 0x11 + 0x10 sequence for STORE...")
write_reg(0x21, TEST_VOUT)

# Maybe we need to "enable" something with 0x11 first
sequences = [
    (
        "0x11 enable then 0x10 STORE",
        [[0x11, ADDR, 0x01, 0x00, 0x00], [0x10, ADDR, 0x01, 0x00, 0x15]]
    ),
    (
        "0x11 with special flag",
        [[0x11, ADDR, 0x02, 0x00, 0x00, 0x01], [0x10, ADDR, 0x01, 0x00, 0x15]]
    ),
    (
        "0x11 EEPROM mode? then STORE",
        [[0x11, ADDR, 0x01, 0x01, 0x00], [0x10, ADDR, 0x01, 0x00, 0x15]]
    ),
]

for name, cmds in sequences:
    write_reg(0x21, TEST_VOUT)
    print(f"\n    {name}:")
    for cmd in cmds:
        resp = send(cmd)
        print(f"      {cmd} -> {resp}")
        time.sleep(0.3)
    
    time.sleep(1.0)
    restore()
    v = read_reg(0x21)
    print(f"      Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print("      *** SUCCESS! ***")
        break

# Try sending STORE with 0x11 instead of 0x10
print("\n[5] Sending STORE via 0x11 command...")
write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)
time.sleep(0.3)

# Try different store approaches with 0x11
stores = [
    [0x11, ADDR, 0x01, 0x00, 0x15],  # Standard format with 0x11
    [0x11, ADDR, 0x02, 0x00, 0x15, 0x00],  # With extra byte
    [0x11, ADDR, 0x00, 0x00, 0x15],  # wr_len=0
]

for cmd in stores:
    resp = send(cmd)
    print(f"    {cmd} -> {resp}")
    time.sleep(1.0)

restore()
v = read_reg(0x21)
print(f"    After 0x11 STORE: 0x{v:04X}")

# Final
print("\n" + "="*60)
print("FINAL")
print("="*60)
restore()
final = read_reg(0x21)
print(f"NVM: 0x{final:04X}")
