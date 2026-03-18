"""Parse pcapng file directly to extract USB data"""

def parse_pcapng(filename):
    """Extract USB bulk transfer data from pcapng file"""
    
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*60)
    
    # Look for USB bulk data transfers
    # FTDI uses endpoints 0x02 (OUT) and 0x81 (IN)
    # The data we care about is ASCII text commands
    
    # Find all printable ASCII sequences (potential commands/responses)
    ascii_sequences = []
    i = 0
    while i < len(data):
        # Look for sequences of printable ASCII
        if 0x20 <= data[i] <= 0x7E or data[i] in [0x0D, 0x0A]:
            start = i
            while i < len(data) and (0x20 <= data[i] <= 0x7E or data[i] in [0x0D, 0x0A]):
                i += 1
            seq = data[start:i]
            if len(seq) >= 2:
                text = seq.decode('ascii', errors='replace')
                # Filter for interesting patterns
                if any(c in text for c in ['s', 'p', 'r', 'i', 'USBSMB', 'SMB']):
                    ascii_sequences.append((start, text))
        else:
            i += 1
    
    print(f"\nFound {len(ascii_sequences)} potential command sequences\n")
    
    # Print unique sequences that look like SMBus commands
    seen = set()
    for offset, text in ascii_sequences:
        # Clean up and filter
        text = text.strip()
        if text and text not in seen and len(text) < 100:
            # Look for SMBus-like patterns
            if 's' in text.lower() and 'p' in text.lower():
                seen.add(text)
                print(f"  Offset 0x{offset:06X}: {text[:60]}")
            elif 'USB' in text or 'SMB' in text:
                seen.add(text)
                print(f"  Offset 0x{offset:06X}: {text[:60]}")
    
    print("\n" + "="*60)
    print("Looking for command sequences with hex 73 (s) followed by hex 70 (p)")
    print("="*60)
    
    # Find s...p patterns (start...stop)
    for i in range(len(data) - 10):
        if data[i] == 0x73:  # 's'
            # Look for 'p' within next 20 bytes
            for j in range(i+1, min(i+20, len(data))):
                if data[j] == 0x70:  # 'p'
                    cmd = data[i:j+1]
                    if all(0x20 <= b <= 0x7E for b in cmd):
                        text = cmd.decode('ascii')
                        if len(text) >= 3 and text not in seen:
                            seen.add(text)
                            print(f"  Offset 0x{i:06X}: {text}")
                    break

if __name__ == "__main__":
    parse_pcapng(r'C:\ITXR_Validation\part2.pcapng')
