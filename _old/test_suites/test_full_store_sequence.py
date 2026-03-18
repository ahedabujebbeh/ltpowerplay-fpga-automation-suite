"""
Test STORE with the complete PowerUP sequence
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if not dev:
    print("ERROR: Device not found!")
    exit(1)

try:
    dev.set_configuration()
except:
    pass
dev.set_interface_altsetting(0, 2)

EP_OUT, EP_IN, ADDR = 0x02, 0x81, 0x14

def send(data, timeout=1000):
    hex_str = ' '.join(f'{b:02X}' for b in data)
    print(f"  TX: {hex_str}")
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        resp = list(dev.read(EP_IN, 64, timeout))
        print(f"  RX: {' '.join(f'{b:02X}' for b in resp[:6])}")
        return resp
    except:
        print("  RX: timeout")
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

def restore():
    send([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.3)

print("="*60)
print("TESTING COMPLETE POWERUP STORE SEQUENCE")
print("="*60)

# Read current NVM value
print("\n1. Restore from NVM...")
restore()
initial = read_reg(0x21)
print(f"   NVM VOUT: 0x{initial:04X} ({initial/512:.3f}V)")

# Set a different value
test_val = 0x0190 if initial != 0x0190 else 0x01A0
print(f"\n2. Write test value 0x{test_val:04X}...")
write_reg(0x21, test_val)

# Verify
verify = read_reg(0x21)
print(f"   Verify: 0x{verify:04X}")

# NOW THE COMPLETE POWERUP SEQUENCE
print("\n3. PowerUP pre-STORE sequence:")
print("   Step 1: Write 0x0F to OPERATION (REG 0x03)")
send([0x10, ADDR, 0x02, 0x00, 0x03, 0x0F])
time.sleep(0.1)

print("   Step 2: Write MFR unlock to REG 0xDB")
send([0x10, ADDR, 0x05, 0x00, 0xDB, 0x02, 0x34, 0x12, 0x3F])
time.sleep(0.1)

print("   Step 3: STORE_USER_ALL with 0x6D password")
send([0x10, ADDR, 0x02, 0x00, 0x15, 0x6D])
time.sleep(2.0)

# Restore and verify
print("\n4. Restore and verify...")
restore()
final = read_reg(0x21)
print(f"   Final VOUT: 0x{final:04X} ({final/512:.3f}V)")

print("\n" + "="*60)
if final == test_val:
    print("SUCCESS! NVM PROGRAMMED CORRECTLY!")
else:
    print(f"FAILED - Expected 0x{test_val:04X}, got 0x{final:04X}")
print("="*60)
