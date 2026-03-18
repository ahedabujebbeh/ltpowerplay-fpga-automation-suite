"""
Focused NVM programming test with proper timing.
Key insights from MPM3695-10 forum:
1. Need delays (0.3-1s) between commands
2. Standard 0x15 may not work - device may have MFR-specific command
3. Need to clear WRITE_PROTECT first

Let's also search for Vishay-specific MFR_STORE commands.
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

print("="*60)
print("FOCUSED NVM PROGRAMMING TEST")
print("="*60)

initial = read_vout()
print(f"\nInitial VOUT (from NVM after RESTORE): 0x{initial:04X}")

# First scan for potential STORE commands (0x10-0x1F range)
print("\n[1] Testing PMBus commands in STORE range (0x10-0x1F)...")
# 0x10 = WRITE_PROTECT
# 0x11 = STORE_DEFAULT_ALL (some devices)
# 0x12 = RESTORE_DEFAULT_ALL
# 0x13 = STORE_DEFAULT_CODE (some devices)
# 0x14 = RESTORE_DEFAULT_CODE
# 0x15 = STORE_USER_ALL
# 0x16 = RESTORE_USER_ALL (CONFIRMED WORKING!)
# 0x17 = STORE_USER_CODE (some devices)
# 0x18 = RESTORE_USER_CODE (some devices)

potential_store_cmds = [0x11, 0x13, 0x15, 0x17, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F]

for cmd in potential_store_cmds:
    write_reg(0x21, TEST_VOUT)
    write_reg(0x10, 0x00, 1)  # Clear WRITE_PROTECT
    time.sleep(0.1)
    
    resp = send_byte(cmd)
    print(f"    Cmd 0x{cmd:02X}: Response = {resp}")
    time.sleep(1.0)  # Wait for potential EEPROM write
    
    restore()
    v = read_vout()
    if v == TEST_VOUT:
        print(f"    *** SUCCESS with command 0x{cmd:02X}! ***")
        break

# Now test if STORE needs a specific sequence
print("\n[2] Testing STORE with pre/post conditions...")

tests = [
    # (name, pre_commands, store_cmd, post_commands)
    ("STORE 0x15 only (1s delay)", [], 0x15, []),
    ("STORE 0x11 only", [], 0x11, []),
    ("Clear WP, STORE 0x15, wait 2s", [(0x10, 0x00, 1)], 0x15, []),
    ("OPERATION off, STORE, OPERATION on", [(0x01, 0x00, 1)], 0x15, [(0x01, 0x80, 1)]),
]

for name, pre, store_cmd, post in tests:
    print(f"\n    Testing: {name}")
    write_reg(0x21, TEST_VOUT)
    
    for p in pre:
        write_reg(p[0], p[1], p[2])
        time.sleep(0.3)
    
    time.sleep(0.5)
    send_byte(store_cmd)
    time.sleep(2.0)  # Long wait for EEPROM
    
    for p in post:
        write_reg(p[0], p[1], p[2])
        time.sleep(0.3)
    
    restore()
    v = read_vout()
    print(f"    Result: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS! ***")
        break

# Check if there's an EEPROM status or busy register
print("\n[3] Checking for EEPROM status registers...")
# Some devices have an MFR register that shows EEPROM busy status
status_regs = [0xD5, 0xDF, 0xE5, 0xE6, 0xE7]
for reg in status_regs:
    val = read_reg(reg)
    print(f"    MFR 0x{reg:02X} = 0x{val:04X if val else 'None'}")

# Try writing EEPROM control register (0xE7 or similar)
print("\n[4] Testing Vishay EEPROM control patterns...")

# 0xE6 = 0x1203 and 0xE5 = 0x0003 - these might be EEPROM related
# Let's try modifying them

write_reg(0x21, TEST_VOUT)
write_reg(0x10, 0x00, 1)
time.sleep(0.3)

# Try setting E6/E7 to trigger EEPROM write
print("\n    Trying E6/E7 control sequence...")
write_reg(0xE6, 0x1200)  # Might enable EEPROM write
time.sleep(0.5)
send_byte(0x15)
time.sleep(1.0)
write_reg(0xE6, 0x1203)  # Restore
time.sleep(0.5)

restore()
v = read_vout()
print(f"    After E6 modification: 0x{v:04X}")

# Try writing to D5 (might be MFR_MODE register)
print("\n[5] Testing MFR_MODE (0xD5) patterns...")
write_reg(0x21, TEST_VOUT)

for mode in [0x0000, 0x0001, 0x0002, 0x0004, 0x0008, 0x0010]:
    write_reg(0xD5, mode)
    time.sleep(0.3)
    send_byte(0x15)
    time.sleep(1.0)
    write_reg(0xD5, 0x0004)  # Restore original
    time.sleep(0.2)
    
    restore()
    v = read_vout()
    print(f"    D5=0x{mode:04X} -> After RESTORE: 0x{v:04X}")
    if v == TEST_VOUT:
        print(f"    *** SUCCESS! ***")
        break

# Final summary
print("\n" + "="*60)
restore()
final = read_vout()
print(f"FINAL: NVM = 0x{final:04X} ({final/512:.3f}V)")
