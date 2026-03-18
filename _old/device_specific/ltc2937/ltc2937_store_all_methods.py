"""
LTC2937 EEPROM Store - Try ALL possible methods
"""
import time
import ftd2xx as ftd

class DC1613A:
    def __init__(self, addr=0x49):
        self.addr = addr
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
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
        print(f"  CMD: {c}")
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        result = r.decode('ascii', errors='replace').strip()
        if result:
            print(f"  RSP: '{result}'")
        return result
    
    def read_word(self, reg):
        c = f'w{reg:02X}Z'
        r = self._cmd(c, wait=0.1)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_word(self, reg, data):
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(c)
    
    def write_byte(self, reg, data):
        """Write byte command (command + 1 byte data)"""
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(c, wait=0.5)
    
    def send_byte(self, cmd):
        """Send byte command (just command code)"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)

print("="*60)
print("LTC2937 EEPROM Store - Testing ALL Methods")
print("="*60)

dev = DC1613A(0x49)
dev.open()

# Read current V1_THR
print("\n[1] Read V1_THR before:")
v1 = dev.read_word(0x04)
print(f"    V1_THR = 0x{v1:04X}")

# Toggle value
new_v1 = 0x9B22 if v1 != 0x9B22 else 0x9B24
print(f"\n[2] Will change V1_THR to: 0x{new_v1:04X}")

# Unlock
print("\n[3] Unlock write protection:")
dev.write_word(0x00, 0x3AA8)

# Write
print(f"\n[4] Write V1_THR = 0x{new_v1:04X}:")
dev.write_word(0x04, new_v1)

# Verify
v1_check = dev.read_word(0x04)
print(f"    Verify: 0x{v1_check:04X}")

print("\n" + "="*60)
print("Testing STORE methods one at a time")
print("="*60)

methods = [
    ("Method 1: send_byte(0x25) - just command code", lambda: dev.send_byte(0x25)),
    ("Method 2: write_byte(0x25, 0x00)", lambda: dev.write_byte(0x25, 0x00)),
    ("Method 3: write_word(0x25, 0x0000)", lambda: dev.write_word(0x25, 0x0000)),
    ("Method 4: write_byte(0x25, 0x01)", lambda: dev.write_byte(0x25, 0x01)),
    ("Method 5: write_word(0x25, 0x0001)", lambda: dev.write_word(0x25, 0x0001)),
    # Try undocumented registers from pcap
    ("Method 6: write_byte(0x2C, 0x00) - from pcap", lambda: dev.write_byte(0x2C, 0x00)),
    ("Method 7: write_byte(0x2E, 0x00) - from pcap", lambda: dev.write_byte(0x2E, 0x00)),
]

print("\nWhich method to try? (1-7, or 'all' to try all sequentially)")
choice = input("Enter choice: ").strip()

if choice == 'all':
    for name, func in methods:
        print(f"\n{name}")
        func()
        time.sleep(1)
else:
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(methods):
            name, func = methods[idx]
            print(f"\n{name}")
            func()
    except:
        print("Invalid choice")

print("\n[5] Waiting 5 seconds for EEPROM write...")
time.sleep(5)

# Final verify
print("\n[6] Final verify V1_THR:")
v1_final = dev.read_word(0x04)
print(f"    V1_THR = 0x{v1_final:04X}")

dev.close()

print("\n" + "="*60)
print(f"Expected after power cycle: 0x{new_v1:04X}")
print("="*60)
