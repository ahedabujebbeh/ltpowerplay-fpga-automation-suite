"""
Analyze USB capture to find STORE command sequence from PowerUP
"""
import struct

def parse_pcapng(filename):
    """Parse pcapng file and extract USB bulk OUT data"""
    
    packets = []
    
    with open(filename, 'rb') as f:
        data = f.read()
    
    print(f"File size: {len(data)} bytes")
    
    # Find USB bulk OUT packets
    # Looking for patterns that look like our VCB commands
    # VCB format: [0x10, addr, wr_len, rd_len, reg, ...]
    
    # Search for packet patterns
    i = 0
    packet_num = 0
    
    # Look for USB URB headers and extract bulk data
    # USBPcap format has specific headers
    
    bulk_out_packets = []
    
    # Simple approach: scan for our known patterns
    # VCB commands start with 0x10 (I2C command) or similar
    
    while i < len(data) - 20:
        # Look for potential VCB command patterns
        # Bulk OUT to endpoint 0x02
        
        # Check for patterns that look like VCB I2C commands
        # [0x10, 0x14, ...] - our known pattern
        
        if data[i] == 0x10 and i + 1 < len(data):
            addr = data[i+1]
            if addr == 0x14:  # Our I2C address
                # Found potential VCB command
                context_start = max(0, i - 10)
                context_end = min(len(data), i + 20)
                context = data[context_start:context_end]
                
                # Extract the command
                cmd_len = min(10, len(data) - i)
                cmd = list(data[i:i+cmd_len])
                
                bulk_out_packets.append({
                    'offset': i,
                    'cmd': cmd,
                    'context': list(context)
                })
        
        i += 1
    
    print(f"\nFound {len(bulk_out_packets)} potential VCB commands to address 0x14")
    
    # Analyze unique commands
    unique_cmds = {}
    for pkt in bulk_out_packets:
        cmd_key = tuple(pkt['cmd'][:5])  # First 5 bytes as key
        if cmd_key not in unique_cmds:
            unique_cmds[cmd_key] = []
        unique_cmds[cmd_key].append(pkt)
    
    print(f"\nUnique command patterns: {len(unique_cmds)}")
    print("\n" + "="*60)
    print("VCB COMMANDS FOUND:")
    print("="*60)
    
    for cmd_key, pkts in sorted(unique_cmds.items()):
        cmd = list(cmd_key)
        cmd_hex = ' '.join(f'{b:02X}' for b in cmd)
        
        # Interpret the command
        if len(cmd) >= 5:
            usb_cmd = cmd[0]
            i2c_addr = cmd[1]
            wr_len = cmd[2]
            rd_len = cmd[3]
            pmbus_reg = cmd[4]
            
            # Known PMBus registers
            reg_names = {
                0x01: "OPERATION",
                0x10: "WRITE_PROTECT",
                0x15: "STORE_USER_ALL",
                0x16: "RESTORE_USER_ALL",
                0x19: "CAPABILITY",
                0x20: "VOUT_MODE",
                0x21: "VOUT_COMMAND",
                0x46: "IOUT_OC_FAULT_LIMIT",
                0x8B: "READ_VOUT",
                0x8C: "READ_IOUT",
                0x99: "MFR_ID",
                0xD5: "MFR_MODE",
                0xFA: "EEPROM_PASSWORD",
            }
            
            reg_name = reg_names.get(pmbus_reg, f"REG_0x{pmbus_reg:02X}")
            
            print(f"\n[{cmd_hex}] x{len(pkts)}")
            print(f"  USB_CMD=0x{usb_cmd:02X}, ADDR=0x{i2c_addr:02X}, WR={wr_len}, RD={rd_len}")
            print(f"  PMBus Register: {reg_name}")
            
            # Show full command if it has data
            if len(pkts) > 0:
                full_cmd = pkts[0]['cmd']
                if len(full_cmd) > 5:
                    data_bytes = full_cmd[5:]
                    print(f"  Data: {' '.join(f'{b:02X}' for b in data_bytes)}")
            
            # Special highlight for STORE command
            if pmbus_reg == 0x15:
                print(f"  *** THIS IS THE STORE COMMAND! ***")

    # Now look specifically for STORE (0x15) and any commands around it
    print("\n" + "="*60)
    print("SEARCHING FOR STORE COMMAND (0x15):")
    print("="*60)
    
    store_found = False
    for pkt in bulk_out_packets:
        cmd = pkt['cmd']
        if len(cmd) >= 5 and cmd[4] == 0x15:
            store_found = True
            print(f"\nSTORE found at offset {pkt['offset']}")
            print(f"  Full command: {' '.join(f'{b:02X}' for b in cmd)}")
            print(f"  Context: {' '.join(f'{b:02X}' for b in pkt['context'])}")
    
    if not store_found:
        print("\nNo STORE (0x15) command found!")
        print("Looking for any command with 0x15 in it...")
        
        for pkt in bulk_out_packets:
            if 0x15 in pkt['cmd']:
                print(f"\n  Offset {pkt['offset']}: {' '.join(f'{b:02X}' for b in pkt['cmd'])}")
    
    return bulk_out_packets

# Also try raw search for interesting byte patterns
def raw_search(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print("\n" + "="*60)
    print("RAW SEARCH FOR KEY PATTERNS:")
    print("="*60)
    
    # Search for STORE command patterns
    patterns = [
        (b'\x10\x14\x01\x00\x15', "STORE: [10 14 01 00 15]"),
        (b'\x10\x14\x02\x00\x15', "STORE with data: [10 14 02 00 15]"),
        (b'\x10\x14\x03\x00\x15', "STORE with 2-byte data: [10 14 03 00 15]"),
        (b'\x10\x00\x01\x00\x15', "Broadcast STORE: [10 00 01 00 15]"),
        (b'\x11\x14', "USB cmd 0x11: [11 14]"),
        (b'\x12\x14', "USB cmd 0x12: [12 14]"),
    ]
    
    for pattern, name in patterns:
        count = data.count(pattern)
        if count > 0:
            print(f"\n{name}: Found {count} times")
            # Find first occurrence
            idx = data.find(pattern)
            context = data[max(0,idx-5):idx+20]
            print(f"  First at offset {idx}: {' '.join(f'{b:02X}' for b in context)}")

if __name__ == "__main__":
    filename = r"C:\0_Ahed\capture.pcapng"
    
    print("="*60)
    print("USB CAPTURE ANALYSIS")
    print("="*60)
    
    try:
        packets = parse_pcapng(filename)
        raw_search(filename)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
