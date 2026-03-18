"""
LTC2937 - Decode all status bits properly from datasheet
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

print("="*60)
print("LTC2937 - Full Status Decode")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# STATUS_INFORMATION register 0x1D
status = dev.read_word(0x1D)
print(f"\nSTATUS_INFORMATION (0x1D) = 0x{status:04X} = {status:016b}b")
print(f"\nBit decode (from datasheet):")
print(f"  [15]    DEVICE_READY : {(status >> 15) & 1}")
print(f"  [14]    EEBUSY       : {(status >> 14) & 1}")
print(f"  [13]    ALERTB_STATUS: {(status >> 13) & 1}")
print(f"  [12]    SEQ_STATE    : {(status >> 12) & 1}")  
print(f"  [11]    ACTIVE_STATE : {(status >> 11) & 1}")
print(f"  [10:8]  SEQ_POS      : {(status >> 8) & 0x7}")
print(f"  [7:6]   RESERVED     : {(status >> 6) & 0x3}")
print(f"  [5:0]   V_OK[6:1]    : {status & 0x3F:06b}b")

# STATUS2 register 0x1E
status2 = dev.read_word(0x1E)
print(f"\nSTATUS2 (0x1E) = 0x{status2:04X}")

# STATUS3 register 0x1F
status3 = dev.read_word(0x1F)
print(f"STATUS3 (0x1F) = 0x{status3:04X}")

# Write protection
wp = dev.read_word(0x00)
print(f"\nWRITE_PROTECTION (0x00) = 0x{wp:04X}")
print(f"  {'UNLOCKED' if wp == 0x3AA8 else 'LOCKED'}")

# ON_OFF_CONTROL
on_off = dev.read_word(0x03)
print(f"\nON_OFF_CONTROL (0x03) = 0x{on_off:04X}")
for i in range(6):
    ch = (on_off >> (i*2)) & 0x3
    modes = {0: "ON", 1: "OFF", 2: "MARGIN_LOW", 3: "MARGIN_HIGH"}
    print(f"  CH{i+1}: {modes.get(ch, 'UNKNOWN')}")

# BREAK_RSTB
brk = dev.read_word(0x23)
print(f"\nBREAK_RSTB (0x23) = 0x{brk:04X}")
print(f"  [15]   RSTB          : {(brk >> 15) & 1}")
print(f"  [14:8] BREAK_TIMEOUT : {(brk >> 8) & 0x7F}")
print(f"  [7]    HARD_OFF_ADC  : {(brk >> 7) & 1}")
print(f"  [6]    SEQ_DOWN      : {(brk >> 6) & 1}")
print(f"  [5:0]  BREAK[6:1]    : {brk & 0x3F:06b}b")

dev.close()

print("\n" + "="*60)
print("Analysis:")
print("="*60)
# 0x5803 = 0101 1000 0000 0011
# SEQ_POS = bits 10:8 = 000 = position 0
# But wait - looking at the value...
# 0x5803 = 0101 1000 0000 0011
# bit 15 = 0 (DEVICE_READY = 0)
# bit 14 = 1 (EEBUSY = 1)
# bit 13 = 0 
# bit 12 = 1 (SEQ_STATE = 1)
# bit 11 = 1 (ACTIVE_STATE = 1)
# bits 10:8 = 000
# bits 7:0 = 0000 0011 = V_OK for channels 1,2

print("If DEVICE_READY=0 and EEBUSY=1, the device may not be")
print("fully initialized or there's a persistent EEPROM error.")
print("\nEEBUSY=1 while DEVICE_READY=0 often indicates:")
print("  - EEPROM read at power-up is still in progress")
print("  - EEPROM has CRC error")
print("  - EEPROM is corrupted or worn out")
