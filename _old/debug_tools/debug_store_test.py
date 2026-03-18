"""Debug STORE test - check exactly what bytes are being sent"""
import sys
sys.path.insert(0, r'C:\fpga_automation')

from vishay_programmer_v6 import SiC450, VishayComBridge, PMBUS_REGS, CMD_PMBUS
import time

print("="*60)
print("DEBUG STORE TEST")
print("="*60)

# Connect directly to the bridge
bridge = VishayComBridge()
if not bridge.connect():
    print("Failed to connect to bridge!")
    exit(1)
print("Connected to Com Bridge")

I2C_ADDR = 0x14

def transfer_debug(data):
    """Transfer with debug output"""
    print(f"  TX: {' '.join(f'{b:02X}' for b in data)}")
    resp = bridge.transfer(data)
    if resp:
        print(f"  RX: {' '.join(f'{b:02X}' for b in resp[:10])}")
    else:
        print(f"  RX: None")
    return resp

def read_word(reg):
    resp = bridge.transfer([CMD_PMBUS, I2C_ADDR, 0x01, 0x02, reg])
    if resp and len(resp) >= 4 and resp[0] == 0x10 and resp[1] == 0x00:
        return resp[2] | (resp[3] << 8)
    return None

# Read current NVM value
print("\n1. Restoring from NVM...")
resp = transfer_debug([CMD_PMBUS, I2C_ADDR, 0x01, 0x00, PMBUS_REGS['RESTORE_USER_ALL']])
time.sleep(0.5)

nvm_val = read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"\n2. Current NVM VOUT_COMMAND: 0x{nvm_val:04X}")

# Set a different value
test_val = 0x0190 if nvm_val != 0x0190 else 0x01A0
low = test_val & 0xFF
high = (test_val >> 8) & 0xFF
print(f"\n3. Writing test value 0x{test_val:04X}...")
resp = transfer_debug([CMD_PMBUS, I2C_ADDR, 0x03, 0x00, PMBUS_REGS['VOUT_COMMAND'], low, high])

# Verify write
time.sleep(0.1)
verify = read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"   Readback: 0x{verify:04X}")

# Now STORE with the exact PowerUP command
print(f"\n4. Sending STORE command [10 14 02 00 15 6D]...")
store_cmd = [0x10, 0x14, 0x02, 0x00, 0x15, 0x6D]
resp = transfer_debug(store_cmd)

# Wait for EEPROM
print("   Waiting for EEPROM...")
time.sleep(2.0)

# Now restore and check
print(f"\n5. Restoring from NVM to verify...")
resp = transfer_debug([CMD_PMBUS, I2C_ADDR, 0x01, 0x00, PMBUS_REGS['RESTORE_USER_ALL']])
time.sleep(0.5)

final = read_word(PMBUS_REGS['VOUT_COMMAND'])
print(f"\n6. Final VOUT_COMMAND: 0x{final:04X}")

print("\n" + "="*60)
if final == test_val:
    print("SUCCESS! NVM was programmed!")
else:
    print(f"FAILED - Expected 0x{test_val:04X}, got 0x{final:04X}")
print("="*60)

bridge.disconnect()
