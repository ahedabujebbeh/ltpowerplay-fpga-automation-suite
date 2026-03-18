"""Clean test with fresh init each time"""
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

def full_init():
    cmd('L012C14Z')
    cmd('a55b00Z') 
    cmd('B0000Z')
    cmd('sSAAS00S00pZ')  # PAGE 0

# Fresh init
full_init()

print("=== Read single bytes with fresh init ===")
byte_regs = [
    (0x98, 'PMBUS_REV', '22'),
    (0x00, 'PAGE', '00'),  
    (0x01, 'OPERATION', '80'),
    (0x19, 'CAPABILITY', 'B0'),
    (0x20, 'VOUT_MODE', '14'),
]

for reg, name, expected in byte_regs:
    full_init()  # Fresh init each time
    resp = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    match = '✓' if resp == expected else '✗'
    print(f"  0x{reg:02X} {name}: '{resp}' (expect '{expected}') {match}")

# Now let's verify MFR_SPECIAL_ID value
# LTC3888-1 should return 0x4800, LTC3888-2 returns 0x4810
print("\n=== MFR_SPECIAL_ID (0xE7) investigation ===")
full_init()

# Try reading it as two separate byte reads
resp1 = cmd('sSAASE7sSABRNpZ')  # First byte
print(f"First byte: '{resp1}'")

# But that won't work - we lost the transaction
# The device returns LSB first for word reads

# Let me try without the N at the end - just R's
print("\nTrying without final N:")
full_init()
for pattern in ['R', 'RR', 'RRR', 'RRRR']:
    full_init()
    resp = cmd(f'sSAASE7sSAB{pattern}pZ', 0.3)
    print(f"  {pattern}: '{resp}'")

# What if the response comes in a different way?
print("\nCheck raw response bytes:")
full_init()
h.purge(3)
h.write(b'sSAASE7sSABRRpZ')
time.sleep(0.3)
rx = h.getQueueStatus()
raw = h.read(rx) if rx else b''
print(f"  Raw: {raw!r}")
print(f"  Hex: {raw.hex() if raw else 'empty'}")

h.close()
print("\nDone")
