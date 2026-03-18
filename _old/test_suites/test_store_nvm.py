"""Test STORE_USER_ALL command formats"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

# Check write protect register
wp = prog.sic450.read_byte(PMBUS_REGS['WRITE_PROTECT'])
print(f"WRITE_PROTECT: 0x{wp:02X}" if wp is not None else "WRITE_PROTECT: read failed")

# Read current VOUT_COMMAND
cur = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"Current VOUT_COMMAND: 0x{cur:04X}")

print("\n" + "="*50)
print("Testing STORE_USER_ALL (0x15) command formats:")
print("="*50)

# Format 1: write_len=1 (just command byte)
print("\n1. [0x10, addr, 0x01, 0x00, 0x15] (write_len=1):")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15])
print(f"   Response: {resp.hex() if resp else 'FAILED'}")
if resp:
    print(f"   Status byte: 0x{resp[0]:02X}, Second byte: 0x{resp[1]:02X}" if len(resp) >= 2 else f"   Short response")

time.sleep(0.5)

# Format 2: write_len=0 
print("\n2. [0x10, addr, 0x00, 0x00, 0x15] (write_len=0):")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x00, 0x00, 0x15])
print(f"   Response: {resp.hex() if resp else 'FAILED'}")

# Format 3: Try like a byte write - write_len=2
print("\n3. [0x10, addr, 0x02, 0x00, 0x15, 0x00] (write_len=2, with dummy byte):")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x02, 0x00, 0x15, 0x00])
print(f"   Response: {resp.hex() if resp else 'FAILED'}")

# Check what the successful response looks like vs error
print("\n" + "="*50)
print("For comparison - test a known working write:")
print("="*50)

# Do a write that we know works
print("\nWriting VOUT_COMMAND = 0x019F:")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x03, 0x00, 0x21, 0x9F, 0x01])
print(f"   Response: {resp.hex() if resp else 'FAILED'}")

# Read back
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"   Readback: 0x{rb:04X}")

print("\n" + "="*50)
print("Now try STORE_USER_ALL with longer timeout:")
print("="*50)

# Try with longer timeout
print("\nSTORE_USER_ALL with 5s timeout:")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15], timeout=5000)
print(f"   Response: {resp.hex() if resp else 'FAILED'}")

print("\nWaiting 3 seconds for NVM write to complete...")
time.sleep(3)

# Verify value still there
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"VOUT_COMMAND after store: 0x{rb:04X}")

prog.disconnect()
print("\nDone. Power cycle and check if value persists.")
