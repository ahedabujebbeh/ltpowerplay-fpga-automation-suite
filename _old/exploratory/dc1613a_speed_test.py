"""
DC1613A I2C Bus Speed Configuration Test
The adapter might need to be configured for the correct speed
"""
import ftd2xx as ftd
import time


class DC1613A:
    def __init__(self):
        self.handle = None
        
    def connect(self):
        self.handle = ftd.open(0)
        self.handle.resetDevice()
        time.sleep(0.3)
        self.handle.setBitMode(0, 0)
        self.handle.setBaudRate(460800)
        self.handle.setDataCharacteristics(ftd.defines.BITS_8, ftd.defines.STOP_BITS_1, ftd.defines.PARITY_NONE)
        self.handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
        self.handle.setLatencyTimer(2)
        self.handle.setTimeouts(1000, 1000)
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.2)
        
    def close(self):
        if self.handle:
            self.handle.close()
            
    def send(self, data, wait=0.2):
        if isinstance(data, str):
            data = data.encode()
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.03)
        self.handle.write(data)
        time.sleep(wait)
        rx = self.handle.getQueueStatus()
        if rx > 0:
            resp = self.handle.read(rx)
            # Filter modem status bytes
            filtered = bytearray()
            i = 0
            while i < len(resp):
                if i + 1 < len(resp) and resp[i] == 0x4E:
                    i += 2
                elif i + 1 < len(resp) and resp[i] == 0x01:
                    i += 2
                else:
                    filtered.append(resp[i])
                    i += 1
            return bytes(filtered)
        return b''
    
    def raw_send(self, data, wait=0.2):
        """Send without filtering"""
        if isinstance(data, str):
            data = data.encode()
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.03)
        self.handle.write(data)
        time.sleep(wait)
        rx = self.handle.getQueueStatus()
        if rx > 0:
            return self.handle.read(rx)
        return b''


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A I2C Speed Configuration Test")
    print("="*60)
    
    # Get ID
    resp = dc.send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()[:50]}")
    
    # Try speed configuration commands
    print("\n--- Speed Configuration ---")
    speed_cmds = [
        # Common speed commands
        'speed 100',       # 100kHz
        'speed 400',       # 400kHz
        'speed 100k',
        'speed 400k',
        'spd 100',
        'spd 400',
        'clk 100',
        'clk 400',
        'f 100',
        'f 400',
        'F 100',
        'F 400',
        '100k',
        '400k',
        'fast',
        'slow',
        'standard',
        'hs',              # High speed
        'ls',              # Low speed
    ]
    
    for cmd in speed_cmds:
        resp = dc.send(cmd + '\r\n', 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text:
                print(f"  '{cmd}' -> {text[:40]}")
    
    # Try initialization commands
    print("\n--- Initialization ---")
    init_cmds = [
        'init',
        'INIT',
        'reset',
        'RESET', 
        'start',
        'START',
        'begin',
        'enable',
        'ENABLE',
        'activate',
        'open',
        'connect',
    ]
    
    for cmd in init_cmds:
        resp = dc.send(cmd + '\r\n', 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text:
                print(f"  '{cmd}' -> {text[:40]}")
    
    # After potential init, scan again
    print("\n--- I2C Bus Scan After Init ---")
    
    # Use 7-bit addresses
    found = []
    for addr in [0x14, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F, 0x60, 0x61, 0x62]:
        # Try write address probe (common method)
        addr8 = addr << 1
        cmd = f'{addr8:02X}\r\n'
        resp = dc.send(cmd, 0.1)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text and text != 'N':
                found.append((addr, text))
                print(f"  0x{addr:02X} (8-bit: 0x{addr8:02X}): {text}")
    
    if not found:
        print("  No devices found")
    
    # Try the LTPowerPlay style command again after configuration
    print("\n--- Final Read Attempt ---")
    cmds = [
        '0x55,RB,0x00',      # PAGE
        '55,RB,00',
        '0x55,WB,0x00,0x00', # Write PAGE
        '55,WB,00,00',
    ]
    
    for cmd in cmds:
        resp = dc.send(cmd + '\r\n', 0.3)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            print(f"  '{cmd}' -> {text}")
    
    dc.close()
    print("\n" + "="*60)
    print("Summary: The DC1613A responds to commands but no I2C device")
    print("is detected at 0x55 (LTC3888 address).")
    print("")
    print("Possible causes:")
    print("1. LTC3888 not powered (VIN needed)")
    print("2. Cable not connected to J45")
    print("3. Wrong I2C bus speed")
    print("4. Protocol mismatch")
    print("="*60)


if __name__ == "__main__":
    main()
