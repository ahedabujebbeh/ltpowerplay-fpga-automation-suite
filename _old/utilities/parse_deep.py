"""Deeper analysis of pcapng to find actual USB command data"""

def parse_pcapng_deep(filename):
    """Find actual USB data payloads"""
    
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*60)
    
    # USB Bulk transfer data typically appears after URB headers
    # Let's look for specific patterns
    
    # Pattern 1: Look for 'i' command (get device ID)
    print("\n=== Looking for 'i' command sequences ===")
    for i in range(len(data)):
        if data[i] == ord('i'):
            # Check if followed by USBSMB response pattern
            if i + 30 < len(data):
                context = data[i:i+30]
                if b'USBSMB' in context or b'USB' in context:
                    print(f"  0x{i:06X}: {context}")
    
    # Pattern 2: Look for any single-byte ASCII commands near packet boundaries
    # USB packets often have specific structure
    print("\n=== Looking for single-letter commands ===")
    single_cmds = set()
    for i in range(1, len(data)-1):
        b = data[i]
        # Single printable ASCII char surrounded by non-printable
        if 0x41 <= b <= 0x5A:  # A-Z
            prev = data[i-1]
            next_b = data[i+1]
            if not (0x20 <= prev <= 0x7E) or not (0x20 <= next_b <= 0x7E):
                # This could be a command
                single_cmds.add((i, chr(b)))
    
    # Print unique single commands
    seen_chars = set()
    for offset, char in sorted(single_cmds):
        if char not in seen_chars and offset < 50000:
            seen_chars.add(char)
            print(f"  0x{offset:06X}: '{char}'")
    
    # Pattern 3: Look for 'sSAA' which we know is the write to 0x55
    print("\n=== Locations of 'sSAA' pattern ===")
    pattern = b'sSAA'
    for i in range(len(data) - len(pattern)):
        if data[i:i+len(pattern)] == pattern:
            context = data[i:i+25]
            text = ''.join(chr(b) if 0x20 <= b <= 0x7E else '.' for b in context)
            print(f"  0x{i:06X}: {text}")
    
    # Pattern 4: Look for 'Z' followed by response or near SMBus
    print("\n=== 'Z' command occurrences ===")
    for i in range(len(data)):
        if data[i] == ord('Z'):
            # Check context
            start = max(0, i-5)
            end = min(len(data), i+10)
            context = data[start:end]
            text = ''.join(chr(b) if 0x20 <= b <= 0x7E else '.' for b in context)
            if 'p' in text or 'S' in text:  # Near SMBus commands
                print(f"  0x{i:06X}: {text}")

if __name__ == "__main__":
    parse_pcapng_deep(r'C:\ITXR_Validation\part2.pcapng')
