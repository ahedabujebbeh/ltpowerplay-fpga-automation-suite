"""
DC1613A - Full I2C Bus Scan and Protocol Discovery
Using binary protocol probing
"""
import ftd2xx as ftd
import time


def scan_bus():
    print("="*60)
    print("DC1613A I2C Bus Scanner")
    print("="*60)
    
    handle = ftd.open(0)
    handle.resetDevice()
    time.sleep(0.3)
    
    # Configure
    handle.setBitMode(0, 0)
    handle.setBaudRate(460800)
    handle.setDataCharacteristics(ftd.defines.BITS_8, ftd.defines.STOP_BITS_1, ftd.defines.PARITY_NONE)
    handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
    handle.setLatencyTimer(2)
    handle.setTimeouts(1000, 1000)
    handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
    time.sleep(0.2)
    
    def send(data, wait=0.2):
        if isinstance(data, str):
            data = data.encode()
        handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.03)
        handle.write(data)
        time.sleep(wait)
        rx = handle.getQueueStatus()
        if rx > 0:
            resp = handle.read(rx)
            # Filter
            filtered = bytearray()
            i = 0
            while i < len(resp):
                if i + 1 < len(resp) and resp[i] == 0x4E:
                    i += 2
                else:
                    filtered.append(resp[i])
                    i += 1
            return filtered
        return b''
    
    # Get device info
    resp = send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()}")
    
    # Try 'K' command which is common for I2C commands
    print("\n--- Testing 'K' commands (common I2C interface) ---")
    
    # The 'K' protocol (used by some USB-I2C adapters):
    # K = Configure
    # Kn = Set mode n
    # K0 = Normal mode
    # K1 = Fast mode
    
    for k in ['K', 'K0', 'K1', 'K2', 'K3', 'K4', 'K5']:
        resp = send(k)
        if resp:
            print(f"  {k}: {resp}")
    
    # Try 'U' commands (USBTINY/AVRDUDE style)
    print("\n--- Testing 'U' commands ---")
    for u in ['U', 'U0', 'U1']:
        resp = send(u)
        if resp:
            print(f"  {u}: {resp}")
    
    # Linear Tech specific - try 'L' commands
    print("\n--- Testing 'L' commands (Linear Tech) ---")
    for l in ['L', 'L0', 'L1', 'l', 'l0', 'l1']:
        resp = send(l)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  {l}: {text[:50]}")
    
    # LTC uses specific binary protocol - let me try reverse engineering
    # Based on the response "USBSMB,PIC,00,01,DC,DC1613"
    # This is clearly a PIC-based SMBus interface
    
    print("\n--- Testing Binary Protocol ---")
    
    # Binary protocols often use:
    # <CMD><LEN><DATA>
    # Common CMDs: 0x10=Read, 0x20=Write, 0x30=Scan
    
    for cmd in [0x10, 0x11, 0x12, 0x20, 0x21, 0x30, 0x31, 0x40, 0x41, 0x50]:
        resp = send(bytes([cmd]))
        if resp and len(resp) > 0:
            print(f"  0x{cmd:02X}: {resp.hex()} = {resp}")
    
    # Try <CMD><ADDR>
    print("\n--- Binary <CMD><ADDR> test for 0x55 ---")
    for cmd in range(0x00, 0x100, 0x10):
        resp = send(bytes([cmd, 0x55]))
        if resp and len(resp) > 1:
            print(f"  0x{cmd:02X} 55: {resp.hex()}")
    
    # Let's try the ASCII protocol more carefully
    # The scan showed 'sXX' returning something
    print("\n--- Full Address Scan with 's' command ---")
    
    # Scan all 7-bit addresses
    devices = []
    for addr in range(0x08, 0x78):
        # Use 8-bit address format (left-shifted)
        addr8 = addr << 1  # Write address
        cmd = f's{addr8:02X}'
        resp = send(cmd, 0.05)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text and text != 'N' and len(text) <= 10:
                devices.append((addr, addr8, text))
    
    if devices:
        print("\nFound devices:")
        for addr7, addr8, resp in devices:
            print(f"  7-bit: 0x{addr7:02X}, 8-bit: 0x{addr8:02X}, Response: {resp}")
    else:
        print("  No devices found with 's' command")
    
    # Try 7-bit address directly
    print("\n--- Scan with 7-bit address directly ---")
    devices7 = []
    for addr in [0x14, 0x50, 0x55, 0x56, 0x57, 0x58, 0x60, 0x61, 0x62]:  # Common addresses
        cmd = f's{addr:02X}'
        resp = send(cmd, 0.1)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            print(f"  s{addr:02X}: '{text}'")
    
    # What about 'a' for address?
    print("\n--- Testing 'a' address command ---")
    for cmd in ['a55', 'a 55', 'a0x55', 'addr 55', 'address 55']:
        resp = send(cmd)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  {cmd}: {text[:40]}")
    
    # Try 'p' for probe
    print("\n--- Testing 'p' probe command ---")
    for cmd in ['p', 'p55', 'p 55', 'probe', 'probe 55']:
        resp = send(cmd)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  {cmd}: {text[:40]}")
    
    # Try 'b' for bus
    print("\n--- Testing 'b' bus command ---")
    for cmd in ['b', 'b55', 'bus', 'bus scan']:
        resp = send(cmd)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  {cmd}: {text[:40]}")
    
    handle.close()
    print("\n" + "="*60)
    print("Scan Complete")
    print("="*60)


if __name__ == "__main__":
    scan_bus()
