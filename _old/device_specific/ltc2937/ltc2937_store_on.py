"""
LTC2937 - Just store ON config and verify
EEBUSY might be OK at 1 - the OFF config stored successfully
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
            return (int(r[2:4], 16) << 8) | int(r[0:2], 16)
        return None
    
    def write_word(self, reg, data):
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{data&0xFF:02X}S{(data>>8)&0xFF:02X}pZ')
    
    def send_byte(self, cmd):
        return self._cmd(f'sS{self.wa:02X}S{cmd:02X}pZ', wait=1.0)

def load_config(filename):
    tree = ET.parse(filename)
    regs = {}
    for r in tree.findall('.//Reg'):
        regs[int(r.get('cmd'), 16)] = int(r.get('hex'), 16)
    return regs

print("="*60)
print("LTC2937 - Store ON Config (ignoring EEBUSY)")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Current state
v1_before = dev.read_word(0x04)
print(f"\nCurrent V1_THR = 0x{v1_before:04X}")

# Load ON config
on_regs = load_config(ON_FILE)
target_v1 = on_regs.get(0x04, 0)
print(f"Target V1_THR = 0x{target_v1:04X}")

if v1_before == target_v1:
    print("\nAlready at target value! Testing store...")
else:
    # Unlock and program
    print("\n[1] Unlock write protection")
    dev.write_word(0x00, 0x3AA8)
    
    print("\n[2] Program ON config registers")
    for reg in range(0x01, 0x24):
        if reg in on_regs:
            dev.write_word(reg, on_regs[reg])
            time.sleep(0.02)
    
    # Verify
    v1_after = dev.read_word(0x04)
    print(f"    V1_THR = 0x{v1_after:04X}")

# Store
print("\n[3] STORE to EEPROM (0x25)...")
dev.send_byte(0x25)
print("    Waiting 10 seconds for EEPROM write...")
time.sleep(10)

# Final check
v1_final = dev.read_word(0x04)
print(f"\n[4] Final V1_THR = 0x{v1_final:04X}")

dev.close()

print("\n" + "="*60)
print(f"Target V1_THR after power cycle: 0x{target_v1:04X}")
print("POWER CYCLE NOW and we'll check if it persisted!")
print("="*60)
