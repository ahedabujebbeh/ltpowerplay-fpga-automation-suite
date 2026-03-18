"""Extract exact USB OUT data from capture"""

def extract_usb_data(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File: {filename}")
    print(f"Size: {len(data)} bytes")
    print("="*60)
    
    # USB Bulk OUT packets to endpoint 0x02 contain commands
    # USB Bulk IN packets from endpoint 0x81 contain responses
    
    # Look for command/response pairs
    # Commands we care about are ASCII text
    
    # Find all sequences that look like DC1613A commands
    # They should be:
    # 1. Short ASCII strings (1-30 chars)
    # 2. End with newline or specific terminator
    
    print("\nExtracting command sequences near start of SMBus traffic...\n")
    
    # The SMBus commands start around offset 0x30000
    # Let's look at what happens just before (init sequence)
    
    # Look from 0x30000 backwards to find init
    start_region = 0x30000
    
    # Find all Z-terminated commands in the region before SMBus
    commands = []
    i = 0x30000
    while i < 0x34000:
        # Look for printable ASCII sequences
        if 0x20 <= data[i] <= 0x7E:
            seq_start = i
            while i < len(data) and 0x20 <= data[i] <= 0x7E:
                i += 1
            seq = data[seq_start:i]
            if len(seq) >= 2:
                text = seq.decode('ascii')
                # Filter for command-like patterns
                if any(c in text for c in 'sSpZrRLaBb'):
                    commands.append((seq_start, text))
        else:
            i += 1
    
    # Print unique commands
    seen = set()
    for offset, cmd in commands:
        if cmd not in seen and len(cmd) < 40:
            seen.add(cmd)
            print(f"  0x{offset:06X}: {cmd}")
    
    # Look specifically for the init just before first sSAA command
    print("\n" + "="*60)
    print("Commands immediately before first SMBus (sSAA):")
    print("="*60)
    
    # Find first sSAA
    first_smbus = data.find(b'sSAA')
    if first_smbus > 0:
        print(f"\nFirst SMBus at offset 0x{first_smbus:X}")
        # Look at 2000 bytes before
        region_start = max(0, first_smbus - 2000)
        region = data[region_start:first_smbus]
        
        # Find all commands in this region
        print(f"\nCommands in region 0x{region_start:X} to 0x{first_smbus:X}:\n")
        
        i = 0
        while i < len(region):
            if 0x20 <= region[i] <= 0x7E:
                seq_start = i
                while i < len(region) and 0x20 <= region[i] <= 0x7E:
                    i += 1
                seq = region[seq_start:i]
                if 2 <= len(seq) <= 30:
                    text = seq.decode('ascii')
                    print(f"    0x{region_start + seq_start:06X}: '{text}'")
            else:
                i += 1

if __name__ == "__main__":
    extract_usb_data(r'C:\ITXR_Validation\part2.pcapng')
