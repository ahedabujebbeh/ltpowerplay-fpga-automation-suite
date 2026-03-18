"""
Full NVM programming test - set voltage, store, verify after simulated "restore"
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

print("\n" + "="*60)
print("FULL NVM PROGRAMMING TEST")
print("="*60)

# Step 1: Read initial state
print("\n[1] Initial State:")
wp = prog.sic450.read_byte(PMBUS_REGS['WRITE_PROTECT'])
print(f"    WRITE_PROTECT: 0x{wp:02X}")
vout = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    VOUT_COMMAND: 0x{vout:04X} ({prog.sic450.raw_to_voltage(vout):.4f}V)")

# Step 2: Disable write protect (write 0x00 to allow all writes)
print("\n[2] Disable Write Protect:")
ok = prog.sic450.write_byte(PMBUS_REGS['WRITE_PROTECT'], 0x00)
print(f"    Write WRITE_PROTECT=0x00: {'OK' if ok else 'FAILED'}")
wp = prog.sic450.read_byte(PMBUS_REGS['WRITE_PROTECT'])
print(f"    Verify WRITE_PROTECT: 0x{wp:02X}")

# Step 3: Write new voltage (0x019F = 0.81V)
target = 0x019F
print(f"\n[3] Write VOUT_COMMAND = 0x{target:04X}:")
ok = prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], target)
print(f"    Write result: {'OK' if ok else 'FAILED'}")
readback = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Verify: 0x{readback:04X} ({prog.sic450.raw_to_voltage(readback):.4f}V)")

# Step 4: Clear any faults
print("\n[4] Clear Faults:")
ok = prog.sic450.send_command(PMBUS_REGS['CLEAR_FAULTS'])
print(f"    CLEAR_FAULTS: {'OK' if ok else 'FAILED'}")
time.sleep(0.1)

# Step 5: Store to NVM - this is the key step
print("\n[5] Store to NVM (STORE_USER_ALL 0x15):")
print("    Sending command...")
ok = prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
print(f"    STORE_USER_ALL: {'OK' if ok else 'FAILED'}")
print("    Waiting 3 seconds for NVM write...")
time.sleep(3)

# Step 6: Verify current value
print("\n[6] Verify after store:")
readback = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    VOUT_COMMAND: 0x{readback:04X}")

# Step 7: Test RESTORE_USER_ALL to simulate power cycle
print("\n[7] Test RESTORE_USER_ALL (simulates power cycle):")
# First change the value
print("    Temporarily changing VOUT_COMMAND to 0x0180...")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
time.sleep(0.1)
temp = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Current value: 0x{temp:04X}")

print("    Sending RESTORE_USER_ALL...")
ok = prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
print(f"    RESTORE_USER_ALL: {'OK' if ok else 'FAILED'}")
time.sleep(0.5)

restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X}")

if restored == target:
    print(f"\n✓ SUCCESS! Value was restored to 0x{target:04X}")
    print("  NVM storage is working correctly.")
else:
    print(f"\n✗ FAILED! Expected 0x{target:04X}, got 0x{restored:04X}")
    print("  NVM storage may not be working.")

prog.disconnect()
print("\nNow power cycle the device and check if VOUT_COMMAND = 0x019F")
