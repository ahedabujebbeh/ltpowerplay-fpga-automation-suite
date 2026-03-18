"""
Test QQNpZ protocol for reliable word reads
"""
import ftd2xx
import time

def cmd(h, c, wait=0.15):
    try:
        h.purge(3)
        time.sleep(0.01)
        h.write(c.encode())
        time.sleep(wait)
        response = b''
        for _ in range(6):
            rx = h.getQueueStatus()
            if rx > 0:
                response += h.read(rx)
                if len(response) >= 4:
                    break
            time.sleep(0.02)
        return response.decode('ascii', errors='replace').strip()
    except Exception:
        return ''

addr = 0x55
wa = (addr << 1) & 0xFE
ra = wa | 1

try:
    h = ftd2xx.open(0)
    h.setBaudRate(460800)
    h.setTimeouts(1000, 1000)
    print("Device opened")
    
    # Init
    cmd(h, 'L012C14Z', wait=0.15)
    cmd(h, f'a{addr:02X}b00Z', wait=0.15)
    cmd(h, 'B0000Z', wait=0.15)
    time.sleep(0.15)
    
    print("\n--- Testing QQNpZ protocol ---")
    
    test_regs = [0x10, 0x21, 0x33, 0x35, 0x36, 0x40, 0x44, 0x45, 0x46, 0x50,
                 0x55, 0x58, 0x60, 0x61, 0x7C, 0x7E, 0xB0, 0xB2, 0xD1, 0xE6]
    
    passed = 0
    failed = 0
    
    for reg in test_regs:
        # SMBus protocol with QQNpZ
        c = f'sS{wa:02X}S{reg:02X}sS{ra:02X}QQNpZ'
        r = cmd(h, c, wait=0.2)
        
        hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
        
        if len(hex_chars) >= 4:
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            msb = int(hex_chars[2] + hex_chars[3], 16)
            val = (msb << 8) | lsb
            print(f"  ✓ 0x{reg:02X}: 0x{val:04X} [LSB={lsb:02X} MSB={msb:02X}]")
            passed += 1
        elif len(hex_chars) >= 2:
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            print(f"  ⚠ 0x{reg:02X}: 0x{lsb:02X} (LSB only)")
            failed += 1
        else:
            print(f"  ✗ 0x{reg:02X}: NO RESPONSE (got: '{r}')")
            failed += 1
        
        h.purge(1)
        time.sleep(0.01)
    
    print(f"\n{passed} PASSED, {failed} FAILED")
    
    h.close()
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
