"""
Quick NVM check and try different timing approaches.
Based on forum post: timing between commands is critical (0.3-1s delays)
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

TEST_VOUT = 0x0200  # 1.0V

print("="*60)
print("TIMING-FOCUSED NVM STORE TEST")
print("="*60)

# Check initial
restore()
initial = read_reg(0x21)
print(f"\nNVM Value: 0x{initial:04X} ({initial/512:.3f}V)")

# Test 1: Clear WRITE_PROTECT, then STORE with long delay
print("\n[1] Clear WRITE_PROTECT + STORE + very long wait...")
write_reg(0x10, 0x00, 1)  # Clear WRITE_PROTECT
time.sleep(0.5)
write_reg(0x21, TEST_VOUT)  # Set new voltage
print(f"    Set VOUT to 0x{TEST_VOUT:04X}")
time.sleep(0.5)
print("    Sending STORE (0x15)...")
send_byte(0x15)
print("    Waiting 3 seconds for EEPROM write...")
time.sleep(3.0)

restore()
v = read_reg(0x21)
print(f"    Result after RESTORE: 0x{v:04X}")

# Test 2: Try different wr_len values for STORE command
print("\n[2] Testing different STORE packet formats...")
write_reg(0x21, TEST_VOUT)

for wr_len in range(0, 6):
    cmd = [0x10, ADDR, wr_len, 0x00, 0x15]
    resp = send(cmd)
    print(f"    wr_len={wr_len}: {cmd} -> {resp}")
    time.sleep(0.5)

time.sleep(2.0)
restore()
v = read_reg(0x21)
print(f"    After all formats: 0x{v:04X}")

# Test 3: Send STORE to different addresses (broadcast?)
print("\n[3] Testing broadcast STORE (address 0x00)...")
write_reg(0x21, TEST_VOUT)
cmd = [0x10, 0x00, 0x01, 0x00, 0x15]  # Broadcast address
resp = send(cmd)
print(f"    Broadcast STORE: {resp}")
time.sleep(2.0)
restore()
v = read_reg(0x21)
print(f"    After broadcast STORE: 0x{v:04X}")

# Test 4: Try with OPERATION cycle
print("\n[4] Testing OPERATION off -> STORE -> OPERATION on...")
write_reg(0x21, TEST_VOUT)
write_reg(0x01, 0x00, 1)  # OPERATION off
time.sleep(0.5)
send_byte(0x15)  # STORE
time.sleep(2.0)
write_reg(0x01, 0x80, 1)  # OPERATION on
time.sleep(0.5)
restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Test 5: Try MFR_SPECIFIC commands that might be STORE
print("\n[5] Testing MFR commands as potential STORE...")
mfr_store_candidates = [0x17, 0x18, 0x19, 0x1A, 0xD0, 0xD1, 0xE0]
write_reg(0x21, TEST_VOUT)

for cmd in mfr_store_candidates:
    send_byte(cmd)
    time.sleep(0.5)

time.sleep(2.0)
restore()
v = read_reg(0x21)
print(f"    After MFR commands: 0x{v:04X}")

# Test 6: Check for CRC/checksum requirement
# Some devices need a CRC byte in the command
print("\n[6] Testing STORE with extra data bytes...")
write_reg(0x21, TEST_VOUT)

# Try different payload lengths
for extra in [[], [0x00], [0x00, 0x00], [0xFF], [0x15], [0x01]]:
    cmd = [0x10, ADDR, 0x01 + len(extra), 0x00, 0x15] + extra
    resp = send(cmd)
    print(f"    {cmd} -> {resp}")
    time.sleep(0.3)

time.sleep(2.0)
restore()
v = read_reg(0x21)
print(f"    After extra data tests: 0x{v:04X}")

# Final check
print("\n" + "="*60)
print("FINAL RESULT")
print("="*60)
restore()
final = read_reg(0x21)
print(f"NVM Value: 0x{final:04X} ({final/512:.3f}V)")
if final == TEST_VOUT:
    print("\n*** SUCCESS! ***")
else:
    print(f"\nStill original value 0x{initial:04X}")
