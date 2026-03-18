"""Look at the VERY BEGINNING of the capture for init commands"""

def find_early_init(filename):
    with open(filename, 'rb') as f:
        data = f.read()
    
    print("="*60)
    print("Looking at the VERY START of capture for init commands")
    print("="*60)
    
    # The first commands after USB enumeration should be the init
    # Let's look at bytes 0x500 to 0x2000 (after pcapng headers)
    
    print("\nLooking for ALL command-like sequences in first 32KB:\n")
    
    # Commands we know work: 'i' for device ID
    # Commands with Z terminator seem important
    
    seen = set()
    for i in range(0x500, min(len(data), 0x32000)):
        # Look for sequences ending in Z
        if data[i] == ord('Z'):
            # Find start of this command (go back to find non-printable or another Z)
            start = i
            while start > 0 and 0x20 <= data[start-1] <= 0x7E and data[start-1] != ord('Z'):
                start -= 1
            if start < i:
                cmd = data[start:i+1]
                if 2 <= len(cmd) <= 30:
                    text = cmd.decode('ascii', errors='replace')
                    if text not in seen:
                        seen.add(text)
                        print(f"  0x{start:06X}: '{text}'")
    
    # Also look for standalone single commands (like 'i')
    print("\n\nLooking for isolated single letters (commands):\n")
    for i in range(0x500, min(len(data), 0x32000)):
        b = data[i]
        if 0x41 <= b <= 0x7A:  # A-Za-z
            # Check if isolated
            prev_ok = i == 0 or not (0x20 <= data[i-1] <= 0x7E)
            next_ok = i == len(data)-1 or not (0x20 <= data[i+1] <= 0x7E)
            if prev_ok and next_ok:
                print(f"  0x{i:06X}: '{chr(b)}' (0x{b:02X})")

if __name__ == "__main__":
    find_early_init(r'C:\ITXR_Validation\part2.pcapng')
