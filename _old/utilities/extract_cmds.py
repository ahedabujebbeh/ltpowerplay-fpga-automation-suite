"""Extract the exact command sequence from the capture"""

def extract_commands(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print("="*60)
    print("Extracting command sequences just before SMBus traffic")
    print("="*60)
    
    # SMBus starts at ~0x335A3, look at 0x32000 to 0x335A3
    start = 0x32000
    end = 0x33600
    
    print(f"\nAnalyzing bytes from 0x{start:X} to 0x{end:X}\n")
    
    # Extract all ASCII sequences
    i = start
    while i < end:
        if 0x20 <= data[i] <= 0x7E:
            seq_start = i
            while i < end and 0x20 <= data[i] <= 0x7E:
                i += 1
            seq = data[seq_start:i]
            if len(seq) >= 1:
                text = seq.decode('ascii')
                print(f"  0x{seq_start:06X}: '{text}'")
        else:
            i += 1
    
    # Now look for the exact init sequence pattern
    print("\n" + "="*60)
    print("Looking for specific init patterns")
    print("="*60)
    
    # Look for 'B' commands (baud rate?)
    for i in range(len(data) - 10):
        if data[i] == ord('B'):
            # Check if followed by digits and Z
            j = i + 1
            while j < min(i+10, len(data)) and (0x30 <= data[j] <= 0x39 or data[j] == ord('Z')):
                j += 1
            if j > i + 1:
                cmd = data[i:j].decode('ascii', errors='replace')
                if 'Z' in cmd:
                    print(f"  0x{i:06X}: B command: '{cmd}'")
    
    # Look for 'K' commands (mentioned in DC1613A docs as SMBus clock)
    for i in range(len(data) - 5):
        if data[i] == ord('K'):
            context = data[i:min(i+10, len(data))]
            text = ''.join(chr(b) if 0x20 <= b <= 0x7E else '.' for b in context)
            if any(c.isdigit() for c in text):
                print(f"  0x{i:06X}: K command: '{text}'")

if __name__ == "__main__":
    extract_commands(r'C:\ITXR_Validation\part2.pcapng')
