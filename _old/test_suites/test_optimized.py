"""
Quick test of the optimized verification flow.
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

def read_word(h, reg):
    c = f'w{reg:02X}Z'
    r = cmd(h, c, wait=0.2)
    hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        return (msb << 8) | lsb
    return None

addr = 0x55

try:
    h = ftd2xx.open(0)
    h.setBaudRate(460800)
    h.setTimeouts(1000, 1000)
    print(f"Opened: {h.getDeviceInfo()['description']}")
    
    # Init
    cmd(h, 'L012C14Z', wait=0.15)
    cmd(h, f'a{addr:02X}b00Z', wait=0.15)
    cmd(h, 'B0000Z', wait=0.15)
    time.sleep(0.15)
    
    print("\n--- Quick Readback Test (20 registers) ---")
    start_time = time.time()
    
    test_regs = [0x10, 0x33, 0x35, 0x36, 0x55, 0x58, 0x7C, 0x7E, 0xB0, 0xB2,
                 0xD1, 0xE6, 0xF5, 0x21, 0x27, 0x38, 0x40, 0x42, 0x44, 0x46]
    
    passed = 0
    failed = 0
    
    for reg in test_regs:
        val = read_word(h, reg)
        if val is not None:
            print(f"  ✓ 0x{reg:02X}: 0x{val:04X}")
            passed += 1
        else:
            print(f"  ✗ 0x{reg:02X}: NO RESPONSE")
            failed += 1
        
        # Quick bus flush
        h.purge(1)
        time.sleep(0.01)
    
    elapsed = time.time() - start_time
    
    print(f"\n{passed} PASSED, {failed} FAILED in {elapsed:.1f}s")
    print(f"Average: {elapsed/len(test_regs):.2f}s per register")
    
    h.close()
    
except Exception as e:
    print(f"Error: {e}")
