"""
DC1613A - Probing 0x56 and investigating protocol
Found device at 0x56 responding with "A1"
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
            
    def send(self, data, wait=0.15):
        if isinstance(data, str):
            data = data.encode()
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.02)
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


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A - Protocol Investigation")
    print("="*60)
    
    # Get ID first
    resp = dc.send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()[:50]}")
    
    # Activate the device
    dc.send(b'activate')
    time.sleep(0.1)
    
    # Do a full I2C address scan
    print("\n--- Full I2C Address Scan (7-bit) ---")
    for addr in range(0x08, 0x78):
        # Try using the 8-bit write address as command
        addr8_w = addr << 1
        addr8_r = (addr << 1) | 1
        
        # Send just the write address
        resp = dc.send(f'{addr8_w:02X}', 0.08)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        
        if text and text not in ['N', '', 'e', 'F', 'FF']:
            print(f"  0x{addr:02X} (W:0x{addr8_w:02X} R:0x{addr8_r:02X}): '{text}'")
    
    # The LTC3888 might be at a different address or need power
    # Let's try common PMBus addresses
    print("\n--- PMBus Address Scan ---")
    pmbus_addrs = [0x10, 0x11, 0x12, 0x13, 0x14, 0x20, 0x40, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F]
    
    for addr in pmbus_addrs:
        # Try LTPowerPlay format
        cmd = f'{addr:02X},RB,00'  # Read PAGE register
        resp = dc.send(cmd + '\r\n', 0.15)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        if text and text != 'N':
            print(f"  0x{addr:02X}: {text}")
    
    # Let's understand the 'A1' response we got earlier
    print("\n--- Understanding 'A1' Response ---")
    
    # A1 could be:
    # - ACK + 1 (byte)
    # - ASCII response
    # - Part of a longer response
    
    test_cmds = [
        'AC',           # 8-bit write for 0x56
        'AD',           # 8-bit read for 0x56
        'AC00',         # Write addr + reg
        'AC00AD',       # Write, reg, read
        '56',           # 7-bit
        '56,R,00',      # Read reg 0
        '56,RB,00',     # Read byte
        '56,RW,00',     # Read word
    ]
    
    for cmd in test_cmds:
        resp = dc.send(cmd + '\r\n', 0.2)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        if text:
            print(f"  '{cmd}': {text} (hex: {resp.hex()})")
    
    # Try with different read command formats
    print("\n--- Read Command Formats at 0x56 ---")
    
    read_cmds = [
        ('56 RB 00', 'Space sep'),
        ('56,RB,00', 'Comma sep'),
        ('0x56,RB,0x00', 'Hex prefix'),
        ('R 56 00', 'R prefix'),
        ('RB 56 00', 'RB prefix'),
        ('r56:00', 'Colon'),
        ('s56r00', 's-addr-r-reg'),
    ]
    
    for cmd, desc in read_cmds:
        resp = dc.send(cmd + '\r\n', 0.2)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        if text:
            print(f"  '{cmd}' ({desc}): {text}")
    
    dc.close()
    print("\n" + "="*60)


if __name__ == "__main__":
    main()
