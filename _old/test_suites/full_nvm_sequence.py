"""
Try the full Vishay SiC450 NVM programming sequence.
According to Vishay documentation, NVM programming may require:
1. Specific unlock sequence
2. Write to RAM
3. STORE_USER_ALL
4. Wait for programming (can take 200-500ms)
5. Verify

Let's also try writing all config registers BEFORE store, 
as the device might need a complete configuration.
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

EP_OUT = 0x02
EP_IN = 0x81
ADDR = 0x14

def send_recv(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_reg(reg, length=2):
    resp = send_recv([0x10, ADDR, 0x01, length, reg])
    if resp and len(resp) >= 2 + length and resp[1] == 0x00:
        if length == 1:
            return resp[2]
        elif length == 2:
            return resp[2] | (resp[3] << 8)
    return None

def write_reg(reg, value, length=2):
    if length == 1:
        cmd = [0x10, ADDR, 0x02, 0x00, reg, value & 0xFF]
    else:
        cmd = [0x10, ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    return send_recv(cmd)

def send_byte(reg):
    """Send-byte command (no data, just register address)"""
    return send_recv([0x10, ADDR, 0x01, 0x00, reg])

def restore():
    send_byte(0x16)  # RESTORE_USER_ALL
    time.sleep(0.2)

print("=== Full SiC450 NVM Programming Test ===\n")

# Read current state
vout = read_reg(0x21)
print(f"Current VOUT: 0x{vout:04X} ({vout/512:.3f}V)")

# Read some config registers
print("\nCurrent configuration:")
regs = {
    0x00: "PAGE",
    0x01: "OPERATION", 
    0x02: "ON_OFF_CONFIG",
    0x10: "WRITE_PROTECT",
    0x20: "VOUT_MODE",
    0x21: "VOUT_COMMAND",
    0x24: "VOUT_MAX",
    0x40: "VOUT_OV_FAULT_LIMIT",
    0x44: "VOUT_UV_FAULT_LIMIT",
    0xD0: "MFR_D0",
    0xD1: "MFR_D1",
}

for reg, name in regs.items():
    val = read_reg(reg)
    if val is not None:
        print(f"  {name} (0x{reg:02X}): 0x{val:04X}")

# === Try the full programming sequence ===
print("\n" + "="*50)
print("ATTEMPTING FULL NVM PROGRAMMING SEQUENCE")
print("="*50)

TEST_VOUT = 0x0200  # 1.0V

# Step 1: Ensure WRITE_PROTECT is cleared
print("\n[1] Clearing WRITE_PROTECT...")
write_reg(0x10, 0x00, 1)  # WRITE_PROTECT = 0
time.sleep(0.05)
print(f"    WRITE_PROTECT = 0x{read_reg(0x10, 1):02X}")

# Step 2: Set PAGE to 0 (main output)
print("\n[2] Setting PAGE to 0...")
write_reg(0x00, 0x00, 1)  # PAGE = 0
time.sleep(0.05)

# Step 3: Write the test voltage
print(f"\n[3] Writing VOUT_COMMAND = 0x{TEST_VOUT:04X}...")
write_reg(0x21, TEST_VOUT)
time.sleep(0.05)
vout = read_reg(0x21)
print(f"    Read back: 0x{vout:04X}")

# Step 4: Try different STORE approaches
print("\n[4] Attempting STORE to NVM...")

store_methods = [
    # Method A: Send-byte STORE_USER_ALL (standard PMBus)
    ("Send-byte 0x15", lambda: send_byte(0x15)),
    
    # Method B: Write-byte with 0x00 data
    ("Write-byte 0x15 data=0x00", lambda: send_recv([0x10, ADDR, 0x02, 0x00, 0x15, 0x00])),
    
    # Method C: Write with PAGE number as data
    ("Write 0x15 data=PAGE(0)", lambda: send_recv([0x10, ADDR, 0x02, 0x00, 0x15, 0x00])),
    
    # Method D: USB command 0x11 (seemed special)
    ("USB 0x11 + 0x15", lambda: send_recv([0x11, ADDR, 0x01, 0x00, 0x15])),
    
    # Method E: Two-step - STORE_DEFAULT first, then STORE_USER
    ("STORE_DEFAULT then STORE_USER", lambda: [send_byte(0x11), time.sleep(0.1), send_byte(0x15)]),
]

for name, method in store_methods:
    print(f"\n    Trying: {name}")
    write_reg(0x21, TEST_VOUT)  # Re-write test value
    time.sleep(0.05)
    
    result = method()
    print(f"    Response: {result}")
    
    # Wait for NVM write (can take up to 500ms)
    time.sleep(0.5)
    
    # Verify by restoring and reading
    restore()
    vout = read_reg(0x21)
    print(f"    After RESTORE: 0x{vout:04X}")
    
    if vout == TEST_VOUT:
        print("    *** SUCCESS! ***")
        break
    else:
        print(f"    Failed - got 0x{vout:04X} instead of 0x{TEST_VOUT:04X}")

# Final check
print("\n" + "="*50)
print("FINAL VERIFICATION")
print("="*50)
restore()
vout = read_reg(0x21)
print(f"Final VOUT after RESTORE: 0x{vout:04X} ({vout/512:.3f}V)")

if vout == TEST_VOUT:
    print("\n*** NVM PROGRAMMING SUCCESSFUL! ***")
else:
    print(f"\nNVM still contains: 0x{vout:04X}")
    print("The STORE command is not persisting to NVM.")

print("\nDone.")
