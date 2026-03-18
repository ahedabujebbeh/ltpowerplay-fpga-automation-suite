"""Parse Part6.pcapng more comprehensively"""

data = open(r'C:\570XPS_Validation\part6.pcapng', 'rb').read()
print(f'File size: {len(data)} bytes')

# Find ALL USB data payloads - look for data sent to the FTDI chip
# The pcapng format encapsulates USB data

# Let's find all DC1613A commands - they start with specific characters
# Known command prefixes:
# s = start
# S = send byte with ACK
# p = stop
# Z = end
# w = set I2C write address
# r = set I2C read address

import re

# Find all sequences starting with 's' and ending with 'Z'
# These are the complete I2C transactions
pattern = rb's[A-Za-z0-9]+Z'
matches = list(re.finditer(pattern, data))
print(f'\nFound {len(matches)} sXXXZ commands')
for i, m in enumerate(matches):
    cmd = m.group().decode('ascii')
    print(f'{i}: @{m.start()}: {cmd}')
    if i > 50:
        print('...')
        break

# Also look for the raw USB data
# Let's find sequences with address 0x92 (LTC2937 write address)
print('\n\nSearching for 0x92 (LTC2937 write address) sequences...')
pos = 0
found = []
while pos < len(data) - 4:
    idx = data.find(b'\x92', pos)
    if idx == -1:
        break
    context = data[max(0,idx-5):idx+15]
    # Check if this looks like a command
    if b'sS' in context or b'S92' in context:
        found.append((idx, context))
    pos = idx + 1

print(f'Found {len(found)} instances near 0x92')
for pos, ctx in found[:20]:
    print(f'  @{pos}: {ctx.hex()} / {repr(ctx)}')
