"""
LTC2937 EEPROM Store Debug Script
Test different methods to store to EEPROM
"""
import time
try:
    import ftd2xx as ftd
except ImportError:
    print("ERROR: pip install ftd2xx")
    exit(1)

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
        if self.h:
            self.h.close()
            
    def _cmd(self, c, wait=0.15):
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_word(self, reg):
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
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
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(c)
    
    def send_byte(self, cmd):
        """Send just the command byte (no data)"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)
    
    def send_byte_only(self, cmd):
        """Send command with no register/data - just address + command"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)


def main():
    dev = DC1613A(0x49)
    
    print("="*60)
    print("LTC2937 EEPROM Store Debug")
    print("="*60)
    
    if not dev.open():
        print("Failed to open DC1613A")
        return
    
    print("✓ Connected to DC1613A")
    
    # Read device ID
    dev_id = dev.read_word(0x23)
    print(f"\nDevice ID: 0x{dev_id:04X}" if dev_id else "Device ID: READ ERROR")
    
    # Read current write protection
    wp = dev.read_word(0x00)
    print(f"Write Protection (0x00): 0x{wp:04X}" if wp else "WP: READ ERROR")
    
    # Read a test register we can verify
    test_reg = dev.read_word(0x04)  # V1_THR
    print(f"V1_THR (0x04): 0x{test_reg:04X}" if test_reg else "V1_THR: READ ERROR")
    
    print("\n" + "="*60)
    print("Testing EEPROM Store Methods...")
    print("="*60)
    
    # First, unlock write protection
    print("\n[1] Unlocking write protection...")
    dev.write_word(0x00, 0x3AA8)
    time.sleep(0.1)
    wp = dev.read_word(0x00)
    print(f"    WP after unlock: 0x{wp:04X}" if wp else "    WP: READ ERROR")
    
    if wp != 0x3AA8:
        print("    WARNING: Write protection may not be unlocked!")
    
    # Try different store methods
    print("\n[2] Select EEPROM store method to try:")
    print("    1. write_word(0x25, 0x0000)")
    print("    2. write_word(0x25, 0x0001)")
    print("    3. send_byte(0x25) - command only")
    print("    4. write_byte(0x25, 0x00)")
    print("    5. Try ALL methods in sequence")
    print("    6. Read STORE_USER register first, then write")
    
    choice = input("\nEnter choice (1-6): ").strip()
    
    if choice == '1':
        print("\nTrying: write_word(0x25, 0x0000)")
        result = dev.write_word(0x25, 0x0000)
        print(f"    Result: {result}")
        
    elif choice == '2':
        print("\nTrying: write_word(0x25, 0x0001)")
        result = dev.write_word(0x25, 0x0001)
        print(f"    Result: {result}")
        
    elif choice == '3':
        print("\nTrying: send_byte(0x25)")
        result = dev.send_byte(0x25)
        print(f"    Result: {result}")
        
    elif choice == '4':
        print("\nTrying: write_byte(0x25, 0x00)")
        result = dev.write_byte(0x25, 0x00)
        print(f"    Result: {result}")
        
    elif choice == '5':
        print("\nTrying ALL methods with delays...")
        
        # Re-unlock before each attempt
        print("\n  Method A: write_word(0x25, 0x0000)")
        dev.write_word(0x00, 0x3AA8)  # Unlock
        time.sleep(0.1)
        result = dev.write_word(0x25, 0x0000)
        print(f"    Result: {result}")
        time.sleep(2)
        
        print("\n  Method B: send_byte(0x25)")
        dev.write_word(0x00, 0x3AA8)  # Unlock
        time.sleep(0.1)
        result = dev.send_byte(0x25)
        print(f"    Result: {result}")
        time.sleep(2)
        
    elif choice == '6':
        print("\nReading STORE_USER register first...")
        store_val = dev.read_word(0x25)
        print(f"    STORE_USER (0x25) current value: 0x{store_val:04X}" if store_val is not None else "    READ ERROR")
        
        print("\nNow writing 0x0000 to STORE_USER...")
        result = dev.write_word(0x25, 0x0000)
        print(f"    Result: {result}")
    
    print("\n[3] Waiting 3 seconds for EEPROM write...")
    time.sleep(3)
    
    # Re-read the test register
    print("\n[4] Verifying (re-reading registers)...")
    wp = dev.read_word(0x00)
    print(f"    WP (0x00): 0x{wp:04X}" if wp else "    WP: READ ERROR")
    
    test_reg2 = dev.read_word(0x04)
    print(f"    V1_THR (0x04): 0x{test_reg2:04X}" if test_reg2 else "    V1_THR: READ ERROR")
    
    print("\n" + "="*60)
    print("Now power cycle the board and run this script again")
    print("to check if values persisted.")
    print("="*60)
    
    # Option to read after power cycle
    input("\nPress Enter after power cycle to read values...")
    
    # Need to re-open connection after power cycle
    dev.close()
    time.sleep(1)
    dev.open()
    
    print("\nReading after power cycle:")
    wp = dev.read_word(0x00)
    print(f"    WP (0x00): 0x{wp:04X}" if wp else "    WP: READ ERROR")
    
    test_reg3 = dev.read_word(0x04)
    print(f"    V1_THR (0x04): 0x{test_reg3:04X}" if test_reg3 else "    V1_THR: READ ERROR")
    
    dev.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
