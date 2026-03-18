"""
Debug NVM store - try all possible command formats
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

# Set a distinct test value
TEST_VAL = 0x019F  # 0.81V

print("\n" + "="*60)
print("DEBUGGING NVM STORE COMMAND")
print("="*60)

# First, write the test value
print(f"\n[1] Writing VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Confirmed: 0x{rb:04X}")

print("\n[2] Trying different STORE command formats...")

# Try all possible formats for command 0x15
formats = [
    ("write_len=1, rd_len=0", [0x10, 0x14, 0x01, 0x00, 0x15]),
    ("write_len=0, rd_len=0", [0x10, 0x14, 0x00, 0x00, 0x15]),
    ("write_len=1, rd_len=1", [0x10, 0x14, 0x01, 0x01, 0x15]),
    ("just reg byte (4 bytes)", [0x10, 0x14, 0x01, 0x15]),
    ("cmd 0x20 style", [0x20, 0x14, 0x15]),
    ("cmd 0x20 w/ data", [0x20, 0x14, 0x15, 0x00]),
]

for name, cmd in formats:
    print(f"\n    {name}:")
    print(f"    Cmd: {[hex(x) for x in cmd]}")
    resp = prog.sic450.bridge.transfer(cmd, timeout=3000)
    print(f"    Resp: {resp.hex() if resp else 'NONE'}")
    time.sleep(0.3)

# Test if RESTORE brings back the test value or original
print("\n[3] Testing if any format worked with RESTORE_USER_ALL...")

# Change value temporarily
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
time.sleep(0.1)
temp = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Changed to: 0x{temp:04X}")

# Restore
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After RESTORE: 0x{restored:04X}")

if restored == TEST_VAL:
    print(f"\n    ✓ Store worked! Value restored to 0x{TEST_VAL:04X}")
else:
    print(f"\n    ✗ Store failed. Got 0x{restored:04X}, expected 0x{TEST_VAL:04X}")

print("\n[4] Checking if there's a USER page or MFR command...")
# Some devices use manufacturer-specific commands

# Try reading MFR_OP_MODE
mfr = prog.sic450.read_byte(0xD0)
print(f"    MFR_OP_MODE (0xD0): 0x{mfr:02X}" if mfr else "    MFR_OP_MODE: failed")

# Try some other potential NVM commands
other_cmds = [
    (0x11, "STORE_DEFAULT_ALL"),
    (0x12, "RESTORE_DEFAULT_ALL"),
    (0x13, "STORE_USER_CODE?"),
    (0x14, "???"),
    (0xF0, "MFR_STORE?"),
    (0xF1, "MFR_STORE2?"),
]

print("\n    Trying other potential store commands:")
for cmd, name in other_cmds:
    resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, cmd], timeout=1000)
    status = resp.hex() if resp else "NONE"
    # Check if response indicates success (0x10, 0x00) or error
    if resp and len(resp) >= 2:
        if resp[0] == 0x10 and resp[1] == 0x00:
            result = "OK"
        else:
            result = f"Error? {resp[1]:02X}"
    else:
        result = "???"
    print(f"    0x{cmd:02X} ({name}): {status} - {result}")

prog.disconnect()
