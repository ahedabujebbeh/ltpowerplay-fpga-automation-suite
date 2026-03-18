"""Clean word read test with reset between each"""
import ftd2xx as ftd
import time

def fresh_connection():
    """Get fresh connection"""
    h = ftd.open(0)
    h.resetDevice()
    time.sleep(0.3)
    h.setBaudRate(460800)
    h.setDataCharacteristics(8, 0, 0)
    h.setTimeouts(500, 500)
    h.purge(3)
    return h

def init_device(h):
    """Init the DC1613A"""
    def cmd(c, wait=0.1):
        h.purge(3)
        h.write(c.encode())
        time.sleep(wait)
        rx = h.getQueueStatus()
        return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    cmd('L012C14Z')
    cmd('a55b00Z')
    cmd('B0000Z')
    return cmd

def test_read_pattern(pattern_suffix, reg, desc=''):
    """Test a specific read pattern with fresh connection"""
    h = fresh_connection()
    cmd = init_device(h)
    
    full_cmd = f'sSAAS{reg:02X}sSAB{pattern_suffix}'
    resp = cmd(full_cmd)
    h.close()
    
    return resp

print("Testing word reads with fresh connection for each test")
print("="*60)

# Test a few key registers
test_regs = [
    (0x98, 'PMBUS_REVISION', 'byte'),
    (0x79, 'STATUS_WORD', 'word'),
    (0x8B, 'READ_VOUT', 'word'),
    (0xE6, 'IC_DEVICE_ID', 'word'),
    (0xE7, 'MFR_SPECIAL_ID', 'word'),
]

patterns = [
    ('RNpZ', 'R(ack) N(nack) stop - standard byte read'),
    ('RRpZ', 'R(ack) R(ack) stop'),
    ('RRNpZ', 'R(ack) R(ack) N(nack) stop'),
]

for reg, name, expected in test_regs:
    print(f"\n{name} (0x{reg:02X}) - expected: {expected}")
    for pat, desc in patterns:
        resp = test_read_pattern(pat, reg)
        # Check if response looks valid
        valid = resp and all(c in '0123456789ABCDEF' for c in resp)
        status = "✓" if valid else "✗"
        print(f"  {status} {pat:8s}: '{resp}' ({len(resp)} chars)")

print("\n" + "="*60)

# Now do careful word reads
print("\nCareful word reads (2 bytes, LSB first):")
print("-"*60)

word_regs = [
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0x8C, 'READ_IOUT'),
    (0x88, 'READ_VIN'),
    (0x8D, 'READ_TEMPERATURE_1'),
    (0xE6, 'IC_DEVICE_ID'),
    (0xE7, 'MFR_SPECIAL_ID'),
    (0x21, 'VOUT_COMMAND'),
]

for reg, name in word_regs:
    # Try RRpZ pattern (seems most reliable for getting 2 bytes)
    resp = test_read_pattern('RRpZ', reg)
    
    if resp and len(resp) == 4 and all(c in '0123456789ABCDEF' for c in resp):
        lsb = int(resp[0:2], 16)
        msb = int(resp[2:4], 16)
        val = (msb << 8) | lsb
        print(f"  {name:20s} (0x{reg:02X}): {resp} -> 0x{val:04X} ({val})")
    elif resp and len(resp) == 2 and all(c in '0123456789ABCDEF' for c in resp):
        val = int(resp, 16)
        print(f"  {name:20s} (0x{reg:02X}): {resp} -> 0x{val:02X} (only 1 byte!)")
    else:
        print(f"  {name:20s} (0x{reg:02X}): '{resp}' (invalid)")

print("\n" + "="*60)
print("Done")
