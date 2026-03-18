"""
Deep debug - try all combinations for NVM store
Maybe there's a specific sequence or unlock needed
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

TEST_VAL = 0x019E  # Different value

print("\n" + "="*60)
print("DEEP DEBUG: NVM STORE")
print("="*60)

# Check all status registers
print("\n[1] Current Device State:")
status_byte = prog.sic450.read_byte(PMBUS_REGS['STATUS_BYTE'])
status_word = prog.sic450.read_word(PMBUS_REGS['STATUS_WORD'])
op = prog.sic450.read_byte(PMBUS_REGS['OPERATION'])
wp = prog.sic450.read_byte(PMBUS_REGS['WRITE_PROTECT'])
on_off = prog.sic450.read_byte(PMBUS_REGS['ON_OFF_CONFIG'])

print(f"    STATUS_BYTE:   0x{status_byte:02X}" if status_byte else "    STATUS_BYTE: failed")
print(f"    STATUS_WORD:   0x{status_word:04X}" if status_word else "    STATUS_WORD: failed")
print(f"    OPERATION:     0x{op:02X}" if op else "    OPERATION: failed")
print(f"    WRITE_PROTECT: 0x{wp:02X}" if wp else "    WRITE_PROTECT: failed")
print(f"    ON_OFF_CONFIG: 0x{on_off:02X}" if on_off else "    ON_OFF_CONFIG: failed")

# Try different write protect values before store
print("\n[2] Testing with different WRITE_PROTECT settings...")

for wp_val in [0x00, 0x20, 0x40, 0x80]:
    print(f"\n  --- WRITE_PROTECT = 0x{wp_val:02X} ---")
    
    # Set write protect
    prog.sic450.write_byte(PMBUS_REGS['WRITE_PROTECT'], wp_val)
    time.sleep(0.1)
    
    # Write test value
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
    rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    if rb != TEST_VAL:
        print(f"    Could not write (WP blocking) - skip")
        continue
    
    # Clear faults
    prog.sic450.send_command(PMBUS_REGS['CLEAR_FAULTS'])
    time.sleep(0.1)
    
    # Store
    prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
    time.sleep(2)
    
    # Test restore
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
    prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
    time.sleep(0.5)
    
    restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"    Restored: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset write protect
prog.sic450.write_byte(PMBUS_REGS['WRITE_PROTECT'], 0x00)

# Maybe the device needs PAGE selection?
print("\n[3] Testing with PAGE selection...")
# SiC450 may have multiple pages

prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

for page in [0x00, 0x01, 0xFF]:
    print(f"\n  --- PAGE = 0x{page:02X} ---")
    prog.sic450.write_byte(PMBUS_REGS['PAGE'], page)
    time.sleep(0.1)
    
    # Store
    prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
    time.sleep(2)
    
    # Test
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
    prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
    time.sleep(0.5)
    
    restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"    Restored: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset page
prog.sic450.write_byte(PMBUS_REGS['PAGE'], 0x00)

# Try extended timeout on the transfer itself
print("\n[4] Try STORE with very long transfer timeout...")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Set: 0x{rb:04X}")

resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15], timeout=10000)
print(f"    STORE resp (10s timeout): {resp.hex() if resp else 'NONE'}")
print("    Waiting 5s...")
time.sleep(5)

prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Restored: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Maybe try block write format?
print("\n[5] Try block write format for STORE...")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# PMBus block write: [cmd, count, data...]
# Maybe STORE needs: [0x15, 0x00] meaning "store 0 bytes" or similar
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x02, 0x00, 0x15, 0x00], timeout=5000)
print(f"    [addr, wr=2, rd=0, 0x15, 0x00]: {resp.hex() if resp else 'NONE'}")
time.sleep(3)

prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    Restored: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

prog.disconnect()

print("\n" + "="*60)
print("If nothing worked, the issue might be:")
print("1. SiC450 requires proprietary unlock sequence")
print("2. The Vishay Com Bridge handles NVM store specially")
print("3. Store command uses different USB endpoint/method")
print("="*60)
