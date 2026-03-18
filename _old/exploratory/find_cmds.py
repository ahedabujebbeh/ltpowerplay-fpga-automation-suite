"""Find all unique commands in capture"""

with open(r'C:\ITXR_Validation\part2.pcapng', 'rb') as f:
    data = f.read()

text = data.decode('latin-1')

import re

# Look for patterns ending in Z (our command terminator)
z_patterns = re.findall(r'[a-zA-Z][a-zA-Z0-9]{2,50}Z', text)

print(f"Found {len(z_patterns)} patterns ending in Z")

unique = {}
for p in z_patterns:
    # Only keep patterns that look like commands (mostly uppercase hex + lowercase commands)
    if re.match(r'^[a-zA-Z0-9]+Z$', p):
        if p not in unique:
            unique[p] = 0
        unique[p] += 1

print(f"\nUnique command patterns ({len(unique)}):")
for p, cnt in sorted(unique.items(), key=lambda x: (-x[1], x[0])):
    print(f"  {cnt:3}x: {p}")
