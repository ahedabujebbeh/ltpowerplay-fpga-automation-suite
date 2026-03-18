"""Find the COMPLETE startup sequence"""

def find_startup(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print("Looking for startup sequence...")
    print("="*60)
    
    # The key commands we've found:
    # L012C14Z - appears at 0x030AD7
    # a55b01Z - appears at 0x030F43  
    # bD1Z - appears at 0x03162B
    # a55b00Z - appears at 0x0322CB
    # B0000Z - appears at 0x032633
    # Then SMBus: sSAAS00S00SCFpZ at 0x0335A3
    
    # Let's find ALL Z-terminated commands in the capture
    print("\nAll Z-terminated commands in capture:\n")
    
    z_commands = []
    i = 0
    while i < len(data):
        if data[i] == ord('Z'):
            # Go back to find start
            start = i
            while start > 0 and 0x20 <= data[start-1] <= 0x7E:
                start -= 1
            cmd = data[start:i+1]
            if 2 <= len(cmd) <= 50 and cmd[-1] == ord('Z'):
                text = cmd.decode('ascii', errors='replace')
                # Filter for actual commands (not random text)
                if not any(word in text.lower() for word in ['windows', 'wireshark', 'usb', 'intel']):
                    z_commands.append((start, text))
        i += 1
    
    # Print unique commands in order
    seen = set()
    for offset, cmd in z_commands[:100]:  # First 100
        if cmd not in seen:
            seen.add(cmd)
            print(f"  0x{offset:06X}: {cmd}")
    
    print(f"\n\nTotal unique Z-commands: {len(seen)}")
    
    # Now let's look at what 'e' commands exist (they appear in responses)
    print("\n" + "="*60)
    print("Looking for 'e' response patterns (echoed ACKs?):")
    print("="*60)
    
    # Look for patterns like 'eXX' where XX is hex
    for i in range(len(data) - 3):
        if data[i] == ord('e') and i > 0:
            # Check if followed by 2 hex digits
            try:
                next2 = data[i+1:i+3].decode('ascii')
                if all(c in '0123456789ABCDEFabcdef' for c in next2):
                    context = data[max(0,i-5):i+10]
                    # Only print first few unique
                    pass
            except:
                pass

if __name__ == "__main__":
    find_startup(r'C:\ITXR_Validation\part2.pcapng')
