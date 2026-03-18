"""
Test that exactly matches the GUI verification flow.
Run this AFTER closing the GUI to test the fix.
"""
import ftd2xx
import time

class TestDev:
    """Minimal device class matching GUI"""
    def __init__(self, h, addr):
        self.h = h
        self.addr = addr
        self.wa = (addr << 1) & 0xFE
        self.ra = self.wa | 1
    
    def _cmd(self, c, wait=0.15):
        if not self.h:
            return ''
        try:
            self.h.purge(3)
            time.sleep(0.02)
            self.h.write(c.encode())
            time.sleep(wait)
            response = b''
            for _ in range(10):
                rx = self.h.getQueueStatus()
                if rx > 0:
                    response += self.h.read(rx)
                    if len(response) >= 4:
                        break
                time.sleep(0.03)
            return response.decode('ascii', errors='replace').strip()
        except Exception:
            return ''
    
    def read_word(self, reg):
        c = f'w{reg:02X}Z'
        r = self._cmd(c, wait=0.2)
        hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
        if len(hex_chars) >= 4:
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            msb = int(hex_chars[2] + hex_chars[3], 16)
            return (msb << 8) | lsb
        elif len(hex_chars) >= 2:
            return int(hex_chars[0] + hex_chars[1], 16)
        return None
    
    def write_byte(self, reg, data):
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(c)
    
    def set_page(self, page):
        return self.write_byte(0x00, page)


def verify_register(dev, reg_addr, expected_value, reg_len=2):
    """Retry logic matching GUI"""
    actual = None
    
    for attempt in range(3):
        try:
            actual = dev.read_word(reg_addr)
            if actual is not None:
                break
            # Full bus re-init with address
            time.sleep(0.05)
            dev._cmd('B0000Z', wait=0.1)
            dev._cmd(f'a{dev.addr:02X}b00Z', wait=0.1)
            time.sleep(0.05)
        except Exception:
            time.sleep(0.05)
    
    return actual


def main():
    print("="*60)
    print("GUI-Matching Verification Test")
    print("="*60)
    
    addr = 0x55
    
    try:
        h = ftd2xx.open(0)
        h.setBaudRate(460800)
        h.setTimeouts(1000, 1000)
        print(f"Device opened: {h.getDeviceInfo()}")
    except Exception as e:
        print(f"Failed to open: {e}")
        print("Make sure the GUI is closed first!")
        return
    
    dev = TestDev(h, addr)
    
    # Init sequence matching GUI _verify_programming
    print("\nInitializing (matching GUI)...")
    dev._cmd('L012C14Z', wait=0.2)
    dev._cmd(f'a{addr:02X}b00Z', wait=0.2)
    dev._cmd('B0000Z', wait=0.2)
    time.sleep(0.2)
    
    # Test Global registers (sample)
    global_regs = [0x10, 0x33, 0x35, 0x36, 0x55, 0x58, 0x7C, 0x7E, 0xB0, 0xD1, 0xE6, 0xF5]
    
    print("\n--- Global Registers ---")
    passed = 0
    failed = 0
    
    for reg in global_regs:
        val = verify_register(dev, reg, 0)
        if val is not None:
            print(f"  ✓ 0x{reg:02X}: 0x{val:04X}")
            passed += 1
        else:
            print(f"  ✗ 0x{reg:02X}: NO RESPONSE")
            failed += 1
        time.sleep(0.03)
    
    # Test Page 0 registers (sample)
    print("\n--- Page 0 (with re-init before page) ---")
    dev._cmd('B0000Z', wait=0.1)
    dev._cmd(f'a{addr:02X}b00Z', wait=0.1)
    time.sleep(0.1)
    dev.set_page(0)
    time.sleep(0.1)
    
    page0_regs = [0x01, 0x02, 0x21, 0x27, 0x38, 0x40, 0x42, 0x44, 0x45, 0x46, 0x50, 0x60, 0x61]
    
    for reg in page0_regs:
        val = verify_register(dev, reg, 0)
        if val is not None:
            print(f"  ✓ 0x{reg:02X}: 0x{val:04X}")
            passed += 1
        else:
            print(f"  ✗ 0x{reg:02X}: NO RESPONSE")
            failed += 1
        time.sleep(0.03)
    
    # Test Page 1 
    print("\n--- Page 1 (with re-init before page) ---")
    dev._cmd('B0000Z', wait=0.1)
    dev._cmd(f'a{addr:02X}b00Z', wait=0.1)
    time.sleep(0.1)
    dev.set_page(1)
    time.sleep(0.1)
    
    for reg in page0_regs:  # Same regs for page 1
        val = verify_register(dev, reg, 0)
        if val is not None:
            print(f"  ✓ 0x{reg:02X}: 0x{val:04X}")
            passed += 1
        else:
            print(f"  ✗ 0x{reg:02X}: NO RESPONSE")
            failed += 1
        time.sleep(0.03)
    
    print("\n" + "="*60)
    print(f"SUMMARY: {passed} PASSED, {failed} FAILED")
    print("="*60)
    
    h.close()
    print("Device closed.")

if __name__ == '__main__':
    main()
