"""Debug word reads"""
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
cmd('sSAAS00S00pZ')  # PAGE 0

print("=== Debug word reads ===")

# These work:
print(f"STATUS_WORD (0x79) with RRpZ: '{cmd('sSAAS79sSABRRpZ')}'")
print(f"PMBUS_REV (0x98) with RNpZ: '{cmd('sSAAS98sSABRNpZ')}'")

# These fail:
print(f"\nMFR_SPECIAL_ID (0xE7) with RRpZ: '{cmd('sSAASE7sSABRRpZ')}'")
print(f"READ_VOUT (0x8B) with RRpZ: '{cmd('sSAAS8BsSABRRpZ')}'")
print(f"READ_IOUT (0x8C) with RRpZ: '{cmd('sSAAS8CsSABRRpZ')}'")

# Let's check raw responses
print("\n=== Raw response analysis ===")
for reg, name in [(0x79, 'STATUS_WORD'), (0xE7, 'MFR_SPECIAL_ID'), (0x8B, 'READ_VOUT')]:
    h.purge(3)
    h.write(f'sSAAS{reg:02X}sSABRRpZ'.encode())
    time.sleep(0.2)
    rx = h.getQueueStatus()
    raw = h.read(rx) if rx else b''
    print(f"  0x{reg:02X} {name}: raw={raw!r}, hex={raw.hex() if raw else ''}")

# Maybe some registers need different read pattern?
print("\n=== Try different patterns for E7 ===")
for pattern in ['RN', 'RR', 'RRN', 'RRR', 'RRRN']:
    resp = cmd(f'sSAASE7sSAB{pattern}pZ', 0.2)
    print(f"  E7 with {pattern}: '{resp}'")

h.close()
print("\nDone")
