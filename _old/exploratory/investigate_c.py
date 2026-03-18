"""Investigate 'C' command and other discoveries"""
import ftd2xx as ftd
import time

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

print("=== Investigate 'C' command ===")
# C returns 'A1' - maybe it's related to our address?
# Our read address is 0xAB, write is 0xAA
# But wait - A1 could be... something else

# Let's see if C changes with different address settings
print("C command with different addresses:")
for addr in [0x50, 0x55, 0x60]:
    send(f'a{addr:02X}b00Z')
    resp = send('C')
    print(f"  Address 0x{addr:02X}: C returns '{resp}'")

# Reset to 0x55
send('a55b00Z')

print("\n=== What does 'C' mean? ===")
# Try C with different parameters
for param in ['', '0', '1', '00', '55', '98', 'AA', 'AB']:
    resp = send(f'C{param}', 0.15)
    print(f"  C{param}: '{resp}'")

# A1 looks like it could be address << 1 | 1 = read address format
# 0x55 << 1 | 1 = 0xAB, not A1
# But 0x50 << 1 | 1 = 0xA1! So maybe C returns the current configured address?

print("\n=== Does 'C' return configured address? ===")
send('a50b00Z')
print(f"After a50b00Z, C = '{send('C')}'")

send('a55b00Z')  
print(f"After a55b00Z, C = '{send('C')}'")

send('a60b00Z')
print(f"After a60b00Z, C = '{send('C')}'")

# Check if C can be used to do something
print("\n=== Try using C for read ===")
send('a55b00Z')  # Back to 0x55

# Write register first
send('sSAAS98pZ')

# Try C as part of read command
for fmt in ['C', 'CR', 'CN', 'CRN', 'CRpZ', 'CRNpZ']:
    resp = send(fmt, 0.2)
    print(f"  {fmt}: '{resp}'")

# What about 'c' lowercase?
print("\n=== Lowercase 'c' ===")
for fmt in ['c', 'c0', 'c1', 'c55', 'c98']:
    resp = send(fmt, 0.15)
    if resp:
        print(f"  {fmt}: '{resp}'")

h.close()
print('\nDone')
