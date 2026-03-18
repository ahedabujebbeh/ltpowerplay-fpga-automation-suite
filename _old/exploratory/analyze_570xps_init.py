"""
Deep USB packet analysis for 570XPS protocol
Find the initialization sequence and baud rate
"""
import struct

CAPTURE_FILE = r"C:\ITXR_Validation\Wireshark.pcapng"

with open(CAPTURE_FILE, 'rb') as f:
    data = f.read()

print("="*70)
print("570XPS INITIALIZATION SEQUENCE ANALYSIS")
print("="*70)

# Look for FTDI configuration commands at the start of capture
# FTDI uses control transfers for baud rate, etc.

# Look for the beginning of I2C activity
# The first I2C commands will show initialization

# Find first occurrence of [49 06 00] pattern
first_49_offset = data.find(bytes([0x49, 0x06, 0x00]))
print(f"First [49 06 00] pattern at offset: {first_49_offset}")

if first_49_offset > 0:
    # Show data before first command (might include init)
    print("\nData 100 bytes BEFORE first command:")
    before = data[max(0, first_49_offset-100):first_49_offset]
    for i in range(0, len(before), 16):
        hex_str = ' '.join(f'{b:02X}' for b in before[i:i+16])
        print(f"  {hex_str}")

# Look for device serial in capture (LTTN77543D)
serial = b'LTTN'
serial_offsets = []
offset = 0
while True:
    offset = data.find(serial, offset)
    if offset == -1:
        break
    serial_offsets.append(offset)
    offset += 1

print(f"\nFound 'LTTN' at {len(serial_offsets)} offsets")
if serial_offsets:
    print(f"First occurrence at: {serial_offsets[0]}")
    ctx = data[serial_offsets[0]-20:serial_offsets[0]+40]
    print(f"Context: {' '.join(f'{b:02X}' for b in ctx)}")

# Look for baud rate settings (FTDI control transfers)
# Common FTDI baud divisors:
# 115200 bps: divisor = 26 (0x001A)
# 9600 bps: divisor = 312 (0x0138)
# 38400 bps: divisor = 78 (0x004E)
# 57600 bps: divisor = 52 (0x0034)

print("\n[1] Looking for FTDI baud rate divisors:")
print("="*70)

baud_patterns = [
    (bytes([0x1A, 0x00]), "115200 bps"),
    (bytes([0x38, 0x01]), "9600 bps"),
    (bytes([0x4E, 0x00]), "38400 bps"),
    (bytes([0x34, 0x00]), "57600 bps"),
    (bytes([0x0D, 0x00]), "230400 bps"),
    (bytes([0x03, 0x00]), "921600 bps"),
]

for pattern, name in baud_patterns:
    offset = data.find(pattern)
    if offset > 0 and offset < 10000:  # Early in capture
        print(f"  Found {name} divisor at offset {offset}")
        ctx = data[offset-5:offset+10]
        print(f"    Context: {' '.join(f'{b:02X}' for b in ctx)}")

# Look for actual USB URB structures
# USB URB headers have specific signatures
print("\n[2] Looking for USB packet structures:")
print("="*70)

# Find USB bulk transfer markers
# Standard USB bulk packets often have length fields

# Look for patterns that might be USB packet lengths followed by data
# The [49 06 00 XX] has XX as length, so look for consistent patterns

# Count command lengths
cmd_lengths = {}
i = 0
while i < len(data) - 10:
    if data[i:i+3] == bytes([0x49, 0x06, 0x00]):
        length = data[i+3]
        if length < 0x20:  # Reasonable I2C command length
            if length not in cmd_lengths:
                cmd_lengths[length] = 0
            cmd_lengths[length] += 1
    i += 1

print("Command length distribution:")
for length, count in sorted(cmd_lengths.items()):
    print(f"  Length 0x{length:02X} ({length:2d} bytes): {count} commands")

# Find actual I2C transaction patterns
print("\n[3] Looking for I2C ACK/NACK patterns:")
print("="*70)

# 4E is 'N' - might be NACK indicator
# FF is often idle/no data
# Look for success indicators

# Look for different response patterns
response_patterns = {}
i = 0
while i < len(data) - 20:
    if data[i:i+3] == bytes([0x49, 0x06, 0x00]):
        # Look ahead for response marker
        for j in range(10, 50):
            if i + j < len(data) - 3:
                resp = tuple(data[i+j:i+j+3])
                if resp not in response_patterns:
                    response_patterns[resp] = []
                response_patterns[resp].append(i)
    i += 1

# Show most common response patterns
print("Most common byte patterns after commands:")
sorted_patterns = sorted(response_patterns.items(), key=lambda x: -len(x[1]))[:15]
for pattern, offsets in sorted_patterns:
    hex_str = ' '.join(f'{b:02X}' for b in pattern)
    print(f"  {hex_str}: {len(offsets)} occurrences")

# Look for initialization commands
print("\n[4] First 20 commands in capture:")
print("="*70)

cmds_found = 0
i = 0
while i < len(data) - 20 and cmds_found < 20:
    if data[i:i+3] == bytes([0x49, 0x06, 0x00]):
        length = data[i+3]
        cmd = data[i:i+length+4]
        hex_str = ' '.join(f'{b:02X}' for b in cmd)
        print(f"  Offset {i:7d}: {hex_str}")
        cmds_found += 1
    i += 1

# Look for specific I2C address patterns
print("\n[5] I2C Address Usage Analysis:")
print("="*70)

# The LTC3888 is at 0x55
# In I2C, write addr = 0xAA (0x55 << 1), read addr = 0xAB (0x55 << 1 | 1)
# But capture shows 0x55 for write and 0xAA for read - might be 7-bit vs 8-bit

addr_usage = {}
i = 0
while i < len(data) - 10:
    if data[i:i+3] == bytes([0x49, 0x06, 0x00]):
        if i + 4 < len(data):
            addr = data[i+4]
            if addr not in addr_usage:
                addr_usage[addr] = []
            addr_usage[addr].append(i)
    i += 1

print("Addresses found in commands:")
for addr, offsets in sorted(addr_usage.items(), key=lambda x: -len(x[1]))[:10]:
    print(f"  0x{addr:02X}: {len(offsets)} commands")

print("\n" + "="*70)
print("ANALYSIS COMPLETE")
print("="*70)
