"""
Debug - check what init sequence is needed
"""
import ftd2xx
import time

def cmd(h, c, wait=0.15):
    h.purge(3)
    time.sleep(0.02)
    h.write(c.encode())
    time.sleep(wait)
    resp = b''
    for _ in range(5):
        rx = h.getQueueStatus()
        if rx > 0:
            resp += h.read(rx)
        time.sleep(0.02)
    return resp.decode('ascii', errors='replace')

addr = 0x55
wa = (addr << 1) & 0xFE
ra = wa | 1

try:
    h = ftd2xx.open(0)
    h.setBaudRate(460800)
    h.setTimeouts(1000, 1000)
    print(f"Opened: {h.getDeviceInfo()}")
    
    print("\n--- Testing init commands ---")
    
    # Full init
    print(f"L012C14Z: '{cmd(h, 'L012C14Z')}'")
    time.sleep(0.1)
    print(f"a{addr:02X}b00Z: '{cmd(h, f'a{addr:02X}b00Z')}'")
    time.sleep(0.1)
    print(f"B0000Z: '{cmd(h, 'B0000Z')}'")
    time.sleep(0.1)
    
    print("\n--- Testing read commands ---")
    
    # Method 1: w command
    resp = cmd(h, 'w21Z', wait=0.2)
    print(f"w21Z (w shortcut): '{resp}'")
    
    # Method 2: SMBus protocol
    c = f'sS{wa:02X}S21sS{ra:02X}RRNpZ'
    resp = cmd(h, c, wait=0.2)
    print(f"SMBus read word: '{resp}'")
    
    # Method 3: Try a simple bus scan
    print("\n--- I2C bus scan ---")
    for test_addr in [0x44, 0x55, 0x60]:
        test_wa = (test_addr << 1) & 0xFE
        c = f'sS{test_wa:02X}pZ'
        resp = cmd(h, c, wait=0.1)
        print(f"  0x{test_addr:02X}: '{resp}'")
    
    h.close()
    
except Exception as e:
    print(f"Error: {e}")
