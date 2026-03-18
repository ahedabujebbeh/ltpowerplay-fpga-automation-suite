"""
LTC2937 Full LTpowerPlay-style Programming
1. Program Sequencer OFF config
2. Store to EEPROM (ignore EEBUSY)
3. Program actual settings
4. Store to EEPROM again
5. Verify after power cycle
"""
import time
import ftd2xx as ftd
import xml.etree.ElementTree as ET

OFF_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\Sequencer_off\AXUS_LTC2937_0x49_sequencer_off_oct27.proj"
ON_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"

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
        r = self._cmd(f'w{reg:02X}Z', wait=0.1)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_word(self, reg, data):
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ')
    
    def send_byte(self, cmd):
        return self._cmd(f'sS{self.wa:02X}S{cmd:02X}pZ', wait=0.5)

def load_config(filename):
    tree = ET.parse(filename)
    root = tree.getroot()
    regs = {}
    for chip in root.findall('.//Chip'):
        for reg in chip.findall('.//Reg'):
            cmd = int(reg.get('cmd'), 16)
            val = int(reg.get('hex'), 16)
            regs[cmd] = val
    return regs

def program_registers(dev, regs, name=""):
    print(f"\n  Programming {name}...")
    # Unlock write protection first
    dev.write_word(0x00, 0x3AA8)
    time.sleep(0.05)
    
    # Write all registers 0x01-0x23 (skip 0x00 which is write protection)
    for reg in range(0x01, 0x24):
        if reg in regs:
            dev.write_word(reg, regs[reg])
            time.sleep(0.02)
    print(f"  Done - wrote registers 0x01-0x23")

def store_eeprom(dev):
    print("\n  Storing to EEPROM (STORE_USER 0x25)...")
    dev.send_byte(0x25)
    # Wait for EEPROM write - datasheet says max 12ms per byte, ~100ms total
    print("  Waiting 3 seconds for EEPROM write...")
    time.sleep(3)
    print("  Store command sent")

print("="*60)
print("LTC2937 Full Programming Sequence (LTpowerPlay style)")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Read current V1_THR to see what's there
v1_before = dev.read_word(0x04)
print(f"\nCurrent V1_THR (0x04) = 0x{v1_before:04X}")

# Load configs
print("\nLoading config files...")
off_regs = load_config(OFF_FILE)
on_regs = load_config(ON_FILE)
print(f"  OFF config: V1_THR = 0x{off_regs.get(0x04, 0):04X}")
print(f"  ON config:  V1_THR = 0x{on_regs.get(0x04, 0):04X}")

# STEP 1: Program OFF
print("\n" + "-"*60)
print("STEP 1: Program SEQUENCER OFF config")
print("-"*60)
program_registers(dev, off_regs, "Sequencer OFF")

# Verify OFF was programmed
v1_after_off = dev.read_word(0x04)
print(f"  Verify V1_THR = 0x{v1_after_off:04X} (expected 0x{off_regs.get(0x04, 0):04X})")

# STEP 2: Store OFF to EEPROM
print("\n" + "-"*60)
print("STEP 2: Store OFF config to EEPROM")
print("-"*60)
store_eeprom(dev)

# STEP 3: Program actual ON settings  
print("\n" + "-"*60)
print("STEP 3: Program ACTUAL settings")
print("-"*60)
program_registers(dev, on_regs, "Actual Settings")

# Verify ON was programmed
v1_after_on = dev.read_word(0x04)
print(f"  Verify V1_THR = 0x{v1_after_on:04X} (expected 0x{on_regs.get(0x04, 0):04X})")

# STEP 4: Store ON to EEPROM
print("\n" + "-"*60)
print("STEP 4: Store ACTUAL config to EEPROM")
print("-"*60)
store_eeprom(dev)

# Final verification
print("\n" + "="*60)
print("FINAL VERIFICATION")
print("="*60)
print(f"\nV1_THR (0x04) = 0x{dev.read_word(0x04):04X}")
print(f"V2_THR (0x05) = 0x{dev.read_word(0x05):04X}")
print(f"ON_OFF (0x03) = 0x{dev.read_word(0x03):04X}")

expected_v1 = on_regs.get(0x04, 0)
print(f"\nExpected V1_THR after power cycle: 0x{expected_v1:04X}")

dev.close()

print("\n" + "="*60)
print("NOW POWER CYCLE THE BOARD")
print("Then run: python ltc2937_status.py")
print("to verify V1_THR = 0x{:04X}".format(expected_v1))
print("="*60)
