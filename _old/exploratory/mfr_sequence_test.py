"""
Try MFR-specific NVM programming sequence like MPM3695-10 uses.
Instead of STORE_USER_ALL (0x15), some devices need a special 
register sequence like: E7h(2800h) → E7h(1800h) → E7h(4800h)

Let's scan for similar patterns on the SiC450!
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

def read_vout():
    v = read_reg(0x21)
    return v if v else 0

TEST_VOUT = 0x0200  # 1.0V
DELAY = 0.5  # 500ms between commands as recommended

print("="*60)
print("MFR-SPECIFIC NVM PROGRAMMING SEQUENCE TEST")
print("="*60)

initial = read_vout()
print(f"\nInitial VOUT (NVM): 0x{initial:04X}")

# First, scan MFR registers to see what's there
print("\n[1] Reading MFR registers (0xD0-0xFF)...")
mfr_regs = {}
for reg in range(0xD0, 0x100):
    val = read_reg(reg)
    if val is not None:
        mfr_regs[reg] = val
        if val != 0xFFFF and val != 0x0000:  # Interesting values
            print(f"    0x{reg:02X} = 0x{val:04X}")

# === APPROACH 1: Try 0xE7 register like MPM3695-10 ===
print("\n[2] Trying 0xE7 sequence (like MPM3695-10)...")
write_reg(0x21, TEST_VOUT)
print(f"    Wrote VOUT = 0x{TEST_VOUT:04X}")

# Try the MPS-style sequence: E7h(2800h) → E7h(1800h) → E7h(4800h)
sequences_to_try = [
    ("E7h MPS-style", [(0xE7, 0x2800), (0xE7, 0x1800), (0xE7, 0x4800)]),
    ("E7h reverse", [(0xE7, 0x4800), (0xE7, 0x1800), (0xE7, 0x2800)]),
    ("E7h alt values", [(0xE7, 0x0028), (0xE7, 0x0018), (0xE7, 0x0048)]),
]

for name, seq in sequences_to_try:
    write_reg(0x21, TEST_VOUT)
    print(f"\n    Trying {name}...")
    for reg, val in seq:
        resp = write_reg(reg, val)
        print(f"      Write 0x{reg:02X} = 0x{val:04X} -> {resp}")
        time.sleep(DELAY)
    
    time.sleep(0.5)
    restore()
    v = read_vout()
    print(f"    After RESTORE: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS with {name}! ***")
        break

# === APPROACH 2: Try other MFR registers with sequences ===
print("\n[3] Trying other MFR register sequences...")

# Common MFR registers that might control NVM
mfr_candidates = [0xD0, 0xD1, 0xD5, 0xE0, 0xE1, 0xF0, 0xFA, 0xFB, 0xFC]

for mfr_reg in mfr_candidates:
    write_reg(0x21, TEST_VOUT)
    
    # Try a programming sequence with this register
    # Pattern: unlock -> program -> lock
    print(f"\n    Testing MFR 0x{mfr_reg:02X} sequence...")
    
    # Read original value
    orig = read_reg(mfr_reg)
    if orig is None:
        continue
    
    # Try unlock-store-lock pattern
    unlock_vals = [0x0001, 0x00FF, 0xFF00, 0xFFFF, 0x5A5A, 0xA5A5]
    
    for unlock in unlock_vals:
        write_reg(0x21, TEST_VOUT)
        write_reg(mfr_reg, unlock)
        time.sleep(DELAY)
        send_byte(0x15)  # STORE
        time.sleep(DELAY)
        write_reg(mfr_reg, orig)  # Restore original
        time.sleep(0.2)
        
        restore()
        v = read_vout()
        if v == TEST_VOUT:
            print(f"    *** SUCCESS: MFR 0x{mfr_reg:02X} = 0x{unlock:04X} before STORE! ***")
            break

# === APPROACH 3: Try command sequences with delays ===
print("\n[4] Trying STORE with long delays...")
write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)  # Clear WRITE_PROTECT
time.sleep(DELAY)

# Send STORE multiple times with delays
for i in range(3):
    print(f"    STORE attempt {i+1}...")
    send_byte(0x15)
    time.sleep(1.0)  # Full second delay

restore()
v = read_vout()
print(f"    After 3x STORE with delays: 0x{v:04X}")

# === APPROACH 4: Try Vishay-specific registers ===
print("\n[5] Trying Vishay-specific sequences...")

# From the .sicConfig file we saw registers like:
# VDRV_OFFSET_GAIN, EEPROM_PASSWORD, MFR_BASE_ADDRESS, etc.
# Let's try EEPROM_PASSWORD-like registers

write_reg(0x21, TEST_VOUT)

# Try writing to various MFR registers before STORE
vishay_sequences = [
    # (description, [(reg, value), ...], store_cmd)
    ("EEPROM unlock 0x5A5A", [(0xFA, 0x5A5A)], 0x15),
    ("EEPROM unlock 0xA5A5", [(0xFA, 0xA5A5)], 0x15),
    ("EEPROM unlock 0x0000", [(0xFA, 0x0000)], 0x15),
    ("MFR_OP_MODE enable", [(0xD5, 0x01)], 0x15),
    ("MFR sequence D0-D1", [(0xD0, 0x01), (0xD1, 0x01)], 0x15),
]

for desc, writes, store_cmd in vishay_sequences:
    write_reg(0x21, TEST_VOUT)
    print(f"\n    Trying: {desc}")
    
    for reg, val in writes:
        write_reg(reg, val)
        time.sleep(DELAY)
    
    send_byte(store_cmd)
    time.sleep(1.0)
    
    restore()
    v = read_vout()
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS with {desc}! ***")
        break

# === FINAL CHECK ===
print("\n" + "="*60)
print("FINAL RESULT")
print("="*60)
restore()
final = read_vout()
print(f"NVM Value: 0x{final:04X} ({final/512:.3f}V)")

if final == TEST_VOUT:
    print("\n*** NVM PROGRAMMING SUCCESSFUL! ***")
else:
    print(f"\nStill original: 0x{initial:04X}")
