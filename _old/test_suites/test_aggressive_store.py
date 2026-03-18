"""
Aggressive NVM store testing - try EVERYTHING
"""
from vishay_programmer_v5 import *
import time

prog = VishayProgrammer(0x14)
ok, msg = prog.detect_device()
print(f"Connect: {msg}")

if not ok:
    exit(1)

TEST_VAL = 0x019F

def test_and_verify():
    """Change value, restore, check if our value comes back"""
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], 0x0180)
    time.sleep(0.1)
    prog.sic450.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
    time.sleep(0.5)
    return prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])

print("\n" + "="*60)
print("AGGRESSIVE NVM STORE TESTING")
print("="*60)

# Write our test value
print(f"\nWriting VOUT_COMMAND = 0x{TEST_VAL:04X}")
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)
rb = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"Verified: 0x{rb:04X}")

# Test 1: Try 8-bit I2C address (0x28 = 0x14 << 1)
print("\n[1] Try 8-bit I2C address (0x28):")
addr_8bit = 0x14 << 1  # 0x28
resp = prog.sic450.bridge.transfer([0x10, addr_8bit, 0x01, 0x00, 0x15], timeout=5000)
print(f"    Response: {resp.hex() if resp else 'NONE'}")
time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 2: Try with NO register byte - just send to address
print("\n[2] Try raw I2C write - just address + command:")
# Maybe the bridge can do a raw I2C transaction?
for wr_len in [0, 1, 2]:
    resp = prog.sic450.bridge.transfer([0x10, 0x14, wr_len, 0x00, 0x15], timeout=3000)
    print(f"    wr_len={wr_len}: {resp.hex() if resp else 'NONE'}")

time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 3: Poll device after STORE to handle clock stretching
print("\n[3] STORE with polling for completion:")
print("    Sending STORE...")
resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15], timeout=5000)
print(f"    Initial response: {resp.hex() if resp else 'NONE'}")

print("    Polling device until responsive...")
for i in range(20):
    time.sleep(0.5)
    status = prog.sic450.read_byte(PMBUS_REGS['STATUS_BYTE'])
    if status is not None:
        print(f"    Poll {i+1}: STATUS_BYTE=0x{status:02X}")
        break
    else:
        print(f"    Poll {i+1}: Device busy (NACK)")

time.sleep(2)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 4: Try sending STORE multiple times rapidly
print("\n[4] Rapid STORE commands:")
for i in range(5):
    resp = prog.sic450.bridge.transfer([0x10, 0x14, 0x01, 0x00, 0x15], timeout=1000)
    print(f"    Store {i+1}: {resp.hex() if resp else 'NONE'}")
    time.sleep(0.1)

time.sleep(5)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 5: Try different USB command bytes for send-only operations  
print("\n[5] Try USB command 0x11 for send-byte:")
# 0x11 might be for PMBus "send byte" transactions
resp = prog.sic450.bridge.transfer([0x11, 0x14, 0x15], timeout=5000)
print(f"    [0x11, 0x14, 0x15]: {resp.hex() if resp else 'NONE'}")
time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 6: Try command 0x12 (maybe it's for store?)
print("\n[6] Try USB command 0x12:")
resp = prog.sic450.bridge.transfer([0x12, 0x14, 0x15], timeout=5000)
print(f"    [0x12, 0x14, 0x15]: {resp.hex() if resp else 'NONE'}")
time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 7: Try with explicit PEC (packet error checking) disabled
print("\n[7] Try different packet structures:")
packets = [
    [0x10, 0x14, 0x01, 0x00, 0x15, 0x00],  # Extra padding byte
    [0x10, 0x14, 0x02, 0x00, 0x15, 0x01],  # wr_len=2 with dummy data
    [0x10, 0x14, 0x01, 0x01, 0x15],        # rd_len=1 to force transaction
    [0x10, 0x14, 0x00, 0x01, 0x15],        # wr_len=0, rd_len=1
]
for pkt in packets:
    resp = prog.sic450.bridge.transfer(pkt, timeout=2000)
    print(f"    {[hex(x) for x in pkt]}: {resp.hex() if resp else 'NONE'}")

time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Reset value  
prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], TEST_VAL)

# Test 8: Maybe need to send raw I2C with STOP condition
print("\n[8] Try longer packet formats:")
packets = [
    [0x10, 0x14, 0x01, 0x00, 0x15, 0x00, 0x00],
    [0x10, 0x14, 0x15, 0x00, 0x00],  # Command in different position
    [0x15, 0x14, 0x10, 0x00, 0x00],  # Reversed order
]
for pkt in packets:
    resp = prog.sic450.bridge.transfer(pkt, timeout=2000)
    print(f"    {[hex(x) for x in pkt]}: {resp.hex() if resp else 'NONE'}")

time.sleep(3)
restored = test_and_verify()
print(f"    After restore: 0x{restored:04X} {'✓' if restored == TEST_VAL else '✗'}")

# Test 9: Check if there's a config register we need to set
print("\n[9] Check MFR registers:")
for reg in [0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xE0, 0xE1, 0xE2]:
    val = prog.sic450.read_byte(reg)
    if val is not None:
        print(f"    Reg 0x{reg:02X}: 0x{val:02X}")

prog.disconnect()

print("\n" + "="*60)
print("If nothing worked, the NVM store might be:")
print("1. Locked by factory settings")
print("2. Require a hardware unlock pin")
print("3. Use a completely proprietary USB protocol")
print("="*60)
