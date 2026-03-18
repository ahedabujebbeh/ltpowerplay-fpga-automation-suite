"""
Test manufacturer-specific NVM store commands 0xF0, 0xF1
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

TEST_VAL = 0x019F  # 0.81V

def test_store_cmd(cmd_byte, cmd_name):
    """Test if a command actually stores to NVM"""
    print(f"\n{'='*60}")
    print(f"Testing {cmd_name} (0x{cmd_byte:02X})")
    print("="*60)
    
    # Write test value
    print(f"\n[1] Writing VOUT_COMMAND = 0x{TEST_VAL:04X}")
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
    rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"    Verified: 0x{rb:04X}")
    
    # Send store command
    print(f"\n[2] Sending {cmd_name}...")
    resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, cmd_byte], timeout=5000)
    print(f"    Response: {resp.hex() if resp else 'NONE'}")
    
    # Wait for NVM write
    print("    Waiting 3 seconds for NVM...")
    time.sleep(3)
    
    # Change value temporarily  
    print("\n[3] Changing VOUT_COMMAND to 0x0180...")
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
    temp = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"    Current: 0x{temp:04X}")
    
    # Restore
    print("\n[4] Sending RESTORE_USER_ALL (0x16)...")
    prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
    time.sleep(0.5)
    restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"    Restored: 0x{restored:04X}")
    
    if restored == TEST_VAL:
        print(f"\n    ✓ {cmd_name} WORKS! NVM stored 0x{TEST_VAL:04X}")
        return True
    else:
        print(f"\n    ✗ {cmd_name} did NOT store to NVM")
        return False

# Test 0xF0
worked_f0 = test_store_cmd(0xF0, "MFR_STORE_0xF0")

# Test 0xF1 
worked_f1 = test_store_cmd(0xF1, "MFR_STORE_0xF1")

# Also try 0x15 with different payload
print(f"\n{'='*60}")
print("Testing STORE_USER_ALL with write payload")
print("="*60)

print(f"\n[1] Writing VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Try 0x15 with write_len=2, sending 0x00 as data byte
print("\n[2] STORE_USER_ALL with data byte:")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x02, 0x00, 0x15, 0x00], timeout=5000)
print(f"    [0x10, 0x14, 0x02, 0x00, 0x15, 0x00]: {resp.hex() if resp else 'NONE'}")
time.sleep(3)

# Change and restore
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
time.sleep(0.1)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X}")

if restored == TEST_VAL:
    print(f"\n    ✓ STORE_USER_ALL with data byte WORKS!")
else:
    print(f"\n    ✗ Did not work")

print(f"\n{'='*60}")
print("SUMMARY")
print("="*60)
print(f"MFR_STORE 0xF0: {'WORKS' if worked_f0 else 'NO'}")
print(f"MFR_STORE 0xF1: {'WORKS' if worked_f1 else 'NO'}")

prog.disconnect()
