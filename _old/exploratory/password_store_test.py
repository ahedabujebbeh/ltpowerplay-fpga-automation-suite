"""
Try another approach: What if STORE needs a specific EEPROM password?
Also try varying the 4th byte (rd_len position) for STORE.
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
print("STORE WITH rd_len VARIATIONS & PASSWORD")
print("="*60)

restore()
initial = read_reg(0x21)
print(f"Initial NVM: 0x{initial:04X}")

# Test 1: Vary the 4th byte (rd_len?) for STORE command
print("\n[1] STORE with different rd_len values...")
write_reg(0x21, TEST_VOUT)

for rd_len in range(0, 8):
    cmd = [0x10, ADDR, 0x01, rd_len, 0x15]
    resp = send(cmd)
    print(f"    rd_len={rd_len}: {cmd} -> {resp}")
    time.sleep(0.5)

restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Test 2: Try EEPROM password before STORE
# Read the EEPROM_PASSWORD register first
print("\n[2] Reading potential password registers...")
password_regs = [0xFA, 0xFB, 0xFC, 0xDF, 0xE5]
for reg in password_regs:
    val = read_reg(reg)
    print(f"    0x{reg:02X} = 0x{val:04X if val else 'None'}")

# Test 3: Try writing known passwords before STORE
print("\n[3] Testing password + STORE combinations...")
write_reg(0x21, TEST_VOUT)

# Common EEPROM passwords
passwords = [
    (0xFA, 0x0000),   # Clear password
    (0xFA, 0x5A5A),   # Common unlock
    (0xFA, 0xA5A5),   # Alternate unlock
    (0xFA, 0xFFFF),   # All ones
    (0xFA, 0x1234),   # Simple pattern
    (0xDF, 0x01A3),   # Use current value
]

for reg, pwd in passwords:
    write_reg(0x21, TEST_VOUT)
    write_reg(0x10, 0x00, 1)  # Clear write protect
    time.sleep(0.2)
    write_reg(reg, pwd)  # Write password
    time.sleep(0.3)
    send_byte(0x15)  # STORE
    time.sleep(1.5)  # Wait for EEPROM
    
    restore()
    v = read_reg(0x21)
    print(f"    Password 0x{reg:02X}=0x{pwd:04X}: Result 0x{v:04X}")
    if v == TEST_VOUT:
        print("    *** SUCCESS! ***")
        break

# Test 4: Try MFR_MODE with specific values before STORE
print("\n[4] Testing MFR_MODE (0xD5) values before STORE...")
current_d5 = read_reg(0xD5)
print(f"    Current D5: 0x{current_d5:04X}")

# Maybe need to set a mode before STORE
for mode in [0x0000, 0x0001, 0x0003, 0x0007, 0x000F, 0x0100, 0x0200]:
    write_reg(0x21, TEST_VOUT)
    write_reg(0xD5, mode)
    time.sleep(0.3)
    send_byte(0x15)
    time.sleep(1.0)
    write_reg(0xD5, current_d5)  # Restore D5
    
    restore()
    v = read_reg(0x21)
    print(f"    D5=0x{mode:04X}: Result 0x{v:04X}")
    if v == TEST_VOUT:
        print("    *** SUCCESS! ***")
        break

# Test 5: Full sequence like MPM3695-10 (multi-step with delays)
print("\n[5] Multi-step sequence with delays...")
write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)  # Clear WP
time.sleep(1.0)

# Step 1: Some unlock sequence
write_reg(0xFA, 0x0000)
time.sleep(1.0)

# Step 2: STORE
send_byte(0x15)
time.sleep(1.0)

# Step 3: Lock again
write_reg(0xFA, 0x8600)  # Original value
time.sleep(1.0)

restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Test 6: Try double STORE with delay
print("\n[6] Double STORE with 1s delay...")
write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)
time.sleep(0.5)

send_byte(0x15)
time.sleep(1.0)
send_byte(0x15)
time.sleep(1.0)

restore()
v = read_reg(0x21)
print(f"    Result: 0x{v:04X}")

# Final
print("\n" + "="*60)
restore()
final = read_reg(0x21)
print(f"FINAL NVM: 0x{final:04X}")
