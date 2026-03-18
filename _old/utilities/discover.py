"""Systematic protocol discovery"""
import ftd2xx as ftd
import time
import string

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.2)

def send(cmd, wait=0.2):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Init
print("Initializing...")
for cmd in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

print("\n=== Test all single-letter commands ===")
for c in string.ascii_letters + '?!':
    resp = send(c, 0.1)
    if resp and resp not in ['', 'N', 'NFF']:
        print(f"  '{c}': {resp!r}")

print("\n=== Test help/info commands ===")
for cmd in ['?', 'h', 'H', 'help', '?Z', 'hZ', 'v', 'V', 'vZ', 'ver', 'version']:
    resp = send(cmd, 0.15)
    if resp:
        print(f"  '{cmd}': {resp!r}")

# The 'b' command seems to set bus mode and returns info
print("\n=== 'b' command variations ===")
for suffix in ['', '0', '1', 'D0', 'D1', 'D2', '00', '01', '10', '11', 'Z', '0Z', 'D1Z']:
    cmd = 'b' + suffix
    resp = send(cmd, 0.15)
    print(f"  '{cmd}': '{resp}'")

# The 'B' command for bus config  
print("\n=== 'B' command variations ===")
for suffix in ['', '0', '1', 'Z', '0000', '0000Z', '00FF', '00FFZ', 'FFFF', 'FFFFZ']:
    cmd = 'B' + suffix
    resp = send(cmd, 0.15)
    print(f"  '{cmd}': '{resp}'")

# The 'L' command for I2C/SMBus speed
print("\n=== 'L' (speed) command variations ===")
for suffix in ['', 'Z', '0', '1', '012C14', '012C14Z']:
    cmd = 'L' + suffix
    resp = send(cmd, 0.15)
    print(f"  '{cmd}': '{resp}'")

# Check if there's a specific SMBus read command
print("\n=== Looking for SMBus commands ===")
smbus_cmds = ['X', 'x', 'R', 'W', 'w', 'M', 'm', 'Q', 'q', 'T', 't']
for c in smbus_cmds:
    # Try with address 55 and register 98
    for fmt in [f'{c}5598', f'{c}5598Z', f'{c}S55S98', f'{c}55S98Z']:
        resp = send(fmt, 0.15)
        if resp and 'loader' not in resp.lower():  # Skip the weird loader message
            print(f"  '{fmt}': {resp[:50]!r}")

h.close()
print('\nDone')
