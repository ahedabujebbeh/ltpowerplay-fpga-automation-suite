"""Find ALL DC1613A commands in Part4"""
import re

data = open(r'C:\570XPS_Validation\Part4.pcapng', 'rb').read()
print(f'Part4 size: {len(data)} bytes')

# Find all sXXXZ patterns
print('\nAll s...Z commands:')
cmds = set()
for match in re.finditer(rb's[A-Za-z0-9]+[pZ]Z?', data):
    cmd = match.group().decode(errors='replace')
    if len(cmd) <= 20:
        cmds.add(cmd)
        
for cmd in sorted(cmds)[:30]:
    print(f'  {cmd}')

print(f'\nTotal unique commands: {len(cmds)}')

# Look for any command sequence that reads data
print('\nSearching for any pattern with read address...')
for addr in ['93', 'A1', 'A3', 'A5']:  # Common read addresses
    matches = list(re.finditer(addr.encode(), data[:50000]))
    if matches:
        print(f'  Found {len(matches)} occurrences of {addr}')
        # Show context of first few
        for m in matches[:3]:
            ctx = data[max(0,m.start()-10):m.start()+10]
            print(f'    @{m.start()}: {repr(ctx)}')
