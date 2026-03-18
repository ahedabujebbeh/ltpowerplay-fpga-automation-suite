"""Test word read strategies"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.15):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    resp = h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    return resp

# Init
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("Word read strategies for STATUS_WORD (0x79)")
print("="*60)

# Strategy 1: Try to keep bus held while reading multiple bytes
# The 'p' releases the bus, maybe we can avoid it

print("\n1) Single transaction with R then N:")
cmd('a55b00Z')
# Start, write 0xAA, reg 0x79, restart, read 0xAB, R(ack), N(nack), stop
r = cmd('sSAAS79sSABRNpZ')
print(f"   RNpZ: '{r}' (len={len(r)})")

print("\n2) Multiple R's before N:")
cmd('a55b00Z')
r = cmd('sSAAS79sSABRRNpZ')
print(f"   RRNpZ: '{r}'")

cmd('a55b00Z')
r = cmd('sSAAS79sSABRRRNpZ')
print(f"   RRRNpZ: '{r}'")

print("\n3) Without final N (just Rs and stop):")
cmd('a55b00Z')
r = cmd('sSAAS79sSABRpZ')
print(f"   RpZ: '{r}'")

cmd('a55b00Z')
r = cmd('sSAAS79sSABRRpZ')
print(f"   RRpZ: '{r}'")

print("\n4) Try not releasing bus - use 's' instead of 'p' between reads:")
cmd('a55b00Z')
# Read first byte, restart instead of stop, read second byte
r1 = cmd('sSAAS79sSABRNsZ')  # Read 1, restart
r2 = cmd('SABRNpZ')           # Read more
print(f"   RNsZ then RNpZ: r1='{r1}', r2='{r2}'")

print("\n5) Read the register twice in separate transactions (LSB first, MSB second):")
cmd('a55b00Z')
# For PMBus, word is LSB first, but the register auto-increments?
# No, PMBus doesn't auto-increment. Let's just read same reg twice
lsb = cmd('sSAAS79sSABRNpZ')
cmd('a55b00Z')
msb = cmd('sSAAS79sSABRNpZ')
print(f"   Two reads of 0x79: lsb='{lsb}', msb='{msb}' (same? {lsb==msb})")

print("\n6) Check if the DC1613A has a different command for multi-byte:")
# Maybe there's a different letter for multi-byte read
# Let's check what happens with different letters
cmd('a55b00Z')
for letter in ['W', 'w', 'M', 'm', 'Q', 'q']:
    r = cmd(f'sSAAS79sSAB{letter}NpZ')
    if r and 'RESET' not in r:
        print(f"   {letter}NpZ: '{r}'")

print("\n7) Try block read format:")
# PMBus block read: first byte is count
cmd('a55b00Z')
r = cmd('sSAAS79sSABRRRRRNpZ')  # Read count + data
print(f"   5R then N: '{r}'")

print("\n" + "="*60)
print("Summary: The DC1613A seems to only support 1-byte reads reliably")
print("For PMBus WORD registers, we get only the LSB")

# Let's verify with READ_VOUT
print("\n" + "="*60)
print("Verifying with READ_VOUT (0x8B):")
cmd('a55b00Z')
r = cmd('sSAAS8BsSABRNpZ')
if r and r.isalnum():
    val = int(r, 16)
    print(f"  Raw: 0x{val:02X} ({val})")
    # VOUT_MODE is 0x14, which means exponent -12
    # But this is only LSB, so the value is incomplete
    print(f"  This is only the LSB of a 16-bit value")

h.close()
print("\nDone")
