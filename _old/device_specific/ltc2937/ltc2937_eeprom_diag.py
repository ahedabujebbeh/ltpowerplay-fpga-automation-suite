"""
LTC2937 - Check EEPROM Status and Try Store with Status Check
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

print("="*60)
print("LTC2937 EEPROM Diagnostics")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Read status registers
print("\n[1] Status Registers:")
status = dev.read_word(0x1D)  # STATUS_INFORMATION
print(f"    0x1D STATUS_INFORMATION = 0x{status:04X}")
print(f"         Bit 15 (DEVICE_READY): {(status >> 15) & 1}")
print(f"         Bit 14 (EEBUSY):       {(status >> 14) & 1}")
print(f"         Bit 13 (ALERTB_STATE): {(status >> 13) & 1}")
print(f"         Bit 12 (SEQ_STATE):    {(status >> 12) & 1}")

# Read write protection
wp = dev.read_word(0x00)
print(f"\n    0x00 WRITE_PROTECTION = 0x{wp:04X}")
print(f"         (0x3AA8 = unlocked, other = locked)")

# Check if EEPROM busy
print("\n[2] Checking EEPROM busy flag...")
for i in range(5):
    status = dev.read_word(0x1D)
    eebusy = (status >> 14) & 1
    print(f"    EEBUSY = {eebusy}")
    if eebusy:
        time.sleep(0.5)
    else:
        break

# Now try proper store sequence
print("\n[3] Proper STORE sequence:")

# Step 1: Unlock
print("    a) Unlock write protection")
dev.write_word(0x00, 0x3AA8)
time.sleep(0.1)
wp = dev.read_word(0x00)
print(f"       WP register = 0x{wp:04X}")

# Step 2: Make a small change
v1_before = dev.read_word(0x04)
new_v1 = 0x9B28 if v1_before != 0x9B28 else 0x9B2A
print(f"\n    b) Change V1_THR from 0x{v1_before:04X} to 0x{new_v1:04X}")
dev.write_word(0x04, new_v1)
v1_after = dev.read_word(0x04)
print(f"       V1_THR now = 0x{v1_after:04X}")

# Step 3: Issue STORE command
print("\n    c) Issue STORE_USER command (0x25)")
# According to LTC2937 datasheet, STORE_USER is a "send byte" command
print("       Command: sS92S25pZ")
dev._cmd(f'sS{dev.wa:02X}S25pZ', wait=0.5)

# Step 4: Wait and poll EEBUSY
print("\n    d) Polling EEBUSY flag...")
for i in range(20):
    status = dev.read_word(0x1D)
    eebusy = (status >> 14) & 1
    print(f"       Poll {i+1}: EEBUSY = {eebusy}")
    if eebusy == 0:
        print("       EEPROM write complete!")
        break
    time.sleep(0.5)
else:
    print("       TIMEOUT waiting for EEBUSY!")

# Final check
print("\n[4] Final verification:")
v1_final = dev.read_word(0x04)
print(f"    V1_THR = 0x{v1_final:04X}")

dev.close()

print("\n" + "="*60)
print(f"Expected after power cycle: 0x{new_v1:04X}")
print("POWER CYCLE and check if this value persists!")
print("="*60)
