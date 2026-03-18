"""
Try proprietary unlock sequences and special Vishay commands
Based on typical PMBus IC protection schemes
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
print("TRYING UNLOCK SEQUENCES AND SPECIAL COMMANDS")
print("="*60)

# Write test value
print(f"\nWriting VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Some PMBus devices need to write a specific value to WRITE_PROTECT first
print("\n[1] Trying WRITE_PROTECT unlock sequences:")
wp_sequences = [
    0x00,  # Standard unlock
    0x10,  # Enable write to STORE
    0x20,  # Different level
    0x40,  # Another level
    0x80,  # Full lock (test)
    0x55,  # Magic number 1
    0xAA,  # Magic number 2
]
for wp in wp_sequences:
    prog.sic450.write_byte(PMBUS_REGS['WRITE_PROTECT'], wp)
    time.sleep(0.1)
    prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
    time.sleep(0.5)
    
# Reset to unlocked
prog.sic450.write_byte(PMBUS_REGS['WRITE_PROTECT'], 0x00)

# Test
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Some devices need MFR_SPECIFIC commands first
print("\n[2] Trying MFR unlock sequences:")
# Common MFR registers for unlock
mfr_unlock_regs = [
    (0xD0, 0x00),  # MFR_OP_MODE
    (0xD0, 0x01),
    (0xD0, 0x9A),  # Current value
    (0xD1, 0x00),
    (0xD1, 0x01),
    (0xE0, 0x00),
    (0xE0, 0x01),
    (0xF0, 0x00),
    (0xF1, 0x00),
]
for reg, val in mfr_unlock_regs:
    prog.sic450.write_byte(reg, val)
    time.sleep(0.05)

prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
time.sleep(2)

# Test
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Try a specific Vishay command sequence
print("\n[3] Trying Vishay-specific sequences:")
# Some Vishay devices need a specific ON_OFF_CONFIG
prog.sic450.write_byte(PMBUS_REGS['ON_OFF_CONFIG'], 0x17)
time.sleep(0.1)
prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
time.sleep(2)

# Test
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Try with OPERATION register changes
print("\n[4] Trying with OPERATION state changes:")
# Some devices need to be OFF to store
prog.sic450.write_byte(PMBUS_REGS['OPERATION'], 0x00)  # Off
time.sleep(0.2)
prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
time.sleep(3)
prog.sic450.write_byte(PMBUS_REGS['OPERATION'], 0x80)  # On

# Test  
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset and try a specific multi-command sequence
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

print("\n[5] Trying CLEAR_FAULTS before STORE:")
prog.sic450.send_command(PMBUS_REGS['CLEAR_FAULTS'])
time.sleep(0.1)
prog.sic450.send_command(PMBUS_REGS['STORE_USER_ALL'])
time.sleep(3)

# Test
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Try sending the command via raw I2C with specific patterns
print("\n[6] Trying raw command sequences:")
bridge = prog.sic450.bridge

# Maybe need to send address + command with specific structure
raw_sequences = [
    # [USB_cmd, I2C_addr, wr_len, rd_len, PMBus_cmd, optional_data...]
    [0x10, 0x14, 0x01, 0x00, 0x15],  # Standard
    [0x10, 0x14, 0x01, 0x00, 0x03],  # CLEAR_FAULTS first
    [0x10, 0x14, 0x01, 0x00, 0x15],  # Then STORE
    [0x10, 0x14, 0x02, 0x00, 0x15, 0x00],  # With zero byte
    [0x10, 0x14, 0x02, 0x00, 0x15, 0x01],  # With 0x01 byte
    [0x10, 0x14, 0x02, 0x00, 0x15, 0xFF],  # With 0xFF byte
]

for seq in raw_sequences:
    resp = bridge.transfer(seq, timeout=3000)
    print(f"    {[hex(x) for x in seq]}: {resp.hex() if resp else 'NONE'}")
    time.sleep(0.3)

time.sleep(3)

# Test
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
time.sleep(0.5)
restored = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Final: Dump all readable MFR registers
print("\n[7] Dumping all MFR registers (0xD0-0xFF):")
for reg in range(0xD0, 0x100):
    val = prog.sic450.read_byte(reg)
    if val is not None and val != 0xFF:
        print(f"    0x{reg:02X}: 0x{val:02X}")

prog.disconnect()

print("\n" + "="*60)
print("CONCLUSION")
print("="*60)
print("""
If nothing above worked, the likely explanations are:

1. The SiC450's NVM is write-protected by a HARDWARE PIN on the board
   - Some designs tie the write-protect pin permanently
   
2. The Vishay Com Bridge uses a PROPRIETARY USB COMMAND for NVM
   - Not discoverable through standard PMBus
   - Would require reverse-engineering the PowerUP software
   
3. The NVM was ONE-TIME PROGRAMMED at the factory
   - Some variants are OTP (one-time programmable)

RECOMMENDATION: Try using Vishay PowerUP software to store once,
then verify if it actually changes the NVM. If PowerUP can't do it
either, the NVM might be physically locked.
""")
