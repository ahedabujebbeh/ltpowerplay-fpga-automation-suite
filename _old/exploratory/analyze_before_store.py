"""
Analyze what PowerUP does BEFORE the STORE command
"""
import struct

filename = r"C:\0_Ahed\capture.pcapng"

with open(filename, 'rb') as f:
    data = f.read()

print(f"File size: {len(data)} bytes")

# Known STORE offsets from previous analysis
STORE_OFFSETS = [1890819, 5001151]

# Look at commands before STORE
for store_offset in STORE_OFFSETS:
    print(f"\n{'='*60}")
    print(f"COMMANDS BEFORE STORE at offset {store_offset}")
    print('='*60)
    
    # Search backwards for VCB commands
    commands_found = []
    
    # Look 2000 bytes back
    start = max(0, store_offset - 2000)
    
    i = start
    while i < store_offset:
        # Look for VCB command pattern: [0x10, 0x14, ...]
        if data[i] == 0x10 and i + 1 < len(data) and data[i+1] == 0x14:
            cmd_end = min(i + 15, len(data))
            cmd = list(data[i:cmd_end])
            commands_found.append({
                'offset': i,
                'offset_from_store': i - store_offset,
                'cmd': cmd[:10]  # First 10 bytes
            })
        i += 1
    
    # Show last 15 commands before STORE
    print(f"\nLast 15 commands before STORE:")
    for cmd_info in commands_found[-15:]:
        cmd = cmd_info['cmd']
        offset_rel = cmd_info['offset_from_store']
        cmd_hex = ' '.join(f'{b:02X}' for b in cmd)
        
        # Decode
        if len(cmd) >= 5:
            wr_len = cmd[2]
            rd_len = cmd[3]
            reg = cmd[4]
            
            # Identify known registers
            reg_name = ""
            if reg == 0x15: reg_name = "STORE_USER_ALL"
            elif reg == 0x16: reg_name = "RESTORE_USER_ALL"
            elif reg == 0x21: reg_name = "VOUT_COMMAND"
            elif reg == 0x03: reg_name = "REG_0x03 (OPERATION?)"
            elif reg == 0xDB: reg_name = "REG_0xDB (MFR?)"
            
            print(f"  [{offset_rel:6d}] {cmd_hex[:30]}  WR={wr_len} RD={rd_len} REG={reg:02X} {reg_name}")

# Also find REG 0x03 commands
print("\n" + "="*60)
print("ALL REG_0x03 COMMANDS (might be important)")
print("="*60)

i = 0
reg03_cmds = []
while i < len(data) - 10:
    if data[i] == 0x10 and i + 4 < len(data) and data[i+1] == 0x14 and data[i+4] == 0x03:
        cmd = list(data[i:i+10])
        reg03_cmds.append({
            'offset': i,
            'cmd': cmd
        })
    i += 1

print(f"Found {len(reg03_cmds)} REG_0x03 commands")
for cmd_info in reg03_cmds[:10]:
    cmd = cmd_info['cmd']
    cmd_hex = ' '.join(f'{b:02X}' for b in cmd)
    print(f"  Offset {cmd_info['offset']}: {cmd_hex}")
