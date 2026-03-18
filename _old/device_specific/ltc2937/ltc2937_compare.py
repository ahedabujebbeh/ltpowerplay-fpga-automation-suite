"""Compare LTC2937 registers: Config File vs Device"""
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

# Load config file
tree = ET.parse(CONFIG_FILE)
root = tree.getroot()
chip = root.find('Chip')
global_elem = chip.find('Global')

config_regs = {}
for reg in global_elem.findall('Reg'):
    cmd = int(reg.get('cmd'), 16)
    value = int(reg.get('hex'), 16)
    config_regs[cmd] = value

# Connect to device
dev = DC1613A(0x49)
dev.open()

print("LTC2937 Register Comparison: Config vs Device")
print("="*65)
print(f"{'REG':>6} | {'CONFIG':>10} | {'DEVICE':>10} | {'MATCH'}")
print("-"*65)

mismatches = 0
for cmd in sorted(config_regs.keys()):
    expected = config_regs[cmd]
    actual = dev.read_word(cmd)
    
    if actual is not None:
        match = "✓" if actual == expected else "✗ MISMATCH"
        if actual != expected:
            mismatches += 1
        print(f"0x{cmd:02X}   | 0x{expected:04X}     | 0x{actual:04X}     | {match}")
    else:
        print(f"0x{cmd:02X}   | 0x{expected:04X}     | READ ERROR | ✗")
        mismatches += 1

print("-"*65)
print(f"Total registers: {len(config_regs)}")
print(f"Mismatches: {mismatches}")

if mismatches == 0:
    print("\n✓ ALL REGISTERS MATCH CONFIG FILE!")
    print("  EEPROM storage is WORKING correctly.")
else:
    print(f"\n✗ {mismatches} registers do not match.")
    print("  Either EEPROM didn't store, or device has different settings.")

dev.close()
