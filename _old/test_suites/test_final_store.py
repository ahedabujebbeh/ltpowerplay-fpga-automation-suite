"""
Final attempt - try multiple stores and longer waits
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
print("FINAL NVM STORE ATTEMPT")
print("="*60)

# Write value
print(f"\n[1] Writing VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Verified: 0x{rb:04X}")

# Clear any faults
print("\n[2] Clear faults")
prog.sic450.clear_faults()
time.sleep(0.5)

# Try multiple STORE commands with long waits
print("\n[3] Sending STORE_USER_ALL 3 times with 5s waits...")
for i in range(3):
    print(f"    Store attempt {i+1}...")
    resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15], timeout=10000)
    print(f"    Response: {resp.hex() if resp else 'NONE'}")
    print("    Waiting 5 seconds...")
    time.sleep(5)

# Check status
status = prog.sic450.read_word(PMBUS_REGS['STATUS_WORD'])
print(f"\n[4] STATUS_WORD: 0x{status:04X}")

# Now test
print("\n[5] Test with RESTORE_USER_ALL")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
temp = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Changed to: 0x{temp:04X}")

prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(1)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After RESTORE: 0x{restored:04X}")

if restored == TEST_VAL:
    print(f"\n    ✓ SUCCESS! NVM stored 0x{TEST_VAL:04X}")
else:
    print(f"\n    ✗ NVM still has 0x{restored:04X}")

print("\n" + "="*60)
print("WORKAROUND OPTIONS:")
print("="*60)
print("""
Since STORE_USER_ALL doesn't seem to write to NVM via USB:

Option 1: Just program RAM (no persist)
   - Write config values to registers
   - They take effect immediately
   - Lost on power cycle
   - Acceptable if you reprogram every time you power on

Option 2: Use PowerUP software manually for NVM
   - Use our script for register writes
   - Use PowerUP for "Store User All" step
   
Option 3: Pre-program with PowerUP
   - Store the desired config once with PowerUP
   - It stays in NVM permanently
   - No need to reprogram
""")

prog.disconnect()
