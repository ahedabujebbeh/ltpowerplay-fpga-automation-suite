"""Search for SMBus-specific commands in the protocol"""
import ftd2xx as ftd
import time
import string

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(300, 300)
h.purge(3)
time.sleep(0.2)

def send(cmd, wait=0.2):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Init
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

print("=== Testing uppercase letter commands ===")
# Test uppercase commands with hex parameters
for letter in 'CDEFGHJKLMNOPQRSTUVWXYZ':
    # Try with common hex values
    for suffix in ['', 'Z', '55Z', '5598Z', 'AA98Z']:
        cmd = letter + suffix
        resp = send(cmd, 0.15)
        if resp and 'loader' not in resp.lower() and resp not in ['N', 'NFF', '']:
            print(f"  {cmd}: '{resp}'")

print("\n=== Testing 'M' (maybe SMBus) commands ===")
# 'M' often means "mode" or "master" in I2C tools
for cmd in ['M', 'MZ', 'M0', 'M1', 'M0Z', 'M1Z', 'M55', 'M5598', 'M5598Z']:
    resp = send(cmd, 0.15)
    if resp:
        print(f"  {cmd}: '{resp}'")

print("\n=== Testing 'Q'/'q' (maybe query) commands ===")
for cmd in ['Q', 'QZ', 'Q55', 'Q5598', 'q', 'qZ', 'q55', 'q5598']:
    resp = send(cmd, 0.15)
    if resp:
        print(f"  {cmd}: '{resp}'")

print("\n=== Testing 'D' (maybe debug/data) commands ===")
for cmd in ['D', 'DZ', 'D0', 'D1', 'D2', 'D0Z', 'D1Z', 'D55']:
    resp = send(cmd, 0.15)
    if resp and 'loader' not in resp.lower():
        print(f"  {cmd}: '{resp}'")

print("\n=== Testing 'e' (maybe execute/enable) ===")
for cmd in ['e', 'eZ', 'e0', 'e1', 'e55', 'e5598']:
    resp = send(cmd, 0.15)
    if resp:
        print(f"  {cmd}: '{resp}'")

# What about combined commands?
print("\n=== Testing combined SMBus-style commands ===")
# Maybe we need: WriteByteCmd, ReadByteCmd format
combos = [
    'W5598Z',    # Write addr reg
    'R5598Z',    # Read addr reg
    'w5598Z',
    'r5598Z',
    'T5598Z',    # Transfer
    't5598Z',
    'G5598Z',    # Get
    'g5598Z',
    'P5598Z',    # PMBus
    'p5598Z',
]
for cmd in combos:
    resp = send(cmd, 0.2)
    if resp and 'loader' not in resp.lower():
        print(f"  {cmd}: '{resp}'")

# The 'a' command sets address - maybe we need to read using that?
print("\n=== After setting address, try read commands ===")
send('a55b00Z')  # Set address 0x55
for cmd in ['r98Z', 'R98Z', 'rS98Z', 'RS98Z']:
    resp = send(cmd, 0.2)
    if resp:
        print(f"  {cmd}: '{resp}'")

h.close()
print('\nDone')
