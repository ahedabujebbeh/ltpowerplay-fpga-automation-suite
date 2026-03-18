"""Debug word read format - find correct pattern"""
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

print("Testing word read formats on different registers")
print("="*60)

# Test different word read patterns
patterns = [
    ('RRpZ', 'R(ack) R(ack) stop'),
    ('RNpZ', 'R(ack) N(nack) stop'),
    ('RRNpZ', 'R R N stop'),
]

# Different word registers to test
regs = [
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0xE6, 'IC_DEVICE_ID'),
    (0xE7, 'MFR_SPECIAL_ID'),
    (0x21, 'VOUT_COMMAND'),
]

for reg, name in regs:
    print(f"\n{name} (0x{reg:02X}):")
    for pat, desc in patterns:
        # Re-init address before each test
        cmd('a55b00Z')
        time.sleep(0.02)
        
        full_cmd = f'sSAAS{reg:02X}sSAB{pat}'
        resp = cmd(full_cmd)
        print(f"  {pat:8s} ({desc:20s}): '{resp}'")

print("\n" + "="*60)

# Try to understand the firmware behavior better
print("\nTrying sequential single-byte reads:")

# For STATUS_WORD (0x79), try reading twice in separate transactions
cmd('a55b00Z')

# Read byte 1
resp1 = cmd('sSAAS79sSABRNpZ')
print(f"  First byte read: '{resp1}'")

# Read byte 2 (continue from same register - doesn't work this way)
resp2 = cmd('sSABRNpZ')  
print(f"  Second byte (just read): '{resp2}'")

# Try with two sequential reads of register
cmd('a55b00Z')
resp1 = cmd('sSAAS79sSABRNpZ')
cmd('a55b00Z')
resp2 = cmd('sSAAS7AsSABRNpZ')  # Try next register 0x7A
print(f"  STATUS_WORD low (0x79): '{resp1}'")
print(f"  STATUS_VOUT (0x7A): '{resp2}'")

print("\n" + "="*60)

# Let's try reading STATUS_WORD with no stop in between bytes
# The trick might be to not release the bus
print("\nTrying multi-byte read without releasing bus:")

cmd('a55b00Z')

# Start, write addr, reg, restart, read addr, read byte 1 (ack), read byte 2 (nack), stop
# The RR means read with ACK, N means read with NACK
patterns2 = [
    'sSAAS79sSABRRpZ',    # R R stop
    'sSAAS79sSABRNpZ',    # R N stop  
    'sSAAS79sSABRRNpZ',   # R R N stop
    'sSAAS79sSABRNNpZ',   # R N N stop
    'sSAAS79sSABNRpZ',    # N R stop
    'sSAAS79sSABNNpZ',    # N N stop
]

for pat in patterns2:
    cmd('a55b00Z')
    time.sleep(0.02)
    resp = cmd(pat)
    # Extract just the read portion
    suffix = pat.split('AB')[1] if 'AB' in pat else pat
    print(f"  ...{suffix}: '{resp}'")

h.close()
