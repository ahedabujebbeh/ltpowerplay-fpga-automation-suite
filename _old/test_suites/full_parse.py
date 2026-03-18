"""Parse entire capture and extract all unique commands in order"""

with open(r'C:\ITXR_Validation\part2.pcapng', 'rb') as f:
    data = f.read()

# Find all commands that look like our protocol
# Commands end with Z and start with lowercase letters like s,a,b,B,L
import re

# Find all complete commands between line boundaries
# The capture has USB frames with text data
text = data.decode('latin-1')

# Look for command patterns more precisely
# Commands are: letter + hex/letters + Z
patterns = []

# Find sequences like sSAAS00S00SCFpZ
i = 0
while i < len(text) - 5:
    # Look for start of a command
    if text[i] in 'sabBLi' and text[i+1:i+2].isupper() or text[i] == 's' and text[i+1] == 'S':
        # Find the Z terminator
        end = text.find('Z', i, i+50)
        if end > i:
            cmd = text[i:end+1]
            # Validate it looks like a command
            if all(c in 'sabBLpriSCENFARMX0123456789' for c in cmd[:-1]):
                patterns.append(cmd)
                i = end + 1
                continue
    # Also check for commands without body
    if text[i:i+8] == 'L012C14Z' or text[i:i+5] == 'bD1Z' or text[i:i+7] == 'a55b00Z':
        end = text.find('Z', i)
        if end > i:
            patterns.append(text[i:end+1])
            i = end + 1
            continue
    i += 1

print(f"Found {len(patterns)} commands in capture")

# Count unique commands
from collections import Counter
counts = Counter(patterns)

print("\nUnique commands (sorted by frequency):")
for cmd, cnt in counts.most_common():
    print(f"  {cnt:4}x: {cmd}")

# Show first 100 commands in order
print("\n=== First 100 commands in sequence ===")
seen = set()
for i, cmd in enumerate(patterns[:100]):
    marker = ""
    if cmd not in seen:
        marker = " [NEW]"
        seen.add(cmd)
    print(f"  {i:3}: {cmd}{marker}")
