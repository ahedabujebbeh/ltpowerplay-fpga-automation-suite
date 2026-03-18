"""
Deep analysis of LTPowerPlay protocol
Looking for actual USB command structure
"""

filename = r"C:\ITXR_Validation\Wireshark.pcapng"

with open(filename, 'rb') as f:
    data = f.read()

print("="*70)
print("ANALYZING USB COMMAND STRUCTURE")
print("="*70)

# Look for the pattern we saw: [49 06 00 XX 55/AA ...]
# This might be the USB wrapper around I2C commands

print("\n[1] Commands with pattern [49 06 00 ...]")
print("="*70)

i = 0
commands_found = []

while i < len(data) - 20:
    if data[i] == 0x49 and data[i+1] == 0x06 and data[i+2] == 0x00:
        # Found potential command header
        cmd = list(data[i:i+20])
        commands_found.append({
            'offset': i,
            'cmd': cmd
        })
    i += 1

print(f"Found {len(commands_found)} commands with [49 06 00] header")

# Group by unique patterns
from collections import Counter

# Look at structure
print("\n[2] Analyzing command structure:")
print("="*70)

# Show some examples
for cmd_info in commands_found[:30]:
    cmd = cmd_info['cmd']
    hex_str = ' '.join(f'{b:02X}' for b in cmd[:15])
    
    # Try to decode
    if len(cmd) >= 10:
        addr = cmd[4]  # Might be I2C address
        reg = cmd[5]   # Might be register
        
        addr_str = f"0x{addr:02X}"
        if addr == 0x55:
            addr_str = "0x55 (WRITE)"
        elif addr == 0xAA:
            addr_str = "0xAA (READ)"
        
        print(f"Addr={addr_str} Reg=0x{reg:02X} | {hex_str}")

# Look specifically for STORE commands (0x15)
print("\n[3] STORE_USER_ALL commands (0x15):")
print("="*70)

i = 0
store_cmds = []

while i < len(data) - 20:
    if (data[i] == 0x49 and data[i+1] == 0x06 and data[i+2] == 0x00 and
        i + 6 < len(data) and data[i+5] == 0x15):
        cmd = list(data[i:i+15])
        store_cmds.append(cmd)
    i += 1

print(f"Found {len(store_cmds)} STORE commands")
for cmd in store_cmds[:10]:
    hex_str = ' '.join(f'{b:02X}' for b in cmd)
    print(f"  {hex_str}")

# Compare unique STORE patterns
if store_cmds:
    unique_stores = list(set(tuple(cmd[:10]) for cmd in store_cmds))
    print(f"\nUnique STORE patterns: {len(unique_stores)}")
    for pattern in unique_stores:
        hex_str = ' '.join(f'{b:02X}' for b in pattern)
        print(f"  {hex_str}")

print("\n[4] Looking for WRITE commands to registers:")
print("="*70)

# Find commands where addr=0x55 (write) followed by register and data
write_cmds = {}

for cmd_info in commands_found:
    cmd = cmd_info['cmd']
    if len(cmd) >= 10 and cmd[4] == 0x55:  # Write to 0x55
        reg = cmd[5]
        data_bytes = cmd[6:9]
        
        if reg not in write_cmds:
            write_cmds[reg] = []
        write_cmds[reg].append(data_bytes)

print(f"Found writes to {len(write_cmds)} different registers:")
for reg in sorted(write_cmds.keys())[:20]:
    count = len(write_cmds[reg])
    sample = write_cmds[reg][0]
    hex_str = ' '.join(f'{b:02X}' for b in sample)
    print(f"  Register 0x{reg:02X}: {count:3d} writes, sample data: {hex_str}")

print("\n[5] READ commands (0xAA):")
print("="*70)

read_count = 0
for cmd_info in commands_found[:50]:
    cmd = cmd_info['cmd']
    if len(cmd) >= 6 and cmd[4] == 0xAA:  # Read from 0xAA (0x55 << 1 | 1)
        reg = cmd[5]
        hex_str = ' '.join(f'{b:02X}' for b in cmd[:12])
        print(f"  Read reg 0x{reg:02X}: {hex_str}")
        read_count += 1
        if read_count >= 10:
            break
