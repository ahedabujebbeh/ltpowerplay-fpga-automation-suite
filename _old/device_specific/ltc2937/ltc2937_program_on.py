"""
LTC2937 - Simple test: Just program ON settings and store
Run this AFTER power cycling (device should be in OFF state from EEPROM)
"""
import time
import ftd2xx as ftd
import xml.etree.ElementTree as ET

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

print("="*60)
print("LTC2937 - Program ON Config and Store")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Check initial state
status = dev.read_word(0x1D)
v1_before = dev.read_word(0x04)
on_off_before = dev.read_word(0x03)
print(f"\nInitial state:")
print(f"  STATUS = 0x{status:04X}")
print(f"  EEBUSY = {(status>>14)&1}, SEQ_STATE = {(status>>12)&1}")
print(f"  V1_THR = 0x{v1_before:04X}")
print(f"  ON_OFF = 0x{on_off_before:04X}")

# Load ON config
on_regs = load_config(ON_FILE)
print(f"\nTarget: V1_THR = 0x{on_regs.get(0x04, 0):04X}")

# Unlock
print("\n[1] Unlock write protection")
dev.write_word(0x00, 0x3AA8)

# Program all registers
print("\n[2] Program all registers 0x01-0x23")
for reg in range(0x01, 0x24):
    if reg in on_regs:
        dev.write_word(reg, on_regs[reg])
        time.sleep(0.02)
print("    Done")

# Verify
v1_after = dev.read_word(0x04)
print(f"    V1_THR = 0x{v1_after:04X}")

# Check status
status = dev.read_word(0x1D)
print(f"\n[3] Status: 0x{status:04X}, EEBUSY={(status>>14)&1}")

# Store
print("\n[4] STORE to EEPROM (0x25)...")
dev.send_byte(0x25)
time.sleep(5)
print("    Done")

# Final check
status = dev.read_word(0x1D)
v1_final = dev.read_word(0x04)
print(f"\n[5] Final: V1_THR = 0x{v1_final:04X}, STATUS = 0x{status:04X}")

dev.close()

print("\n" + "="*60)
print("POWER CYCLE and verify V1_THR = 0x{:04X}".format(on_regs.get(0x04, 0)))
print("="*60)
