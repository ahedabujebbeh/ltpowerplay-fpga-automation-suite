"""
Analyze LTPowerPlay USB capture to discover LTC3888 protocol
"""
import struct

filename = r"C:\ITXR_Validation\Wireshark.pcapng"

with open(filename, 'rb') as f:
    data = f.read()

print(f"File size: {len(data)} bytes")
print("="*70)

# Search for USB device descriptors to find VID/PID
print("\n[1] SEARCHING FOR USB DEVICE INFO...")
print("="*70)

# Look for common patterns in USB bulk transfers
# LTC3888 typically uses I2C-over-USB adapters

# Search for Linear Technology / Analog Devices VID
# Common VIDs: 0x0456 (Linear), 0x0451 (Analog Devices)

# Look for packet patterns
print("\n[2] ANALYZING USB BULK TRANSFERS...")
print("="*70)

# Find all potential I2C command sequences
# Look for patterns like SMBus commands
bulk_packets = []

i = 0
while i < len(data) - 50:
    # Look for common I2C/SMBus patterns
    # Address 0x55 (LTC3888 address) in various formats
    
    # Check for byte sequence that might be I2C address
    if data[i] == 0x55 or data[i] == 0xAA:  # 0x55 write, 0xAB read
        context_start = max(0, i - 20)
        context_end = min(len(data), i + 30)
        context = list(data[context_start:context_end])
        
        bulk_packets.append({
            'offset': i,
            'context': context
        })
    
    i += 1

print(f"Found {len(bulk_packets)} potential I2C transactions with address 0x55")

# Show first 20 unique patterns
seen_patterns = set()
unique_count = 0

print("\n[3] SAMPLE I2C TRANSACTIONS:")
print("="*70)

for pkt in bulk_packets[:200]:
    # Get 10 bytes around the address
    ctx = pkt['context'][15:30]
    pattern = tuple(ctx)
    
    if pattern not in seen_patterns and len(pattern) > 5:
        seen_patterns.add(pattern)
        hex_str = ' '.join(f'{b:02X}' for b in ctx)
        print(f"Offset {pkt['offset']:8d}: {hex_str}")
        unique_count += 1
        
        if unique_count >= 30:
            break

# Look for STORE/EEPROM commands
print("\n[4] SEARCHING FOR STORE/EEPROM COMMANDS...")
print("="*70)

# PMBus STORE_USER_ALL is typically 0x15 or 0x16
# Look for these bytes near 0x55 address
store_candidates = []

i = 0
while i < len(data) - 10:
    if (data[i] == 0x55 or data[i] == 0xAA) and i + 10 < len(data):
        # Check nearby bytes for 0x15 or 0x16
        for j in range(max(0, i-5), min(len(data), i+10)):
            if data[j] == 0x15 or data[j] == 0x16:
                context = list(data[max(0, i-10):min(len(data), i+20)])
                hex_str = ' '.join(f'{b:02X}' for b in context)
                store_candidates.append({
                    'offset': i,
                    'cmd': data[j],
                    'context': hex_str
                })
                break
    i += 1

if store_candidates:
    print(f"Found {len(store_candidates)} potential STORE commands:")
    for sc in store_candidates[:10]:
        print(f"  Offset {sc['offset']:8d}: CMD=0x{sc['cmd']:02X}")
        print(f"    Context: {sc['context']}")
else:
    print("No obvious STORE commands found in expected format")

# Look for write sequences (multiple bytes to same address)
print("\n[5] ANALYZING WRITE PATTERNS...")
print("="*70)

# Count frequency of bytes following 0x55
byte_after_55 = {}
i = 0
while i < len(data) - 2:
    if data[i] == 0x55:
        next_byte = data[i+1]
        byte_after_55[next_byte] = byte_after_55.get(next_byte, 0) + 1
    i += 1

print("Most common bytes after 0x55 (I2C address):")
for byte_val, count in sorted(byte_after_55.items(), key=lambda x: x[1], reverse=True)[:20]:
    print(f"  0x{byte_val:02X}: {count:4d} times")

print("\n[6] RAW SEARCH FOR COMMON PMBus COMMANDS...")
print("="*70)

# Search for common PMBus commands
pmbus_cmds = {
    0x00: 'PAGE',
    0x01: 'OPERATION',
    0x10: 'ON_OFF_CONFIG',
    0x15: 'STORE_USER_ALL',
    0x16: 'RESTORE_USER_ALL',
    0x19: 'CAPABILITY',
    0x1B: 'SMBALERT_MASK',
    0x21: 'VOUT_MODE',
    0x22: 'VOUT_COMMAND',
    0x35: 'VOUT_OV_FAULT_LIMIT',
    0x44: 'VOUT_UV_FAULT_LIMIT',
}

for cmd_byte, cmd_name in pmbus_cmds.items():
    count = data.count(bytes([cmd_byte]))
    if count > 10:
        print(f"  {cmd_name} (0x{cmd_byte:02X}): {count} occurrences")

print("\n" + "="*70)
print("ANALYSIS COMPLETE")
print("="*70)
print("\nNEXT STEPS:")
print("1. Look for USB VID/PID in Wireshark GUI (usb.device_address)")
print("2. Find the endpoint numbers for bulk transfers")
print("3. Identify the command structure from patterns above")
