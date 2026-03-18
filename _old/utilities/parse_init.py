"""Parse pcapng file to find FULL command sequence including init"""

def parse_pcapng(filename):
    """Extract ALL data from pcapng including init sequence"""
    
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*60)
    
    # Look for all ASCII sequences that could be commands
    # Focus on finding the init/online sequence BEFORE the SMBus commands
    
    # The SMBus commands we found are at offset ~0x33000
    # So init commands should be BEFORE that
    
    print("\n=== Looking for commands in first 200KB (init phase) ===\n")
    
    i = 0
    while i < min(len(data), 220000):
        # Look for sequences of printable ASCII  
        if 0x20 <= data[i] <= 0x7E:
            start = i
            while i < len(data) and 0x20 <= data[i] <= 0x7E:
                i += 1
            seq = data[start:i]
            if 2 <= len(seq) <= 50:
                text = seq.decode('ascii', errors='replace')
                # Filter for interesting patterns (single letters could be commands)
                if text not in ['', ' '] and any(c.isalpha() for c in text):
                    # Check context - is this near USB packet structure?
                    print(f"  0x{start:06X}: '{text}'")
        else:
            i += 1
    
    # Also look for the 'Z' command that appears at end of SMBus commands
    print("\n=== Looking for 'Z' commands ===\n")
    for i in range(len(data)):
        if data[i] == ord('Z'):
            context_start = max(0, i - 20)
            context = data[context_start:i+5]
            printable = ''.join(chr(b) if 0x20 <= b <= 0x7E else '.' for b in context)
            print(f"  0x{i:06X}: ...{printable}")

if __name__ == "__main__":
    parse_pcapng(r'C:\ITXR_Validation\part2.pcapng')
