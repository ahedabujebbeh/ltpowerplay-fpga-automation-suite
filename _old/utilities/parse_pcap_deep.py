"""
Deep parse of pcapng to find ALL commands sent to LTC2937
Looking for the exact EEPROM store sequence
"""
import struct

def parse_pcap(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    
    # Find all DC1613A command patterns in the raw data
    # Commands start with lowercase letters and end with Z
    
    # Look for sS (start + write address) patterns
    print("\n" + "="*70)
    print("Searching for ALL sS patterns (write commands)...")
    print("="*70)
    
    i = 0
    write_cmds = []
    while i < len(data) - 20:
        # Look for sS followed by hex digits
        if data[i:i+2] == b'sS':
            # Try to extract the full command up to Z or p
            cmd_start = i
            cmd = b'sS'
            j = i + 2
            while j < len(data) and j < i + 30:
                c = data[j:j+1]
                if c == b'Z':
                    cmd += c
                    break
                elif c == b'p':
                    cmd += c
                    # Look for Z after p
                    if j+1 < len(data) and data[j+1:j+2] == b'Z':
                        cmd += b'Z'
                        j += 1
                    break
                elif c.isalnum() or c == b'S':
                    cmd += c
                else:
                    break
                j += 1
            
            if b'Z' in cmd or b'p' in cmd:
                cmd_str = cmd.decode('ascii', errors='replace')
                if len(cmd_str) >= 6:  # Minimum valid command
                    write_cmds.append((cmd_start, cmd_str))
            i = j
        else:
            i += 1
    
    print(f"\nFound {len(write_cmds)} sS commands:")
    seen = {}
    for pos, cmd in write_cmds:
        if cmd not in seen:
            seen[cmd] = []
        seen[cmd].append(pos)
    
    for cmd, positions in sorted(seen.items(), key=lambda x: x[1][0]):
        print(f"  [{len(positions):2d}x] {cmd}")
        # Decode the command
        if cmd.startswith('sS') and 'S' in cmd[2:]:
            parts = cmd[2:].rstrip('pZ').split('S')
            if len(parts) >= 2:
                addr = int(parts[0], 16) if parts[0] else 0
                reg = int(parts[1], 16) if parts[1] else 0
                print(f"       -> Addr=0x{addr:02X} (7-bit: 0x{addr>>1:02X}), Reg=0x{reg:02X}", end="")
                if len(parts) == 3:
                    d = int(parts[2], 16)
                    print(f", Data=0x{d:02X} (byte)")
                elif len(parts) == 4:
                    lsb = int(parts[2], 16)
                    msb = int(parts[3], 16)
                    word = (msb << 8) | lsb
                    print(f", Data=0x{word:04X} (word)")
                else:
                    print(" (send byte cmd)")
    
    # Also look for just 'S' followed by hex that might be part of commands
    print("\n" + "="*70)
    print("Looking for patterns around 0x25 (STORE_USER)...")
    print("="*70)
    
    for i in range(len(data) - 5):
        # Look for S25 or S 25 patterns
        if data[i:i+3] == b'S25':
            context = data[max(0,i-20):i+20]
            print(f"  @ {i}: {context}")
    
    # Look for any command to register 0x25
    print("\n" + "="*70)
    print("Looking for write to address 0x92 (LTC2937)...")
    print("="*70)
    
    for i in range(len(data) - 10):
        if data[i:i+4] == b'S92S':
            context = data[max(0,i-5):i+20]
            # Try to decode
            try:
                ctx_str = context.decode('ascii', errors='replace')
                print(f"  @ {i}: {ctx_str}")
            except:
                pass

    return write_cmds

# Parse Part5
cmds = parse_pcap(r"C:\570XPS_Validation\Part5.pcapng")
