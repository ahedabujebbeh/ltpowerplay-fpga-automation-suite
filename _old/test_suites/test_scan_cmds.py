"""
Scan all USB commands to find NVM store
The bridge might use a completely different command for NVM operations
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

TEST_VAL = 0x019F

print("\n" + "="*60)
print("SCANNING USB COMMANDS FOR NVM STORE")
print("="*60)

# First write our test value
print(f"\nWriting VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"Confirmed: 0x{rb:04X}")

# Try different USB command bytes (not PMBus commands, but bridge commands)
print("\nTrying different bridge commands with STORE_USER_ALL (0x15):")

bridge_cmds = [
    0x10,  # Our known PMBus command
    0x11,  # Maybe different for send-only?
    0x12,
    0x13,
    0x14,
    0x15,
    0x18,
    0x19,
    0x1A,
    0x20,  # We know this returns error
    0x21,
    0x22,
    0x30,
    0x31,
    0x40,
    0x50,
]

for cmd in bridge_cmds:
    # Try: [cmd, addr, wr_len, rd_len, pmbus_cmd]
    data = [cmd, 0x14, 0x01, 0x00, 0x15]
    resp = prog.sic450.bridge.transfer(data, timeout=1000)
    if resp:
        print(f"  CMD 0x{cmd:02X}: {resp.hex()}")
    time.sleep(0.1)

# Maybe NVM store uses a special 2-byte bridge command?
print("\nTrying 2-byte bridge commands:")
for cmd in [0x30, 0x31, 0x40, 0x50, 0x60]:
    data = [cmd, 0x15]  # cmd + PMBus command
    resp = prog.sic450.bridge.transfer(data, timeout=1000)
    if resp:
        print(f"  [0x{cmd:02X}, 0x15]: {resp.hex()}")

# Or maybe needs specific address byte
print("\nTrying with broadcast address (0x00) for STORE:")
resp = prog.sic450.bridge.transfer([0x10, 0x00, 0x01, 0x00, 0x15], timeout=2000)
print(f"  Broadcast STORE: {resp.hex() if resp else 'NONE'}")

# Try very different format - maybe NVM has its own endpoint
print("\nTrying alternate packet formats for STORE_USER_ALL:")
formats = [
    [0x15],  # Just command
    [0x15, 0x14],  # Command + address reversed
    [0x14, 0x15],  # Address + command
    [0x10, 0x15, 0x14, 0x00],  # Reordered
    [0x10, 0x14, 0x15],  # Short form
]
for fmt in formats:
    resp = prog.sic450.bridge.transfer(fmt, timeout=1000)
    print(f"  {[hex(x) for x in fmt]}: {resp.hex() if resp else 'NONE'}")

# Now check if any worked
print("\n" + "="*60)
print("Testing if RESTORE brings back our value...")
print("="*60)

time.sleep(2)

prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
temp = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"Changed to: 0x{temp:04X}")

prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"Restored: 0x{restored:04X}")

if restored == TEST_VAL:
    print(f"\n✓ SUCCESS!")
else:
    print(f"\n✗ Still returning factory default 0x019A")
    print("\nThe NVM store might require:")
    print("1. A proprietary unlock sequence")
    print("2. Use of a different USB interface/endpoint")
    print("3. Special timing or handshaking")
    print("4. The PowerUP software to be running")

prog.disconnect()
