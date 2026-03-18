"""Read pcapng file directly for patterns"""

with open(r'C:\ITXR_Validation\part2.pcapng', 'rb') as f:
    data = f.read()

# Convert to string where possible (looking for ASCII patterns)
text = data.decode('latin-1')  # latin-1 maps bytes 1:1

# Find patterns that look like our protocol
import re

# Look for patterns like sSAASxxpZ (write to 0x55) or sSABRpZ (read from 0x55)
patterns = re.findall(r'[sabprilLB][A-Za-z0-9]{2,20}Z?', text)

print(f"Found {len(patterns)} potential command patterns")
unique = {}
for p in patterns:
    if p not in unique:
        unique[p] = 0
    unique[p] += 1

# Sort by count and show top ones
for p, cnt in sorted(unique.items(), key=lambda x: -x[1])[:50]:
    print(f"  {cnt}x: {p!r}")

# Also look specifically for read patterns with SAB (read address for 0x55)
print("\n--- Patterns with SAB (read from 0x55) ---")
sab_patterns = re.findall(r'.{0,10}SAB.{0,20}Z', text)
for p in sab_patterns[:30]:
    # Filter printable
    printable = ''.join(c if 32 <= ord(c) < 127 else '.' for c in p)
    print(f"  {printable}")

# Look for 'r' or 'R' near SAB
print("\n--- Patterns with r/R ---")
r_patterns = re.findall(r'[sr].{0,30}pZ', text)
uniq_r = {}
for p in r_patterns:
    printable = ''.join(c if 32 <= ord(c) < 127 else '.' for c in p)
    if len(printable) > 5 and printable not in uniq_r:
        uniq_r[printable] = 0
    if printable in uniq_r:
        uniq_r[printable] += 1

for p, cnt in sorted(uniq_r.items(), key=lambda x: -x[1])[:30]:
    print(f"  {cnt}x: {p}")
