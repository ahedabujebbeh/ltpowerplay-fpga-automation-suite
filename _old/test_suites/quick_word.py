"""Quick word read test"""
import ftd2xx as ftd
import time
import sys

print("Starting...")
sys.stdout.flush()

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.1):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''

# Init once
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("Testing RRpZ vs RNpZ patterns")
sys.stdout.flush()

# Key insight: Some registers work with RRpZ, some with RNpZ
# This might be because RRpZ reads 2 bytes, RNpZ reads 1 byte

# Test with RNpZ (1 byte)
regs = [
    (0x98, 'PMBUS_REV'),
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0xE6, 'IC_DEVICE_ID'),
]

print("\nRNpZ (1 byte read):")
for reg, name in regs:
    cmd('a55b00Z')
    r = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    print(f"  {name}: '{r}'")
sys.stdout.flush()

print("\nRRpZ (2 byte read):")
for reg, name in regs:
    cmd('a55b00Z')
    r = cmd(f'sSAAS{reg:02X}sSABRRpZ')
    print(f"  {name}: '{r}'")
sys.stdout.flush()

# The key might be that we need R R p for words, not R N p
# R = read with ACK (more bytes to follow)
# N = read with NACK (this is the last byte)
# p = stop

# So for word: R R p = ACK first byte, ACK second byte, stop
# For byte: R N p = ACK first byte, NACK (no more), stop

# But wait - the responses only show 2 hex chars (1 byte)
# Let me try with more R's to see if we can get more bytes

print("\nTrying RRRpZ (3 byte read):")
cmd('a55b00Z')
r = cmd(f'sSAAS79sSABRRRpZ')
print(f"  STATUS_WORD: '{r}'")
sys.stdout.flush()

print("\nTrying RRRRpZ (4 byte read):")
cmd('a55b00Z')
r = cmd(f'sSAAS79sSABRRRRpZ')
print(f"  STATUS_WORD: '{r}'")
sys.stdout.flush()

h.close()
print("\nDone")
