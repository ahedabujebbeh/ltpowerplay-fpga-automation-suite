"""
Test various ways to get full word read from LTC3888
"""
import ftd2xx
import time

def cmd(h, c, wait=0.2):
    h.purge(3)
    time.sleep(0.02)
    h.write(c.encode())
    time.sleep(wait)
    resp = b''
    for _ in range(10):  # More attempts
        rx = h.getQueueStatus()
        if rx > 0:
            resp += h.read(rx)
        time.sleep(0.03)
    return resp.decode('ascii', errors='replace')

addr = 0x55
wa = (addr << 1) & 0xFE
ra = wa | 1

try:
    h = ftd2xx.open(0)
    h.setBaudRate(460800)
    h.setTimeouts(1000, 1000)
    print(f"Opened: {h.getDeviceInfo()}")
    
    # Full init
    print("\n--- Init ---")
    cmd(h, 'L012C14Z', wait=0.2)
    cmd(h, f'a{addr:02X}b00Z', wait=0.2)
    cmd(h, 'B0000Z', wait=0.2)
    time.sleep(0.2)
    
    print("\n--- Testing read methods for 0x21 ---")
    
    # Method 1: w shortcut (supposed to do word read)
    resp = cmd(h, 'w21Z', wait=0.3)
    print(f"1. 'w21Z': '{resp.strip()}' (len={len(resp.strip())})")
    
    # Method 2: SMBus read word - RR for 2 bytes
    c = f'sS{wa:02X}S21sS{ra:02X}RRNpZ'
    resp = cmd(h, c, wait=0.3)
    print(f"2. SMBus RRNpZ: '{resp.strip()}' (len={len(resp.strip())})")
    
    # Method 3: r block read (2 bytes)
    c = f'sS{wa:02X}S21sS{ra:02X}r02Z'
    resp = cmd(h, c, wait=0.3)
    print(f"3. Block r02Z: '{resp.strip()}' (len={len(resp.strip())})")
    
    # Method 4: Q (ack read), Q (ack read), N (nack) p (stop)
    c = f'sS{wa:02X}S21sS{ra:02X}QQNpZ'
    resp = cmd(h, c, wait=0.3)
    print(f"4. QQNpZ: '{resp.strip()}' (len={len(resp.strip())})")
    
    # Method 5: Read using 'W' (capital W)
    resp = cmd(h, 'W21Z', wait=0.3)
    print(f"5. 'W21Z': '{resp.strip()}' (len={len(resp.strip())})")
    
    # Method 6: Try Q for each byte separately
    # First byte
    c1 = f'sS{wa:02X}S21sS{ra:02X}QZ'
    resp1 = cmd(h, c1, wait=0.2)
    print(f"6a. First QZ: '{resp1.strip()}'")
    # Continue reading second byte
    c2 = 'QNpZ'
    resp2 = cmd(h, c2, wait=0.2)
    print(f"6b. Second QNpZ: '{resp2.strip()}'")
    
    # Method 7: Try the LTpowerplay way
    print("\n--- Re-init and try again ---")
    cmd(h, 'B0000Z', wait=0.1)
    cmd(h, f'a{addr:02X}b00Z', wait=0.1)
    time.sleep(0.1)
    
    # Simple word read command
    c = f'sS{wa:02X}S21sS{ra:02X}RRNpZ'
    resp = cmd(h, c, wait=0.3)
    print(f"7. After re-init RRNpZ: '{resp.strip()}'")
    
    h.close()
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
