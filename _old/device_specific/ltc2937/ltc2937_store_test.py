"""
FTDI Traffic Monitor
Captures traffic between LTpowerPlay and DC1613A

Method: We'll use a "man in the middle" approach by opening the FTDI device
and logging all traffic. BUT - we can't do this while LTpowerPlay is using it.

Alternative: Use FTDI's MPSSE mode logging or PortMon/USBPcap

For now, let's try a different approach:
1. Open LTpowerPlay and do the STORE operation
2. Check if there's a specific command sequence we're missing

Based on LTC2937 datasheet, the EEPROM store sequence should be:
1. Unlock write protection (write 0x3AA8 to reg 0x00)
2. Write all configuration registers
3. Write to STORE_USER (reg 0x25) - this triggers EEPROM write
4. Wait for EEPROM write to complete (can take 100-200ms per word)

Let's test if maybe STORE_USER needs a specific value or sequence.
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
        r = self._cmd(c)
        print(f"  write_word(0x{reg:02X}, 0x{data:04X}) -> '{r}'")
        return r
    
    def send_byte_cmd(self, cmd):
        """Send command byte only (no data) - like PMBus send byte"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        r = self._cmd(c, wait=0.5)
        print(f"  send_byte_cmd(0x{cmd:02X}) -> '{r}'")
        return r

def main():
    dev = DC1613A(0x49)
    dev.open()
    
    print("="*60)
    print("LTC2937 EEPROM Store Test - Multiple Methods")
    print("="*60)
    
    # Read a test register to verify before
    v1_before = dev.read_word(0x04)
    print(f"\nV1_THR before: 0x{v1_before:04X}")
    
    # Change a value to test
    new_v1 = 0x9B20 if v1_before == 0x9B1E else 0x9B1E
    print(f"Will change V1_THR to: 0x{new_v1:04X}")
    
    input("\nPress Enter to start EEPROM store test...")
    
    # Step 1: Unlock
    print("\n[Step 1] Unlocking write protection...")
    dev.write_word(0x00, 0x3AA8)
    time.sleep(0.1)
    wp = dev.read_word(0x00)
    print(f"  WP = 0x{wp:04X} {'(unlocked)' if wp == 0x3AA8 else '(locked!)'}")
    
    # Step 2: Write the test register
    print("\n[Step 2] Writing V1_THR...")
    dev.write_word(0x04, new_v1)
    time.sleep(0.05)
    v1_after_write = dev.read_word(0x04)
    print(f"  V1_THR after write: 0x{v1_after_write:04X}")
    
    # Step 3: Try different STORE methods
    print("\n[Step 3] Testing EEPROM store methods...")
    print("\nWhich method to try?")
    print("  1. write_word(0x25, 0x0000)")
    print("  2. write_word(0x25, 0x0001)")  
    print("  3. write_word(0x25, 0xFFFF)")
    print("  4. send_byte_cmd(0x25) - command only, no data")
    print("  5. Write 0x25 then read back")
    print("  6. Try all methods")
    
    choice = input("\nChoice (1-6): ").strip()
    
    if choice == '1':
        print("\nMethod 1: write_word(0x25, 0x0000)")
        dev.write_word(0x25, 0x0000)
    elif choice == '2':
        print("\nMethod 2: write_word(0x25, 0x0001)")
        dev.write_word(0x25, 0x0001)
    elif choice == '3':
        print("\nMethod 3: write_word(0x25, 0xFFFF)")
        dev.write_word(0x25, 0xFFFF)
    elif choice == '4':
        print("\nMethod 4: send_byte_cmd(0x25)")
        dev.send_byte_cmd(0x25)
    elif choice == '5':
        print("\nMethod 5: write then read 0x25")
        dev.write_word(0x25, 0x0000)
        time.sleep(0.5)
        store_status = dev.read_word(0x25)
        print(f"  STORE_USER readback: 0x{store_status:04X}" if store_status else "  READ ERROR")
    elif choice == '6':
        print("\nTrying ALL methods with delays...")
        
        # Re-unlock before each
        print("\n  --- Method A: write_word(0x25, 0x0000) ---")
        dev.write_word(0x00, 0x3AA8)
        time.sleep(0.05)
        dev.write_word(0x25, 0x0000)
        time.sleep(2)
        
        print("\n  --- Method B: send_byte_cmd(0x25) ---")
        dev.write_word(0x00, 0x3AA8)
        time.sleep(0.05)
        dev.send_byte_cmd(0x25)
        time.sleep(2)
        
        print("\n  --- Method C: write_word(0x25, 0x0001) ---")
        dev.write_word(0x00, 0x3AA8)
        time.sleep(0.05)
        dev.write_word(0x25, 0x0001)
        time.sleep(2)
    
    # Wait for EEPROM
    print("\n[Step 4] Waiting 5 seconds for EEPROM write...")
    time.sleep(5)
    
    # Verify
    print("\n[Step 5] Verifying (before power cycle)...")
    v1_verify = dev.read_word(0x04)
    print(f"  V1_THR = 0x{v1_verify:04X}")
    
    dev.close()
    
    print("\n" + "="*60)
    print("NOW: Power cycle the board, then run this script again")
    print("and check if V1_THR kept the new value.")
    print("="*60)
    print(f"\nExpected value after power cycle: 0x{new_v1:04X}")
    print(f"Original value was: 0x{v1_before:04X}")


if __name__ == "__main__":
    main()
