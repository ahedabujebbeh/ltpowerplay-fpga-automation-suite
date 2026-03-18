"""Analyze Part4 capture to find correct command format"""
import re

data = open(r'C:\570XPS_Validation\Part4.pcapng', 'rb').read()
print(f'Part4 size: {len(data)} bytes')

# Find first sS command  
first_ss = data.find(b'sS')
print(f'First sS at position: {first_ss}')

# Look for commands before that
if first_ss > 0:
    before = data[max(0, first_ss-500):first_ss]
    print("\nCommands before first sS:")
    for match in re.finditer(rb'[MXwriI][A-Za-z0-9]+Z?', before):
        print(f'  Found: {match.group()}')

# Find all read commands (with 93 for read address)
print('\nRead commands (addr 0x93) in first 100KB:')
count = 0
for match in re.finditer(rb's[^Z]{1,30}93[^Z]*Z', data[:100000]):
    cmd = match.group().decode(errors='replace')
    print(f'  {cmd[:70]}')
    count += 1
    if count > 20:
        print('  ...')
        break

# Look for the exact format used
print('\nLooking for sS92...sS93 pattern (repeated start):')
for match in re.finditer(rb'sS92[^Z]+sS93[^Z]*Z', data[:100000]):
    cmd = match.group().decode(errors='replace')
    print(f'  {cmd[:70]}')
