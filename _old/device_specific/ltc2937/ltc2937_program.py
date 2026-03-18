"""
LTC2937 Full Program + EEPROM Store
This script programs ALL registers and stores to EEPROM properly
"""
import time
import xml.etree.ElementTree as ET
import ftd2xx as ftd

CONFIG_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"

class DC1613A:
    def __init__(self, addr=0x49):
        self.addr = addr
        self.wa = addr << 1
        self.h = None
        
    def open(self):
        self.h = ftd.open(0)
        self.h.resetDevice()
        time.sleep(0.3)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        self._cmd('L012C14Z')
        self._cmd(f'a{self.addr:02X}b00Z')
        self._cmd('B0000Z')
        return True
        
    def close(self):
        if self.h: self.h.close()
            
    def _cmd(self, c, wait=0.15):
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_word(self, reg):
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_word(self, reg, data):
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(c)

# Load config file
print("Loading config file...")
tree = ET.parse(CONFIG_FILE)
root = tree.getroot()
chip = root.find('Chip')
global_elem = chip.find('Global')

config_regs = []
for reg in global_elem.findall('Reg'):
    cmd = int(reg.get('cmd'), 16)
    value = int(reg.get('hex'), 16)
    config_regs.append((cmd, value))

print(f"Loaded {len(config_regs)} registers from config")

# Connect to device
dev = DC1613A(0x49)
print("Connecting to DC1613A...")
dev.open()
print("Connected!")

# Read device ID
dev_id = dev.read_word(0x23)
print(f"Device ID: 0x{dev_id:04X}")

# Step 1: Unlock write protection
print("\n[1] Unlocking write protection...")
dev.write_word(0x00, 0x3AA8)
time.sleep(0.1)
wp = dev.read_word(0x00)
print(f"    Write Protection = 0x{wp:04X} {'(UNLOCKED)' if wp == 0x3AA8 else '(LOCKED!)'}")

if wp != 0x3AA8:
    print("ERROR: Could not unlock write protection!")
    dev.close()
    exit(1)

# Step 2: Write all registers
print("\n[2] Programming all registers...")
for cmd, value in config_regs:
    # Skip read-only registers (0x22 = MON_SEQ_STATE, 0x23 = DEVICE_ID)
    if cmd in [0x22, 0x23]:
        print(f"    0x{cmd:02X}: SKIP (read-only)")
        continue
        
    dev.write_word(cmd, value)
    time.sleep(0.02)
    
    # Verify
    readback = dev.read_word(cmd)
    if readback == value:
        print(f"    0x{cmd:02X}: 0x{value:04X} ✓")
    else:
        print(f"    0x{cmd:02X}: 0x{value:04X} -> readback 0x{readback:04X} ✗")

# Step 3: Store to EEPROM
print("\n[3] Storing to EEPROM...")
print("    Writing to STORE_USER (0x25)...")

# According to LTC2937 datasheet, STORE_USER is a self-clearing command
# Write any value to trigger store
dev.write_word(0x25, 0x0000)

print("    Waiting 3 seconds for EEPROM write...")
time.sleep(3)

# Step 4: Verify
print("\n[4] Verifying all registers...")
mismatches = 0
for cmd, expected in config_regs:
    actual = dev.read_word(cmd)
    if actual != expected:
        print(f"    0x{cmd:02X}: expected 0x{expected:04X}, got 0x{actual:04X} ✗")
        mismatches += 1

if mismatches == 0:
    print("    ALL REGISTERS VERIFIED ✓")
else:
    print(f"    {mismatches} mismatches found")

print("\n" + "="*60)
print("DONE! Now power cycle the board and run ltc2937_compare.py")
print("to verify EEPROM storage worked.")
print("="*60)

dev.close()
