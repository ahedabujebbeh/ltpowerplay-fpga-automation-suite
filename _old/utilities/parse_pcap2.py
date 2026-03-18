"""
Deep parse of USB pcapng to find all FTDI commands
"""

def parse_pcapng_deep(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    print("="*70)
    
    # Search for ALL 'sS' command starts (SMBus write start)
    print("\nAll SMBus START+WRITE sequences (sS pattern):")
    print("-"*70)
    
    pos = 0
    all_cmds = []
    while True:
        pos = data.find(b'sS', pos)
        if pos == -1:
            break
        
        # Extract command until Z or until non-printable
        end = pos + 2
        while end < len(data) and end - pos < 40:
            if data[end:end+1] == b'Z':
                end += 1
                break
            if not (32 <= data[end] < 127):
                break
            end += 1
        
        cmd = data[pos:end]
        try:
            cmd_str = cmd.decode('ascii')
            if 'Z' in cmd_str and len(cmd_str) > 4:
                all_cmds.append((pos, cmd_str))
        except:
            pass
        pos += 1
    
    print(f"Found {len(all_cmds)} sS...Z commands\n")
    
    # Show unique commands
    unique = {}
    for pos, cmd in all_cmds:
        if cmd in unique:
            unique[cmd].append(pos)
        else:
            unique[cmd] = [pos]
    
    for cmd, positions in sorted(unique.items(), key=lambda x: -len(x[1])):
        print(f"[{len(positions):3}x] {cmd}")
    
    # Look for 'w' commands (word read)
    print("\n" + "="*70)
    print("Word read commands (w##Z):")
    print("-"*70)
    
    pos = 0
    reads = []
    while True:
        pos = data.find(b'w', pos)
        if pos == -1:
            break
        
        if pos + 4 <= len(data):
            chunk = data[pos:pos+4]
            try:
                s = chunk.decode('ascii')
                if len(s) == 4 and s[3] == 'Z' and all(c in '0123456789ABCDEFabcdef' for c in s[1:3]):
                    reg = int(s[1:3], 16)
                    reads.append((pos, reg, s))
            except:
                pass
        pos += 1
    
    print(f"Found {len(reads)} word reads\n")
    
    # Group by register
    by_reg = {}
    for pos, reg, cmd in reads:
        if reg not in by_reg:
            by_reg[reg] = 0
        by_reg[reg] += 1
    
    for reg in sorted(by_reg.keys()):
        count = by_reg[reg]
        print(f"  Reg 0x{reg:02X}: {count} reads")
    
    # Look for addresses other than 0x92 (0x49)
    print("\n" + "="*70)
    print("Looking for different I2C addresses...")
    print("-"*70)
    
    # Pattern: sS followed by 2 hex chars (address)
    addresses = {}
    for pos, cmd in all_cmds:
        if len(cmd) >= 4 and cmd.startswith('sS'):
            try:
                addr_str = cmd[2:4]
                addr = int(addr_str, 16)
                if addr not in addresses:
                    addresses[addr] = []
                addresses[addr].append(cmd)
            except:
                pass
    
    for addr in sorted(addresses.keys()):
        cmds = addresses[addr]
        addr7 = addr >> 1
        rw = "W" if (addr & 1) == 0 else "R"
        print(f"\nAddress 0x{addr:02X} (7-bit: 0x{addr7:02X}, {rw}): {len(cmds)} commands")
        
        # Show unique commands for this address
        unique_addr = {}
        for cmd in cmds:
            if cmd not in unique_addr:
                unique_addr[cmd] = 0
            unique_addr[cmd] += 1
        
        for cmd, cnt in sorted(unique_addr.items(), key=lambda x: -x[1])[:10]:
            print(f"  [{cnt:3}x] {cmd}")
            
            # Decode
            parts = cmd[4:].rstrip('pZqQ').split('S')
            if parts and parts[0]:
                try:
                    reg = int(parts[0], 16)
                    print(f"         Reg 0x{reg:02X}", end="")
                    if len(parts) >= 2:
                        lsb = int(parts[1], 16) if parts[1] else 0
                        if len(parts) >= 3:
                            msb = int(parts[2], 16) if parts[2] else 0
                            val = (msb << 8) | lsb
                            print(f" = 0x{val:04X}")
                        else:
                            print(f" = 0x{lsb:02X}")
                    else:
                        print(" (send byte)")
                except:
                    print()
    
    # Search for raw byte patterns that might be STORE commands
    print("\n" + "="*70)
    print("Searching for 0x25 byte in context...")
    print("-"*70)
    
    pos = 0
    count = 0
    while True:
        pos = data.find(b'\x25', pos)
        if pos == -1:
            break
        
        # Get context
        start = max(0, pos - 10)
        end = min(len(data), pos + 15)
        context = data[start:end]
        
        # Check if it looks like ASCII command context
        ascii_context = ''.join(chr(b) if 32 <= b < 127 else f'[{b:02X}]' for b in context)
        
        if 'S' in ascii_context or 's' in ascii_context:
            print(f"  @ {pos}: {ascii_context}")
            count += 1
            if count > 20:
                print("  ... (truncated)")
                break
        
        pos += 1

if __name__ == "__main__":
    parse_pcapng_deep(r"C:\570XPS_Validation\Part4.pcapng")
