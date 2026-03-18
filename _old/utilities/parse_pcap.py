"""
Parse USB pcapng capture to find FTDI/DC1613A commands
Looking for the EEPROM store sequence from LTpowerPlay
"""
import struct

def parse_pcapng(filename):
    """Parse pcapng file and extract USB bulk transfer data"""
    
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*70)
    
    # Look for FTDI bulk OUT data (commands sent to DC1613A)
    # FTDI uses bulk endpoints, data will be ASCII commands
    
    # Common DC1613A command patterns to search for:
    patterns = [
        b'sS92',   # Start + write address 0x92 (0x49 << 1)
        b'S25',    # Register 0x25 (STORE_USER)
        b'S00',    # Register 0x00 (WRITE_PROTECTION)  
        b'pZ',     # Stop + execute
        b'w25',    # Word read of 0x25
        b'3AA8',   # Write protection unlock value
    ]
    
    print("\nSearching for DC1613A command patterns...")
    print("-"*70)
    
    for pattern in patterns:
        count = data.count(pattern)
        if count > 0:
            print(f"  Found '{pattern.decode('ascii', errors='replace')}' : {count} times")
            
            # Find positions
            pos = 0
            positions = []
            while True:
                pos = data.find(pattern, pos)
                if pos == -1:
                    break
                positions.append(pos)
                pos += 1
            
            # Show context around first few occurrences
            for i, p in enumerate(positions[:3]):
                start = max(0, p - 20)
                end = min(len(data), p + len(pattern) + 30)
                context = data[start:end]
                # Filter to printable ASCII
                context_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in context)
                print(f"    [{i+1}] @ {p}: ...{context_str}...")
    
    print("\n" + "="*70)
    print("Looking for complete command sequences...")
    print("-"*70)
    
    # Find all 'sS92' sequences (writes to address 0x49)
    pos = 0
    commands = []
    while True:
        # Look for start of command to 0x49 (write addr = 0x92)
        pos = data.find(b'sS92', pos)
        if pos == -1:
            break
        
        # Extract until we find 'Z' (execute)
        end = data.find(b'Z', pos)
        if end != -1 and end - pos < 50:  # Reasonable command length
            cmd = data[pos:end+1]
            # Check if it's printable
            try:
                cmd_str = cmd.decode('ascii')
                if all(c.isprintable() or c in '\r\n' for c in cmd_str):
                    commands.append((pos, cmd_str))
            except:
                pass
        pos += 1
    
    print(f"\nFound {len(commands)} write commands to address 0x49:")
    
    # Group similar commands
    cmd_counts = {}
    for pos, cmd in commands:
        if cmd in cmd_counts:
            cmd_counts[cmd] += 1
        else:
            cmd_counts[cmd] = 1
    
    print("\nUnique commands (sorted by count):")
    for cmd, count in sorted(cmd_counts.items(), key=lambda x: -x[1]):
        print(f"  [{count:3}x] {cmd}")
        
        # Decode the command
        if cmd.startswith('sS92S'):
            # Parse register and data
            parts = cmd[5:].rstrip('pZ').split('S')
            if len(parts) >= 1:
                try:
                    reg = int(parts[0], 16)
                    if len(parts) >= 2:
                        lsb = int(parts[1], 16)
                        if len(parts) >= 3:
                            msb = int(parts[2], 16)
                            value = (msb << 8) | lsb
                            print(f"         -> Write reg 0x{reg:02X} = 0x{value:04X}")
                        else:
                            print(f"         -> Write reg 0x{reg:02X} = 0x{lsb:02X} (byte)")
                    else:
                        print(f"         -> Send byte 0x{reg:02X}")
                except:
                    pass
    
    # Specifically look for STORE_USER (0x25) commands
    print("\n" + "="*70)
    print("STORE_USER (0x25) commands:")
    print("-"*70)
    
    store_cmds = [cmd for pos, cmd in commands if 'S25' in cmd or 's25' in cmd.lower()]
    for cmd in store_cmds:
        print(f"  {cmd}")

    # Also search for word read commands to 0x25
    print("\nWord read commands (w##Z pattern):")
    pos = 0
    while True:
        pos = data.find(b'w', pos)
        if pos == -1:
            break
        # Check if followed by 2 hex chars and Z
        if pos + 4 <= len(data):
            potential = data[pos:pos+4]
            try:
                cmd = potential.decode('ascii')
                if cmd[1:3].isalnum() and cmd[3] == 'Z':
                    reg = int(cmd[1:3], 16)
                    if reg == 0x25:
                        print(f"  @ {pos}: {cmd} (read STORE_USER)")
            except:
                pass
        pos += 1


if __name__ == "__main__":
    parse_pcapng(r"C:\570XPS_Validation\Part4.pcapng")
