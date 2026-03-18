"""Find the init sequence before the first SMBus command"""

def find_init_sequence(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*60)
    print("\nLooking for init commands BEFORE first SMBus (offset < 0x33000)\n")
    
    # Find all potentially meaningful command sequences before SMBus traffic
    # SMBus starts around 0x33500
    
    # Look for sequences that look like commands
    # Commands are typically short ASCII strings
    
    i = 0
    end = 0x33500  # Stop before SMBus traffic
    
    commands = []
    
    while i < end:
        if 0x20 <= data[i] <= 0x7E:
            start = i
            while i < end and 0x20 <= data[i] <= 0x7E:
                i += 1
            seq = data[start:i]
            if 1 <= len(seq) <= 30:
                text = seq.decode('ascii')
                # Filter: must have at least one letter
                if any(c.isalpha() for c in text):
                    commands.append((start, text))
        else:
            i += 1
    
    # Group by likely packet structure
    # USB packets have ~32-64 byte structure
    
    # Look for commands that start with uppercase letters (likely commands)
    print("=== Likely command sequences ===\n")
    for offset, text in commands:
        text = text.strip()
        if len(text) >= 1 and len(text) <= 20:
            # Filter out obvious metadata
            if text not in ['USBPcap1', 'M<+'] and 'Windows' not in text and 'Wireshark' not in text:
                # Check if it looks like a command
                if text[0].isupper() or text[0] in ['s', 'p', 'r', 'i']:
                    print(f"  0x{offset:06X}: '{text}'")
    
    # Also specifically look for lowercase single-letter commands
    print("\n=== Single letter commands in init phase ===\n")
    seen = set()
    for i in range(min(end, 0x20000)):  # First 128KB
        b = data[i]
        # Printable ASCII
        if 0x41 <= b <= 0x7A:  # A-Z, a-z
            # Check if isolated (surrounded by non-printable)
            prev_printable = i > 0 and 0x20 <= data[i-1] <= 0x7E
            next_printable = i < len(data)-1 and 0x20 <= data[i+1] <= 0x7E
            
            if not prev_printable and not next_printable:
                char = chr(b)
                if char not in seen:
                    seen.add(char)
                    print(f"  0x{i:06X}: '{char}' (0x{b:02X})")

if __name__ == "__main__":
    find_init_sequence(r'C:\ITXR_Validation\part2.pcapng')
