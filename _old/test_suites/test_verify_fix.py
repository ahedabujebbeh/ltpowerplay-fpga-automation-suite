"""
Test LTC3888 verification with the updated read logic.
This tests the same flow as the GUI verification.
"""
import ftd2xx
import time

def cmd(h, c, wait=0.15):
    """Send command and get response with retry"""
    try:
        h.purge(3)
        time.sleep(0.01)
        h.write(c.encode())
        time.sleep(wait)
        response = b''
        for _ in range(5):
            rx = h.getQueueStatus()
            if rx > 0:
                response += h.read(rx)
                if len(response) >= 4:
                    break
            time.sleep(0.02)
        return response.decode('ascii', errors='replace').strip()
    except Exception as e:
        print(f"cmd error: {e}")
        return ''

def read_word(h, reg):
    """Read word using 'w' shortcut"""
    c = f'w{reg:02X}Z'
    r = cmd(h, c, wait=0.1)
    hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        return (msb << 8) | lsb
    elif len(hex_chars) >= 2:
        return int(hex_chars[0] + hex_chars[1], 16)
    return None

def read_word_with_retry(h, reg):
    """Read word with retry and bus recovery"""
    for attempt in range(3):
        val = read_word(h, reg)
        if val is not None:
            return val
        # Bus recovery
        time.sleep(0.05)
        cmd(h, 'B0000Z', wait=0.05)
        time.sleep(0.02)
    return None

def main():
    print("="*60)
    print("LTC3888 Verification Test with Retry Logic")
    print("="*60)
    
    addr = 0x55
    
    # Open device
    try:
        h = ftd2xx.open(0)
        h.setBaudRate(460800)
        h.setTimeouts(1000, 1000)
        print(f"Device opened: {h.getDeviceInfo()}")
    except Exception as e:
        print(f"Failed to open: {e}")
        return
    
    # Initialize
    print("\nInitializing bus...")
    print(f"Init 1: {cmd(h, 'L012C14Z')}")
    print(f"Init 2: {cmd(h, f'a{addr:02X}b00Z')}")
    print(f"Init 3: {cmd(h, 'B0000Z')}")
    time.sleep(0.1)
    
    # Test registers - same as the config
    test_regs = [
        (0x00, 'PAGE'),
        (0x21, 'VOUT_COMMAND'),
        (0x22, 'VOUT_MAX'),
        (0x24, 'VOUT_CAL_OFFSET'),
        (0x25, 'VOUT_MARGIN_HIGH'),
        (0x26, 'VOUT_MARGIN_LOW'),
        (0x27, 'VOUT_TRANSITION_RATE'),
        (0x33, 'FREQUENCY_SWITCH'),
        (0x35, 'VIN_ON'),
        (0x36, 'VIN_OFF'),
        (0x40, 'VOUT_OV_FAULT_LIMIT'),
        (0x41, 'VOUT_OV_FAULT_RESPONSE'),
        (0x44, 'VOUT_UV_FAULT_LIMIT'),
        (0x45, 'VOUT_UV_FAULT_RESPONSE'),
        (0x46, 'IOUT_OC_FAULT_LIMIT'),
        (0x47, 'IOUT_OC_FAULT_RESPONSE'),
        (0x50, 'OT_FAULT_LIMIT'),
        (0x4F, 'OT_FAULT_RESPONSE'),
        (0x5E, 'POWER_GOOD_ON'),
        (0x5F, 'POWER_GOOD_OFF'),
        (0x60, 'TON_DELAY'),
        (0x61, 'TON_RISE'),
        (0x64, 'TOFF_DELAY'),
        (0xFB, 'MFR_CONFIG'),
    ]
    
    print("\n" + "="*60)
    print("Reading registers (simulating GUI verification)...")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for reg, name in test_regs:
        # Using retry logic like the updated verify_register
        val = read_word_with_retry(h, reg)
        
        if val is not None:
            print(f"  ✓ 0x{reg:02X} ({name:25s}): 0x{val:04X}")
            passed += 1
        else:
            print(f"  ✗ 0x{reg:02X} ({name:25s}): NO RESPONSE")
            failed += 1
        
        # Same delay as verify_all_registers
        time.sleep(0.03)
    
    print("\n" + "="*60)
    print(f"SUMMARY: {passed} PASSED, {failed} FAILED")
    print("="*60)
    
    h.close()
    print("\nDevice closed.")

if __name__ == '__main__':
    main()
