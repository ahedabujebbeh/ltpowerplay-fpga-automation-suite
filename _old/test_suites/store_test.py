"""
Test STORE_USER_ALL with many different approaches
Based on: RESTORE=0x16 works, so STORE=0x15 format might be different too
"""
import usb.core
import usb.backend.libusb1
import time
import sys

backend = usb.backend.libusb1.get_backend(
    find_library=lambda x: r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"
)

dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
if not dev:
    print("ERROR: No device")
    sys.exit(1)
print(f"Device found: {hex(dev.idVendor)}:{hex(dev.idProduct)}")

try:
    dev.set_configuration()
except:
    pass
dev.set_interface_altsetting(0, 2)
print("Alt setting 2 OK")

EP_OUT = 0x02
EP_IN = 0x81
ADDR = 0x14
TIMEOUT = 1000

def send_recv(data, timeout=TIMEOUT):
    """Send data and receive response"""
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_reg(reg, length=2):
    """Read a PMBus register"""
    resp = send_recv([0x10, ADDR, 0x01, length, reg])
    if resp and len(resp) >= 2 + length and resp[1] == 0x00:
        return resp[2:2+length]
    return None

def read_vout():
    """Read VOUT_COMMAND and return as voltage"""
    data = read_reg(0x21, 2)
    if data:
        raw = data[0] | (data[1] << 8)
        return raw, raw / 512.0
    return None, None

def write_vout(voltage_v):
    """Write VOUT_COMMAND"""
    raw = int(voltage_v * 512)
    cmd = [0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF]
    send_recv(cmd)

