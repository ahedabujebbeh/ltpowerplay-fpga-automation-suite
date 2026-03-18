"""
Parse pcapng to show all commands in ORDER with timestamps
"""
import struct

def parse_ordered(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"Parsing {filename}")
    print(f"Size: {len(data)} bytes")
    
    # Find all commands with their positions
    commands = []
    
    # Find sS patterns (write commands)
    i = 0
    while i < len(data) - 30:
        if data[i:i+2] == b'sS':
            j = i + 2
            cmd = b'sS'
            while j < len(data) and j < i + 30:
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
                elif c.isalnum() or c == b'S':
                    cmd += c
                else:
                    break
                j += 1
            if len(cmd) >= 6 and (b'Z' in cmd or b'p' in cmd):
                commands.append((i, cmd.decode('ascii', errors='replace'), 'WRITE'))
            i = j
        elif data[i:i+1] == b'w' and data[i+1:i+3].isalnum():
            # Read command w##Z
            if i+4 < len(data) and data[i+3:i+4] == b'Z':
                cmd = data[i:i+4].decode('ascii', errors='replace')
                commands.append((i, cmd, 'READ'))
                i += 4
            else:
                i += 1
        else:
            i += 1
    
    # Sort by position (order in capture)
    commands.sort(key=lambda x: x[0])
    
    # Show commands to LTC2937 (address 0x92 or 0x49)
    print("\n" + "="*70)
    print("Commands to LTC2937 (addr 0x49/0x92) in order:")
    print("="*70)
    
    ltc_cmds = []
    for pos, cmd, typ in commands:
        if 'S92S' in cmd or (cmd.startswith('w') and len(cmd) == 4):
            ltc_cmds.append((pos, cmd, typ))
    
    # Show last 50 commands
    print(f"\nLast 50 commands (of {len(ltc_cmds)} total):")
    for pos, cmd, typ in ltc_cmds[-50:]:
        # Decode
        if cmd.startswith('sS92S'):
            parts = cmd[5:].rstrip('pZ').split('S')
            reg = int(parts[0], 16) if parts[0] else 0
            if len(parts) == 1:
                detail = f"send_byte(0x{reg:02X})"
            elif len(parts) == 3:
                lsb = int(parts[1], 16)
                msb = int(parts[2], 16)
                word = (msb << 8) | lsb
                detail = f"write_word(0x{reg:02X}, 0x{word:04X})"
            else:
                detail = cmd
            print(f"  @{pos:8d}: {cmd:25s} -> {detail}")
        else:
            print(f"  @{pos:8d}: {cmd:25s} -> read")

# Parse Part5
parse_ordered(r"C:\570XPS_Validation\Part5.pcapng")
