"""
Analyze LTPowerPlay protocol from Wireshark capture
Looking for the exact USB command format used by 570XPS cable
"""
import os

CAPTURE_FILE = r"C:\ITXR_Validation\Wireshark.pcapng"

with open(CAPTURE_FILE, 'rb') as f:
    data = f.read()

print("="*70)
print("ANALYZING 570XPS / LTPOWERPLAY USB PROTOCOL")
print("="*70)
print(f"Capture size: {len(data):,} bytes")

# The pattern [49 06 00] appears to be a command header
# Let's look at what precedes and follows it

print("\n[1] LOOKING FOR USB BULK TRANSFER PATTERNS")
print("="*70)

# Find distinct command headers
headers = {}
for i in range(len(data) - 10):
    # Look for potential command signatures
    if data[i] == 0x49:  # Common command byte
        header = tuple(data[i:i+4])
        if header not in headers:
            headers[header] = []
        headers[header].append(i)

print(f"Found {len(headers)} patterns starting with 0x49:")
for header, offsets in sorted(headers.items(), key=lambda x: -len(x[1]))[:15]:
    hex_str = ' '.join(f'{b:02X}' for b in header)
    print(f"  {hex_str}: {len(offsets)} occurrences")

# Look for the 570XPS specific protocol
# The device serial was LTTN77543D (Linear Technology)
print("\n[2] LOOKING FOR I2C FRAME STRUCTURE")
print("="*70)

# The capture shows commands like:
# 49 06 00 02 55 XX - write to addr 0x55, reg XX, 2 bytes
# Let's decode them

i2c_writes = []
i2c_reads = []

i = 0
while i < len(data) - 12:
    if data[i] == 0x49 and data[i+1] == 0x06 and data[i+2] == 0x00:
        cmd_len = data[i+3]
        target = data[i+4]
        
        if target == 0x55:  # Write to LTC3888 (7-bit addr)
            reg = data[i+5]
            cmd_data = data[i+6:i+6+cmd_len-1] if cmd_len > 1 else []
            i2c_writes.append({
                'offset': i,
                'reg': reg,
                'data': list(cmd_data),
                'raw': list(data[i:i+10])
            })
        elif target == 0xAA:  # Read from LTC3888 (0x55 << 1 | 1)
            reg = data[i+5]
            i2c_reads.append({
                'offset': i,
                'reg': reg,
                'raw': list(data[i:i+10])
            })
    i += 1

print(f"Found {len(i2c_writes)} I2C write commands")
print(f"Found {len(i2c_reads)} I2C read commands")

# Show write register distribution
print("\n[3] WRITE REGISTER DISTRIBUTION")
print("="*70)

from collections import Counter
write_regs = Counter(w['reg'] for w in i2c_writes)
for reg, count in write_regs.most_common(20):
    # Get sample data
    samples = [w for w in i2c_writes if w['reg'] == reg][:3]
    sample_strs = []
    for s in samples:
        if s['data']:
            sample_strs.append(' '.join(f'{b:02X}' for b in s['data'][:4]))
    
    print(f"  Reg 0x{reg:02X}: {count:4d} writes | Samples: {', '.join(sample_strs)}")

# Show read register distribution
print("\n[4] READ REGISTER DISTRIBUTION")
print("="*70)

read_regs = Counter(r['reg'] for r in i2c_reads)
for reg, count in read_regs.most_common(20):
    print(f"  Reg 0x{reg:02X}: {count:4d} reads")

# Look at STORE_USER_ALL (0x15) specifically
print("\n[5] STORE_USER_ALL (0x15) COMMANDS")
print("="*70)

store_cmds = [w for w in i2c_writes if w['reg'] == 0x15]
print(f"Found {len(store_cmds)} STORE_USER_ALL commands")

for i, cmd in enumerate(store_cmds[:10]):
    raw_hex = ' '.join(f'{b:02X}' for b in cmd['raw'])
    data_hex = ' '.join(f'{b:02X}' for b in cmd['data']) if cmd['data'] else 'none'
    print(f"  [{i+1}] Raw: {raw_hex}")
    print(f"       Data: {data_hex}")

# Look for the exact command structure
print("\n[6] COMMAND STRUCTURE ANALYSIS")
print("="*70)

# Sample a few complete commands
print("Sample write commands (raw bytes):")
for w in i2c_writes[100:105]:
    raw_hex = ' '.join(f'{b:02X}' for b in w['raw'])
    print(f"  Offset {w['offset']:7d}: {raw_hex}")
    print(f"    → Reg: 0x{w['reg']:02X}, Data: {w['data']}")

print("\n[7] LOOKING FOR BULK OUT ENDPOINT SIGNATURE")
print("="*70)

# USB bulk transfers often have a specific structure
# Let's look for USB URB headers or endpoint markers

# Look for 0x02 (endpoint 2 OUT is common for bulk)
endpoints = {}
for i in range(len(data) - 20):
    # Look for potential endpoint markers before commands
    if data[i] == 0x02 and data[i+1:i+3] == bytes([0x00, 0x00]):
        ctx = list(data[i:i+15])
        key = tuple(ctx[:5])
        if key not in endpoints:
            endpoints[key] = []
        endpoints[key].append(i)

print(f"Found {len(endpoints)} patterns with 0x02 0x00 0x00 prefix")
for key, offsets in sorted(endpoints.items(), key=lambda x: -len(x[1]))[:10]:
    hex_str = ' '.join(f'{b:02X}' for b in key)
    print(f"  {hex_str}: {len(offsets)} occurrences")

print("\n[8] EXTRACTING COMPLETE I2C TRANSACTION SEQUENCE")
print("="*70)

# Look for a complete program sequence (multiple writes followed by STORE)
# Find a sequence of writes
sequences = []
current_seq = []
last_offset = 0

for w in i2c_writes:
    if current_seq and w['offset'] - last_offset > 100:
        # Gap detected, save sequence
        if len(current_seq) > 5:
            sequences.append(current_seq)
        current_seq = []
    current_seq.append(w)
    last_offset = w['offset']

if current_seq and len(current_seq) > 5:
    sequences.append(current_seq)

print(f"Found {len(sequences)} write sequences")

if sequences:
    print("\nFirst sequence (likely initial programming):")
    seq = sequences[0][:15]  # First 15 writes
    for w in seq:
        data_hex = ' '.join(f'{b:02X}' for b in w['data']) if w['data'] else ''
        print(f"  Write 0x{w['reg']:02X}: {data_hex}")

print("\n" + "="*70)
print("ANALYSIS COMPLETE")
print("="*70)
