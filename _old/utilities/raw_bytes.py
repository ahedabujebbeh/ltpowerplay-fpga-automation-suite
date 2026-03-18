"""Look at raw bytes to understand response format"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd_raw(c, wait=0.15):
    """Send command and get RAW response bytes"""
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    if rx:
        raw = h.read(rx)
        return raw
    return b''

# Init
cmd_raw('L012C14Z')
cmd_raw('a55b00Z')
cmd_raw('B0000Z')

print("Looking at raw response bytes")
print("="*60)

test_cmds = [
    ('sSAAS79sSABRNpZ', 'STATUS_WORD: RNpZ'),
    ('sSAAS79sSABRRNpZ', 'STATUS_WORD: RRNpZ'),
    ('sSAAS79sSABRRpZ', 'STATUS_WORD: RRpZ'),
    ('sSAAS98sSABRNpZ', 'PMBUS_REV: RNpZ'),
]

for c, desc in test_cmds:
    cmd_raw('a55b00Z')
    time.sleep(0.05)
    raw = cmd_raw(c, wait=0.2)
    
    print(f"\n{desc}")
    print(f"  Command: {c}")
    print(f"  Raw bytes: {raw}")
    print(f"  Hex: {raw.hex() if raw else 'empty'}")
    print(f"  ASCII: '{raw.decode('ascii', errors='replace')}'")

print("\n" + "="*60)

# Now try a longer wait and check for more data
print("\nTrying longer wait times:")
cmd_raw('a55b00Z')
h.purge(3)
h.write(b'sSAAS79sSABRRNpZ')
for delay in [0.1, 0.2, 0.3, 0.5, 1.0]:
    time.sleep(delay)
    rx = h.getQueueStatus()
    if rx > 0:
        print(f"  After {delay}s: {rx} bytes available")
        raw = h.read(rx)
        print(f"    Data: {raw}")
        break

print("\n" + "="*60)

# Check what the firmware sends back char by char
print("\nByte-by-byte analysis of response:")
cmd_raw('a55b00Z')
h.purge(3)
h.write(b'sSAAS79sSABRNpZ')
time.sleep(0.3)
rx = h.getQueueStatus()
raw = h.read(rx) if rx else b''

print(f"Response length: {len(raw)} bytes")
for i, b in enumerate(raw):
    print(f"  [{i}] 0x{b:02X} = '{chr(b)}' ({b})")

h.close()
print("\nDone")
