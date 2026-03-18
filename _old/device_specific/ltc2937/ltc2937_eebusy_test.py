"""
LTC2937 - Try to get EEBUSY to clear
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
            return (int(r[2:4], 16) << 8) | int(r[0:2], 16)
        return None
    
    def write_word(self, reg, data):
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{data&0xFF:02X}S{(data>>8)&0xFF:02X}pZ')
    
    def send_byte(self, cmd):
        return self._cmd(f'sS{self.wa:02X}S{cmd:02X}pZ', wait=0.5)

print("="*60)
print("LTC2937 - EEBUSY Investigation")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Initial status
status = dev.read_word(0x1D)
print(f"\n[1] Initial STATUS = 0x{status:04X}")
print(f"    DEVICE_READY = {(status>>15)&1}")
print(f"    EEBUSY = {(status>>14)&1}")
print(f"    SEQ_STATE = {(status>>12)&1}")
print(f"    ACTIVE_STATE = {(status>>11)&1}")

# Try CLEAR_ALERTB
print("\n[2] CLEAR_ALERTB (0x24)...")
dev.send_byte(0x24)
time.sleep(0.5)
status = dev.read_word(0x1D)
print(f"    STATUS = 0x{status:04X}, EEBUSY = {(status>>14)&1}")

# Try RESTORE_USER
print("\n[3] RESTORE_USER (0x26)...")
dev.send_byte(0x26)
time.sleep(2)
status = dev.read_word(0x1D)
print(f"    STATUS = 0x{status:04X}, EEBUSY = {(status>>14)&1}")

# Check if maybe bit 14 means something else
# Let's look at raw binary
print("\n[4] Raw status analysis:")
status = dev.read_word(0x1D)
print(f"    STATUS = 0x{status:04X} = {status:016b}b")

# Check if EEBUSY actually does clear during/after store
print("\n[5] Watch EEBUSY during STORE...")
dev.write_word(0x00, 0x3AA8)  # Unlock
dev.send_byte(0x25)  # STORE
for i in range(10):
    time.sleep(0.1)
    status = dev.read_word(0x1D)
    eebusy = (status >> 14) & 1
    print(f"    t={i*100}ms: EEBUSY = {eebusy}")

dev.close()

print("\n" + "="*60)
print("Analysis: If EEBUSY never goes to 0, either:")
print("  1. The datasheet bit mapping is different")
print("  2. EEPROM has an error/is damaged")
print("  3. Some precondition is not met")
print("="*60)
