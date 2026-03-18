"""
LTC2937 - Use undocumented EEPROM commands from Wireshark capture
Part5 shows: 0x2E, 0x2E, 0x2D, 0x2C sequence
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
        print(f"  >> {c}")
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
        return self._cmd(f'sS{self.wa:02X}S{cmd:02X}pZ', wait=0.5)

def load_config(filename):
    tree = ET.parse(filename)
    regs = {}
    for r in tree.findall('.//Reg'):
        regs[int(r.get('cmd'), 16)] = int(r.get('hex'), 16)
    return regs

print("="*60)
print("LTC2937 - Using Undocumented EEPROM Commands from Capture")
print("="*60)
print("\nCapture shows this sequence for EEPROM store:")
print("  1. sS92S2EpZ (send byte 0x2E)")
print("  2. sS92S2EpZ (send byte 0x2E again)")
print("  3. sS92S2DpZ (send byte 0x2D)")
print("  4. sS92S2CpZ (send byte 0x2C)")

dev = DC1613A(0x49)
dev.open()

# Current state
v1_before = dev.read_word(0x04)
print(f"\nCurrent V1_THR = 0x{v1_before:04X}")

# Load config
on_regs = load_config(ON_FILE)
target = on_regs.get(0x04, 0)
print(f"Target V1_THR = 0x{target:04X}")

# Program if needed
if v1_before != target:
    print("\n[1] Program ON config...")
    dev.write_word(0x00, 0x3AA8)  # Unlock
    for reg in range(0x01, 0x24):
        if reg in on_regs:
            dev.write_word(reg, on_regs[reg])
            time.sleep(0.02)
    v1 = dev.read_word(0x04)
    print(f"    V1_THR = 0x{v1:04X}")

# Now use the undocumented store sequence
print("\n[2] Executing undocumented EEPROM store sequence...")

print("\n    Step 1: send_byte(0x2E)")
dev.send_byte(0x2E)
time.sleep(0.5)

print("\n    Step 2: send_byte(0x2E)")
dev.send_byte(0x2E)
time.sleep(0.5)

print("\n    Step 3: send_byte(0x2D)")
dev.send_byte(0x2D)
time.sleep(0.5)

print("\n    Step 4: send_byte(0x2C)")
dev.send_byte(0x2C)
time.sleep(2)

print("\n[3] Waiting 5 seconds...")
time.sleep(5)

# Verify
v1_final = dev.read_word(0x04)
print(f"\n[4] Final V1_THR = 0x{v1_final:04X}")

dev.close()

print("\n" + "="*60)
print(f"POWER CYCLE and check if V1_THR = 0x{target:04X}")
print("="*60)