def restore():
    """RESTORE_USER_ALL - we know this works"""
    send_recv([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

def clear_faults():
    """CLEAR_FAULTS"""
    send_recv([0x10, ADDR, 0x01, 0x00, 0x03])
    time.sleep(0.1)

print("\n=== Initial State ===")
raw, v = read_vout()
print(f"Current VOUT: 0x{raw:04X} ({v:.3f}V)")

print("\n=== Test 1: Write then try many STORE formats ===")

# Write a test value
TEST_VOLTAGE = 1.0  # 1.0V = 0x0200
write_vout(TEST_VOLTAGE)
time.sleep(0.1)
raw, v = read_vout()
print(f"After write: 0x{raw:04X} ({v:.3f}V)")

# Try many STORE approaches
store_attempts = [
    # Format: (description, packet)
    ("Send-byte wr=0", [0x10, ADDR, 0x00, 0x00, 0x15]),
    ("Block read wr=1 rd=1", [0x10, ADDR, 0x01, 0x01, 0x15]),
    ("Block read wr=1 rd=2", [0x10, ADDR, 0x01, 0x02, 0x15]),
    ("Write-byte wr=2", [0x10, ADDR, 0x02, 0x00, 0x15, 0x00]),
    ("Write-word wr=3 d=0", [0x10, ADDR, 0x03, 0x00, 0x15, 0x00, 0x00]),
    ("Write-word wr=3 d=1", [0x10, ADDR, 0x03, 0x00, 0x15, 0x01, 0x00]),
    ("Write-word wr=3 d=FF", [0x10, ADDR, 0x03, 0x00, 0x15, 0xFF, 0xFF]),
    ("Short 3-byte", [0x10, ADDR, 0x15]),
    ("Short 4-byte", [0x10, ADDR, 0x15, 0x00]),
    ("USB cmd 0x15 direct", [0x15, ADDR, 0x01, 0x00]),
    ("USB cmd 0x11", [0x11, ADDR, 0x01, 0x00, 0x15]),
    ("USB cmd 0x12", [0x12, ADDR, 0x01, 0x00, 0x15]),
    ("USB cmd 0x20", [0x20, ADDR, 0x15]),
]

for desc, packet in store_attempts:
    print(f"  Trying {desc}... ", end="", flush=True)
    try:
        resp = send_recv(packet, 500)
        print(f"resp={resp[:4] if resp else 'none'}")
    except Exception as e:
        print(f"err: {e}")
    time.sleep(0.3)

# Now restore and check
print("\n=== Restore and check ===")
restore()
raw, v = read_vout()
print(f"After RESTORE: 0x{raw:04X} ({v:.3f}V)")
if raw == 0x0200:
    print("SUCCESS! Value was stored!")
else:
    print(f"Value reverted to NVM value")

print("\n=== Test 2: Try with explicit PAGE and WRITE_PROTECT ===")

# Set PAGE to 0
send_recv([0x10, ADDR, 0x03, 0x00, 0x00, 0x00, 0x00])  # PAGE = 0
time.sleep(0.05)

# Clear WRITE_PROTECT
send_recv([0x10, ADDR, 0x03, 0x00, 0x10, 0x00, 0x00])  # WRITE_PROTECT = 0
time.sleep(0.05)

# Write voltage
write_vout(TEST_VOLTAGE)
time.sleep(0.1)
raw, v = read_vout()
print(f"After setup+write: 0x{raw:04X} ({v:.3f}V)")

# Try the exact same format as RESTORE but with 0x15
print("Trying STORE with same format as working RESTORE...")
resp = send_recv([0x10, ADDR, 0x01, 0x00, 0x15])
print(f"STORE resp: {resp}")
time.sleep(0.5)

# Restore and verify
restore()
raw, v = read_vout()
print(f"After RESTORE: 0x{raw:04X} ({v:.3f}V)")

print("\n=== Test 3: Try with different I2C addresses ===")
# Maybe there's a broadcast address or different address for STORE

for test_addr in [0x14, 0x00, 0x5A, 0x7C]:  # Try different addresses
    print(f"  Trying I2C addr 0x{test_addr:02X}... ", end="", flush=True)
    try:
        resp = send_recv([0x10, test_addr, 0x01, 0x00, 0x15], 300)
        print(f"resp={resp[:4] if resp else 'timeout'}")
    except:
        print("timeout")

print("\n=== Test 4: Search for alternate STORE commands ===")
# Maybe STORE is at a different register like RESTORE was

# First write our test value again
write_vout(TEST_VOLTAGE)

# Try different command codes near 0x15
for cmd in range(0x10, 0x20):
    if cmd in [0x12, 0x15, 0x16]:  # Skip known ones
        continue
    try:
        resp = send_recv([0x10, ADDR, 0x01, 0x00, cmd], 200)
        if resp and resp[1] == 0x00:
            print(f"  Cmd 0x{cmd:02X} accepted")
    except:
        pass
    time.sleep(0.1)

restore()
raw, v = read_vout()
print(f"After trying alt cmds + restore: 0x{raw:04X} ({v:.3f}V)")

print("\n=== Test 5: MFR_SPECIFIC sequence ===")
# Some devices need MFR unlock before NVM write

write_vout(TEST_VOLTAGE)

# Try common unlock sequences
unlock_sequences = [
    ([0x10, ADDR, 0x03, 0x00, 0xD0, 0x9A, 0x00], "MFR_D0=0x9A"),
    ([0x10, ADDR, 0x03, 0x00, 0xD1, 0x00, 0x00], "MFR_D1=0x00"),
    ([0x10, ADDR, 0x03, 0x00, 0xE0, 0xCB, 0x00], "MFR_E0=0xCB"),
    ([0x10, ADDR, 0x03, 0x00, 0xF0, 0x01, 0x00], "MFR_F0=0x01"),
    ([0x10, ADDR, 0x03, 0x00, 0xFA, 0x5A, 0xA5], "MFR_FA=0xA55A"), # Common unlock pattern
    ([0x10, ADDR, 0x03, 0x00, 0xFB, 0x5A, 0xA5], "MFR_FB=0xA55A"),
]

for packet, desc in unlock_sequences:
    try:
        resp = send_recv(packet, 200)
        print(f"  {desc}: {resp[:3] if resp else 'none'}")
    except:
        pass
    time.sleep(0.05)

# Now try STORE
resp = send_recv([0x10, ADDR, 0x01, 0x00, 0x15])
print(f"  STORE after unlock: {resp}")
time.sleep(0.5)

restore()
raw, v = read_vout()
print(f"After MFR unlock + store + restore: 0x{raw:04X} ({v:.3f}V)")

if raw == 0x0200:
    print("\n*** SUCCESS! Found working sequence! ***")
else:
    print("\nStill reverting to NVM value")

print("\nDone.")
