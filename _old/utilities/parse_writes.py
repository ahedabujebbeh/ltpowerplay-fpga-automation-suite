"""
Find ALL write commands in capture before the 0x2E commands
"""
data = open(r'C:\570XPS_Validation\Part5.pcapng', 'rb').read()

# Find position of first 0x2E command
first_2e = data.find(b'sS92S2EpZ')
print(f"First 0x2E at position: {first_2e}")

# Look for ANY sS pattern before that
print("\nAll sS commands before first 0x2E:")
i = 0
while i < first_2e:
    if data[i:i+2] == b'sS':
        j = i + 2
        cmd = b'sS'
        while j < len(data) and j < i + 40:
            c = data[j:j+1]
            if c == b'Z':
                cmd += c
                break
            elif c == b'p':
                cmd += c
                if j+1 < len(data) and data[j+1:j+2] == b'Z':
                    cmd += b'Z'
                    j += 1
                break
            elif c.isalnum() or c in [b'S', b's']:
                cmd += c
            else:
                break
            j += 1
        cmd_str = cmd.decode('ascii', errors='replace')
        print(f"  @{i}: {cmd_str}")
        i = j
    else:
        i += 1

print("\nLooking for word writes (sS92S##S##S##pZ pattern):")
i = 0
while i < len(data) - 20:
    if data[i:i+5] == b'sS92S':
        # Check if this is a word write (has 3 S separators)
        j = i + 5
        cmd = b'sS92S'
        s_count = 0
        while j < len(data) and j < i + 25:
            c = data[j:j+1]
            if c == b'S':
                s_count += 1
                cmd += c
            elif c == b'p':
                cmd += c
                if j+1 < len(data) and data[j+1:j+2] == b'Z':
                    cmd += b'Z'
                    j += 1
                break
            elif c == b'Z':
                cmd += c
                break
            elif c.isalnum():
                cmd += c
            else:
                break
            j += 1
        
        cmd_str = cmd.decode('ascii', errors='replace')
        if s_count >= 2:  # Word write has at least 2 more S after sS92S
            print(f"  @{i}: {cmd_str}")
        i = j
    else:
        i += 1
