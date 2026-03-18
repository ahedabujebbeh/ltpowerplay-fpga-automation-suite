"""
LTC2937 - Try to recover EEPROM by clearing errors
"""
import time
import ftd2xx as ftd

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

def get_status(dev):
    status = dev.read_word(0x1D)
    return {
        'raw': status,
        'device_ready': (status >> 15) & 1,
        'eebusy': (status >> 14) & 1,
        'seq_state': (status >> 12) & 1,
        'active_state': (status >> 11) & 1,
    }

print("="*60)
print("LTC2937 - EEPROM Recovery Attempt")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Initial status
s = get_status(dev)
print(f"\nInitial: DEVICE_READY={s['device_ready']} EEBUSY={s['eebusy']}")

# Try CLEAR_ALERTB (0x24)
print("\n[1] Trying CLEAR_ALERTB (0x24)...")
dev.send_byte(0x24)
time.sleep(1)
s = get_status(dev)
print(f"    After: DEVICE_READY={s['device_ready']} EEBUSY={s['eebusy']}")

# Try RESTORE_USER (0x26) - reload from EEPROM
print("\n[2] Trying RESTORE_USER (0x26)...")
dev.send_byte(0x26)
time.sleep(2)
s = get_status(dev)
print(f"    After: DEVICE_READY={s['device_ready']} EEBUSY={s['eebusy']}")

# Unlock and try store
print("\n[3] Unlock write protection...")
dev.write_word(0x00, 0x3AA8)

# Make a change
v1 = dev.read_word(0x04)
print(f"    V1_THR = 0x{v1:04X}")

# Try STORE again
print("\n[4] Try STORE_USER (0x25)...")
dev.send_byte(0x25)
time.sleep(3)

# Check
s = get_status(dev)
print(f"    After STORE: DEVICE_READY={s['device_ready']} EEBUSY={s['eebusy']}")

# Try writing to undocumented registers to clear EEPROM state
print("\n[5] Trying undocumented commands...")

# From capture: 0x2C and 0x2E
print("    Sending 0x2C...")
dev.send_byte(0x2C)
time.sleep(1)
s = get_status(dev)
print(f"    After 0x2C: EEBUSY={s['eebusy']}")

print("    Sending 0x2E...")
dev.send_byte(0x2E)
time.sleep(1)
s = get_status(dev)
print(f"    After 0x2E: EEBUSY={s['eebusy']}")

# Try sending with data bytes
print("\n[6] Trying commands with data...")
print("    0x25 with 0x0001...")
dev.write_word(0x25, 0x0001)
time.sleep(2)
s = get_status(dev)
print(f"    After: EEBUSY={s['eebusy']}")

dev.close()

print("\n" + "="*60)
print("If EEBUSY is still 1, the EEPROM may be:")
print("  - Damaged/worn out (exceeded write cycles)")
print("  - Has a CRC error from incomplete write")
print("  - Requires factory reset")
print("="*60)
