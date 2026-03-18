"""Careful word read testing"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.15):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''

# Init  
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

probe = cmd('sSAApZ')
if 'N' in probe and probe != '':
    print("NACK - power cycle needed")
    h.close()
    exit(1)

cmd('sSAAS00S00pZ')  # PAGE 0

print("=== Test byte and word read patterns ===")

# Byte read works: RN
print("Byte reads (RN pattern):")
for reg, name in [(0x98, 'PMBUS_REV'), (0x00, 'PAGE'), (0x01, 'OPERATION')]:
    resp = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    print(f"  0x{reg:02X} {name}: '{resp}'")

# Word read - need to figure out correct pattern
print("\nWord reads - testing patterns on STATUS_WORD (0x79):")

# STATUS_WORD should be 2 bytes
# We got '02' earlier with RR, so it's reading something

patterns = [
    ('RN', 'read with nack (1 byte)'),
    ('RRN', 'read, read, nack'),
    ('RRp', 'read, read, stop (no final nack)'),
    ('RR', 'just RR no p'),
    ('RRRRN', 'try 4 reads'),
]

for pat, desc in patterns:
    full_cmd = f'sSAAS79sSAB{pat}pZ'
    resp = cmd(full_cmd, 0.2)
    if resp and 'loader' not in resp.lower():
        print(f"  {pat:8s}: '{resp}' ({desc})")

# Maybe we need to look at number of hex chars returned
# '02' = 1 byte, we need 2 bytes = '0200' or similar
print("\n=== Count response length ===")
for num_R in range(1, 6):
    pattern = 'R' * num_R + 'N'
    full_cmd = f'sSAAS79sSAB{pattern}pZ'
    resp = cmd(full_cmd, 0.2)
    if 'loader' not in resp.lower():
        print(f"  {num_R} R's + N: '{resp}' (len={len(resp)})")

h.close()
print("\nDone")
