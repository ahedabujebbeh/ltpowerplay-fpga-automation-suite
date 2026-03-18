"""
Robust NVM test with proper device initialization.
"""
import usb.core
import usb.backend.libusb1
import time

def init_device():
    global dev
    LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
    backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
    dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
    
    if not dev:
        print("ERROR: Device not found!")
        return False
    
    # Reset and reconfigure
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
        dev.set_interface_altsetting(0, 2)
    except Exception as e:
        print(f"Alt setting error: {e}")
        return False
    
    return True

dev = None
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

# Initialize
print("Initializing device...")
if not init_device():
    print("Failed to initialize!")
    exit(1)

print("Device initialized OK")

TEST_VOUT = 0x0200

# Quick test
restore()
initial = read_reg(0x21)
print(f"\nCurrent NVM: 0x{initial:04X} ({initial/512:.3f}V)")

# Test: STORE with rd_len variations
print("\n=== STORE with rd_len variations ===")
write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)
time.sleep(0.2)

for rd_len in range(0, 5):
    cmd = [0x10, ADDR, 0x01, rd_len, 0x15]
    resp = send(cmd)
    print(f"  rd_len={rd_len}: {cmd} -> {resp}")
    time.sleep(0.3)

time.sleep(1.0)
restore()
v = read_reg(0x21)
print(f"  After test: 0x{v:04X}")

# Test: Different STORE commands (0x15, 0x11, 0x13, 0x17)
print("\n=== Different PMBus STORE commands ===")
for store_cmd in [0x11, 0x13, 0x15, 0x17]:
    write_reg(0x21, TEST_VOUT)
    write_reg(0x10, 0x00, 1)
    time.sleep(0.3)
    
    resp = send_byte(store_cmd)
    print(f"  STORE 0x{store_cmd:02X}: {resp}")
    time.sleep(1.5)
    
    restore()
    v = read_reg(0x21)
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS with 0x{store_cmd:02X}! ***")
        break

# Test: Password register before STORE
print("\n=== Password unlock attempts ===")
passwords = [(0xFA, 0x0000), (0xFA, 0x5A5A), (0xFA, 0xA5A5)]
for reg, pwd in passwords:
    write_reg(0x21, TEST_VOUT)
    write_reg(0x10, 0x00, 1)
    time.sleep(0.2)
    write_reg(reg, pwd)
    time.sleep(0.5)
    send_byte(0x15)
    time.sleep(1.5)
    
    restore()
    v = read_reg(0x21)
    print(f"  Password 0x{pwd:04X}: Result 0x{v:04X}")
    if v == TEST_VOUT:
        print("  *** SUCCESS! ***")
        break

# Final
print("\n" + "="*50)
restore()
final = read_reg(0x21)
print(f"FINAL NVM: 0x{final:04X} ({final/512:.3f}V)")
