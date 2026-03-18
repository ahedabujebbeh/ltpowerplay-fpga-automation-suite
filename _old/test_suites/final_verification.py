"""
FINAL VERIFICATION TEST
Verify that the complete Vishay programmer module works with NVM STORE
"""
import sys
sys.path.insert(0, r'C:\fpga_automation')

from vishay_programmer_v6 import SiC450

print("="*60)
print("VISHAY SiC450 NVM PROGRAMMING - FINAL TEST")
print("="*60)

prog = SiC450()

# Connect
print("\n[1] Connecting...")
ok, msg = prog.connect()
print(f"    {msg}")
if not ok:
    print("FAILED to connect!")
    exit(1)

# Read current state
print("\n[2] Reading current state...")
print(f"    VOUT_COMMAND: {prog.read_vout_command():.3f}V")
print(f"    READ_VOUT:    {prog.read_voltage():.3f}V")

# Restore from NVM and read
print("\n[3] Restoring from NVM...")
prog.restore_user_all()
nvm_voltage = prog.read_vout_command()
print(f"    NVM VOUT:     {nvm_voltage:.3f}V")

# Set a new test value (different from current)
if abs(nvm_voltage - 1.0) < 0.01:
    test_voltage = 0.85
else:
    test_voltage = 1.0

print(f"\n[4] Setting test voltage: {test_voltage}V")
raw = prog.voltage_to_raw(test_voltage)
prog.write_word(0x21, raw)
current = prog.read_vout_command()
print(f"    Current VOUT: {current:.3f}V")

# STORE to NVM
print("\n[5] Storing to NVM (using 0x6D password)...")
result = prog.store_user_all()
print(f"    Store result: {'SUCCESS' if result else 'FAILED'}")

# Restore and verify
print("\n[6] Restoring from NVM to verify...")
import time
time.sleep(0.3)  # Give EEPROM time to settle
prog.restore_user_all()
time.sleep(0.5)

# Try multiple reads with retries
final = None
for i in range(3):
    final = prog.read_vout_command()
    if final is not None:
        break
    print(f"    Read attempt {i+1} failed, retrying...")
    time.sleep(0.2)
print(f"    Final VOUT:   {final if final is None else f'{final:.3f}V'}")

# Result
print("\n" + "="*60)
if final is None:
    print("⚠️ Warning: Could not read voltage after restore")
elif abs(final - test_voltage) < 0.01:
    print("✅ SUCCESS! NVM PROGRAMMING WORKS!")
    print(f"   Value {test_voltage}V was stored and restored correctly!")
else:
    print("❌ FAILED - NVM did not store the value")
    print(f"   Expected: {test_voltage}V, Got: {final}V")
print("="*60)

prog.disconnect()
