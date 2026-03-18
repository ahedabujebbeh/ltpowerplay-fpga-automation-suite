"""
LTC2937 - Program with delayed sequencer enable
1. Program OFF config and store
2. Program ON config BUT keep ON_OFF at OFF values (0x1111)
3. Store to EEPROM
4. Then write ON_OFF to enable sequencer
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

print("="*60)
print("LTC2937 - Program with Delayed Sequencer Enable")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Load configs
on_regs = load_config(ON_FILE)
print(f"\nTarget config V1_THR = 0x{on_regs.get(0x04, 0):04X}")
print(f"Target config ON_OFF = 0x{on_regs.get(0x03, 0):04X}")

# STEP 1: Unlock
print("\n[1] Unlock write protection")
dev.write_word(0x00, 0x3AA8)
time.sleep(0.1)

# STEP 2: Write ON config but with ON_OFF = 0x1111 (disabled)
print("\n[2] Program ALL registers with sequencer DISABLED (ON_OFF=0x1111)")
for reg in range(0x01, 0x24):
    if reg in on_regs:
        if reg == 0x03:  # ON_OFF_CONTROL - keep disabled
            dev.write_word(reg, 0x1111)
            print(f"    0x03 ON_OFF = 0x1111 (disabled)")
        else:
            dev.write_word(reg, on_regs[reg])
        time.sleep(0.02)

# Verify V1_THR
v1 = dev.read_word(0x04)
on_off = dev.read_word(0x03)
print(f"\n    Verify: V1_THR=0x{v1:04X}, ON_OFF=0x{on_off:04X}")

# STEP 3: Check status - should not be sequencing
status = dev.read_word(0x1D)
print(f"\n[3] Status: 0x{status:04X}")
print(f"    EEBUSY={(status>>14)&1}, SEQ_STATE={(status>>12)&1}")

# STEP 4: Store to EEPROM
print("\n[4] STORE to EEPROM...")
dev.send_byte(0x25)
print("    Waiting 5 seconds...")
time.sleep(5)

# STEP 5: Now write the real ON_OFF value to enable sequencer
print("\n[5] Enable sequencer: ON_OFF = 0x{:04X}".format(on_regs.get(0x03, 0x1000)))
dev.write_word(0x03, on_regs.get(0x03, 0x1000))
time.sleep(0.5)

# Check
on_off_final = dev.read_word(0x03)
status_final = dev.read_word(0x1D)
print(f"    ON_OFF = 0x{on_off_final:04X}")
print(f"    STATUS = 0x{status_final:04X}")

# Final verify
print("\n[6] Final verification:")
print(f"    V1_THR = 0x{dev.read_word(0x04):04X} (expected 0x{on_regs.get(0x04, 0):04X})")

dev.close()

print("\n" + "="*60)
print("POWER CYCLE and check if V1_THR = 0x{:04X}".format(on_regs.get(0x04, 0)))
print("NOTE: ON_OFF will be 0x1111 after power cycle (sequencer disabled)")
print("      You'll need to write ON_OFF=0x{:04X} to re-enable".format(on_regs.get(0x03, 0)))
print("="*60)
