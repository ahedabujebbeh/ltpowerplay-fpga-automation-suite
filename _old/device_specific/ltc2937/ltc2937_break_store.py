"""
LTC2937 - Try BREAK sequence before STORE
Datasheet says bit 6 of BREAK_RSTB (0x23) is SEQ_DOWN - write 1 to force sequence down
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

print("="*60)
print("LTC2937 - BREAK Sequence Before STORE")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Read initial state
status = dev.read_word(0x1D)
break_reg = dev.read_word(0x23)
print(f"\nInitial state:")
print(f"  STATUS (0x1D) = 0x{status:04X}")
print(f"    EEBUSY = {(status >> 14) & 1}, SEQ_STATE = {(status >> 12) & 1}")
print(f"  BREAK_RSTB (0x23) = 0x{break_reg:04X}")

# Unlock write protection
print("\nUnlocking write protection...")
dev.write_word(0x00, 0x3AA8)

# BREAK the sequence by setting SEQ_DOWN (bit 6)
# Current value is 0x0457, set bit 6 = 0x0457 | 0x0040 = 0x0457 | 0x40 = 0x0457 but bit 6 is in low byte
# bit 6 = 0x40
print("\nSetting BREAK (SEQ_DOWN bit 6) to stop sequence...")
new_break = break_reg | 0x0040  # Set bit 6
print(f"  Writing 0x{new_break:04X} to BREAK_RSTB")
dev.write_word(0x23, new_break)
time.sleep(0.5)

# Check status
status = dev.read_word(0x1D)
print(f"\nAfter BREAK:")
print(f"  STATUS = 0x{status:04X}")
print(f"    EEBUSY = {(status >> 14) & 1}, SEQ_STATE = {(status >> 12) & 1}")

# Now try STORE
print("\nIssuing STORE_USER (0x25)...")
dev.send_byte(0x25)
time.sleep(2)

# Check status
for i in range(5):
    status = dev.read_word(0x1D)
    eebusy = (status >> 14) & 1
    print(f"  Poll {i+1}: STATUS = 0x{status:04X}, EEBUSY = {eebusy}")
    if eebusy == 0:
        print("  EEPROM write complete!")
        break
    time.sleep(1)

# Clear the BREAK by writing 0
print("\nClearing BREAK...")
dev.write_word(0x23, break_reg & ~0x0040)
time.sleep(0.5)

status = dev.read_word(0x1D)
print(f"Final STATUS = 0x{status:04X}")

dev.close()
