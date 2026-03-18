"""
LTC2937 - Investigate undocumented registers 0x2C and 0x2E from USB capture
These might be related to EEPROM operations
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
print("LTC2937 - Investigate Undocumented Registers")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Read standard and extended registers
print("\nReading extended register range:")
for reg in range(0x24, 0x30):
    val = dev.read_word(reg)
    if val is not None:
        print(f"  0x{reg:02X}: 0x{val:04X}")

# Commands from capture: sS92S2EpZ and sS92S2CpZ
# These are send_byte commands to 0x2E and 0x2C
print("\n" + "="*60)
print("Testing commands from USB capture")
print("="*60)

# Check status before
status = dev.read_word(0x1D)
print(f"\nStatus before: 0x{status:04X}")
print(f"  EEBUSY = {(status >> 14) & 1}")

# Try the commands from the capture
print("\nSending 0x2C (from capture)...")
dev.send_byte(0x2C)
time.sleep(1)

status = dev.read_word(0x1D)
print(f"Status after 0x2C: 0x{status:04X}, EEBUSY = {(status >> 14) & 1}")

print("\nSending 0x2E (from capture)...")
dev.send_byte(0x2E)
time.sleep(1)

status = dev.read_word(0x1D)
print(f"Status after 0x2E: 0x{status:04X}, EEBUSY = {(status >> 14) & 1}")

# Now try the documented STORE command
print("\nSending 0x25 (STORE_USER)...")
dev.send_byte(0x25)
time.sleep(2)

status = dev.read_word(0x1D)
print(f"Status after 0x25: 0x{status:04X}, EEBUSY = {(status >> 14) & 1}")

dev.close()
print("\nDone")
