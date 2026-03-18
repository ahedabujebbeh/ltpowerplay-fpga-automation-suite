"""
IMPORTANT: USB device may need to be physically unplugged and replugged!

This script tests the key insights from the MPM3695-10 forum post:
1. Standard STORE_USER_ALL (0x15) may not be supported
2. Need specific MFR register sequence (like E7h pattern)
3. Require delays of 0.3-1 second between commands
4. VIN must be adequate
5. WRITE_PROTECT must be cleared first

For Vishay SiC450, we need to discover:
- What MFR register(s) trigger EEPROM write
- What values/sequence to write
"""
import usb.core
import usb.backend.libusb1
import time
import sys

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"

def connect():
    backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
    dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
    if not dev:
        return None
    try:
        dev.set_configuration()
    except:
        pass
    try:
        dev.set_interface_altsetting(0, 2)
    except:
        return None
    return dev

EP_OUT, EP_IN, ADDR = 0x02, 0x81, 0x14

def send(dev, data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_reg(dev, reg, length=2):
    r = send(dev, [0x10, ADDR, 0x01, length, reg])
    if r and len(r) >= 2 + length and r[1] == 0x00:
        if length == 1:
            return r[2]
        return r[2] | (r[3] << 8)
    return None

def write_reg(dev, reg, value, length=2):
    if length == 1:
        cmd = [0x10, ADDR, 0x02, 0x00, reg, value & 0xFF]
    else:
        cmd = [0x10, ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    return send(dev, cmd)

def send_byte(dev, reg):
    return send(dev, [0x10, ADDR, 0x01, 0x00, reg])

def restore(dev):
    send_byte(dev, 0x16)
    time.sleep(0.2)

DELAY = 0.5  # 500ms delay between commands
TEST_VOUT = 0x0200

print("="*60)
print("COMPREHENSIVE NVM STORE TEST")
print("Based on MPM3695-10 MTP Programming insights")
print("="*60)

print("\nConnecting to device...")
dev = connect()
if not dev:
    print("ERROR: Device not found or not responding!")
    print("Please unplug and replug the USB device, then try again.")
    sys.exit(1)

print("Connected OK")

# Read current state
restore(dev)
initial = read_reg(dev, 0x21)
print(f"\nCurrent NVM VOUT: 0x{initial:04X} ({initial/512:.3f}V)")

# Read key MFR registers
print("\nReading key MFR registers...")
mfr_regs = {
    0xD5: "MFR_MODE",
    0xDF: "MFR_UNKNOWN_DF",
    0xE5: "MFR_E5",
    0xE6: "MFR_E6",
    0xE7: "MFR_E7",
    0xFA: "EEPROM_PASSWORD",
}
for reg, name in mfr_regs.items():
    val = read_reg(dev, reg)
    print(f"  0x{reg:02X} ({name}): 0x{val:04X if val else 'None'}")

# ===== TEST SERIES =====

print("\n" + "="*60)
print("TEST 1: Standard STORE with long delay")
print("="*60)

write_reg(dev, 0x10, 0x00, 1)  # Clear WRITE_PROTECT
time.sleep(DELAY)
write_reg(dev, 0x21, TEST_VOUT)
print(f"  Set VOUT = 0x{TEST_VOUT:04X}")
time.sleep(DELAY)
print("  Sending STORE (0x15)...")
send_byte(dev, 0x15)
print("  Waiting 3 seconds...")
time.sleep(3.0)

restore(dev)
v = read_reg(dev, 0x21)
print(f"  Result: 0x{v:04X} {'SUCCESS!' if v == TEST_VOUT else ''}")

# Test 2: Try different MFR unlock sequences
print("\n" + "="*60)
print("TEST 2: MFR unlock sequences")
print("="*60)

# Based on forum post, some devices need unlock -> store -> lock
unlock_sequences = [
    ("0xFA = 0x0000 (clear password)", 0xFA, 0x0000),
    ("0xFA = 0x5A5A", 0xFA, 0x5A5A),
    ("0xFA = 0xA5A5", 0xFA, 0xA5A5),
    ("0xD5 = 0x0001 (MFR mode)", 0xD5, 0x0001),
    ("0xE7 = 0x0001", 0xE7, 0x0001),
]

for name, reg, val in unlock_sequences:
    print(f"\n  Trying {name}...")
    
    write_reg(dev, 0x10, 0x00, 1)  # Clear WP
    time.sleep(DELAY)
    write_reg(dev, 0x21, TEST_VOUT)
    time.sleep(DELAY)
    write_reg(dev, reg, val)  # Unlock
    time.sleep(DELAY)
    send_byte(dev, 0x15)  # STORE
    time.sleep(2.0)  # Long wait for EEPROM
    
    restore(dev)
    v = read_reg(dev, 0x21)
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS! Found sequence: {name} ***")
        break

# Test 3: Try E7h sequence like MPM3695-10
print("\n" + "="*60)
print("TEST 3: E7h MTP-style sequence")
print("="*60)

e7_sequences = [
    [(0xE7, 0x2800), (0xE7, 0x1800), (0xE7, 0x4800)],  # MPS pattern
    [(0xE7, 0x0028), (0xE7, 0x0018), (0xE7, 0x0048)],  # Byte-swapped
    [(0xE7, 0x0001), (0xE7, 0x0002), (0xE7, 0x0003)],  # Simple increment
]

for seq in e7_sequences:
    print(f"\n  Trying E7 sequence: {[(hex(v), hex(d)) for v, d in seq]}")
    
    write_reg(dev, 0x10, 0x00, 1)
    time.sleep(DELAY)
    write_reg(dev, 0x21, TEST_VOUT)
    time.sleep(DELAY)
    
    for reg, val in seq:
        write_reg(dev, reg, val)
        time.sleep(DELAY)
    
    time.sleep(2.0)
    restore(dev)
    v = read_reg(dev, 0x21)
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS! ***")
        break

# Test 4: Double/Triple STORE with delays
print("\n" + "="*60)
print("TEST 4: Multiple STORE commands")
print("="*60)

for num_stores in [2, 3, 5]:
    print(f"\n  Trying {num_stores}x STORE with 1s delays...")
    
    write_reg(dev, 0x10, 0x00, 1)
    time.sleep(DELAY)
    write_reg(dev, 0x21, TEST_VOUT)
    time.sleep(DELAY)
    
    for i in range(num_stores):
        send_byte(dev, 0x15)
        time.sleep(1.0)
    
    restore(dev)
    v = read_reg(dev, 0x21)
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS! ***")
        break

# Final summary
print("\n" + "="*60)
print("FINAL RESULT")
print("="*60)
restore(dev)
final = read_reg(dev, 0x21)
print(f"NVM Value: 0x{final:04X} ({final/512:.3f}V)")
if final == TEST_VOUT:
    print("\n*** NVM PROGRAMMING SUCCESSFUL! ***")
else:
    print(f"\nStill original value: 0x{initial:04X}")
    print("\nNext steps to try:")
    print("1. Install Bus Hound and capture PowerUP traffic")
    print("2. Check Vishay SiC450 datasheet for MFR EEPROM commands")
    print("3. Contact Vishay for NVM programming documentation")
