"""
DC1613A - Testing "Go Online" initialization
LTPowerPlay has a "Go Online" button - we need to find that command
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
            # Filter modem status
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
    print("DC1613A - Finding 'Go Online' Command")
    print("="*60)
    
    # Get ID
    resp = dc.send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()[:50]}")
    
    # Try various "online" / "enable" / "start" commands
    print("\n--- Testing Online/Enable Commands ---")
    
    online_cmds = [
        # Common online/enable commands
        'o',            # online
        'O',            # Online
        'on',           # on
        'ON',           # ON
        'online',       # online
        'ONLINE',
        'g',            # go
        'G',            # Go
        'go',           # go
        'GO',
        'e',            # enable
        'E',            # Enable
        'en',           # enable
        'EN',
        'enable',
        'ENABLE',
        'c',            # connect
        'C',            # Connect
        'connect',
        'CONNECT',
        'start',
        'START',
        'run',
        'RUN',
        'init',
        'INIT',
        'open',
        'OPEN',
        'begin',
        'BEGIN',
        'activate',
        'ACTIVATE',
        'a',            # activate
        'A',
        'b',            # begin
        'B',
        'k',            # possible command
        'K',
        'l',            # possible command
        'L',
        'u',            # possible command
        'U',
        'x',            # execute
        'X',
        'z',            # possible
        'Z',
        # Numeric commands
        '0',
        '1',
        '2',
        '3',
        # Control characters
        '\x00',         # NULL
        '\x01',         # SOH
        '\x02',         # STX
        '\x03',         # ETX
        '\x04',         # EOT
        '\x06',         # ACK
        '\x11',         # DC1 (XON)
        '\x13',         # DC3 (XOFF)
        '\x1B',         # ESC
    ]
    
    for cmd in online_cmds:
        resp = dc.send(cmd, 0.15)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text and len(text) > 0 and text not in ['N', 'e', 'F']:
                if cmd.isprintable():
                    print(f"  '{cmd}': {text[:50]}")
                else:
                    print(f"  0x{ord(cmd):02X}: {text[:50]}")
    
    # After trying commands, scan for LTC3888
    print("\n--- Scanning for LTC3888 at 0x55 ---")
    
    # Try probe
    addr_w = 0x55 << 1  # 0xAA
    cmd = f's{addr_w:02x}p'
    resp = dc.send(cmd, 0.15)
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  Probe 0x55: '{text}' ({'ACK' if text != 'N' else 'NACK'})")
    
    # Try reading a register
    addr_r = (0x55 << 1) | 1  # 0xAB
    cmd = f's{addr_w:02x}00r{addr_r:02x}rp'  # Read PAGE register
    resp = dc.send(cmd, 0.2)
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  Read PAGE (0x00): '{text}'")
    
    # Try the MFR_SPECIAL_ID register
    cmd = f's{addr_w:02x}99r{addr_r:02x}rrp'  # Read word
    resp = dc.send(cmd, 0.2)
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  Read MFR_SPECIAL_ID (0x99): '{text}'")
    
    # Full bus scan
    print("\n--- Full I2C Bus Scan ---")
    found = []
    for addr in range(0x08, 0x78):
        addr_w = addr << 1
        cmd = f's{addr_w:02x}p'
        resp = dc.send(cmd, 0.05)
        text = resp.decode('ascii', errors='replace').strip()
        if text and text != 'N':
            found.append((addr, text))
    
    if found:
        print(f"Found {len(found)} responses:")
        for addr, text in found[:20]:  # Show first 20
            print(f"  0x{addr:02X}: '{text}'")
    else:
        print("No devices found (all NACK)")
    
    dc.close()
    print("\n" + "="*60)


if __name__ == "__main__":
    main()
