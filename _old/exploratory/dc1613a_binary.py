"""
DC1613A - Binary Protocol Analysis
The 'A1' response pattern suggests a specific protocol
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
    print("DC1613A - Binary Protocol Deep Dive")
    print("="*60)
    
    # The device ID response gives us clues:
    # "USBSMB,PIC,00,01,DC,DC1613"
    # This suggests:
    # - USBSMB: USB to SMBus adapter
    # - PIC: PIC microcontroller based
    # - 00,01: Version numbers
    # - DC,DC1613: Model identifier
    
    # The 'A1' responses we're seeing at various addresses
    # might be:
    # - 'A' = ACK indication
    # - '1' = 1 byte response or just a count
    
    print("\n--- Understanding Response Format ---")
    
    # Send raw bytes and check responses
    print("\nRaw byte responses:")
    for b in [0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x55, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xAA, 0xAB, 0xB0, 0xC0, 0xD0, 0xE0, 0xF0, 0xFF]:
        resp = dc.send(bytes([b]), 0.1)
        if resp:
            # Show both hex and ASCII
            hex_str = resp.hex()
            try:
                ascii_str = resp.decode('ascii')
            except:
                ascii_str = '?'
            print(f"  0x{b:02X}: {hex_str:20} '{ascii_str}'")
    
    # The key insight might be that we need a specific START sequence
    print("\n--- Start Sequence ---")
    
    # Try common I2C/SMBus start byte sequences
    start_seqs = [
        bytes([0x53]),              # 'S' = Start
        bytes([0x53, 0xAA]),        # Start + Write addr (0x55<<1)
        bytes([0x53, 0xAB]),        # Start + Read addr
        bytes([0x53, 0xAA, 0x99]),  # Start + Write + Reg
        bytes([0x73]),              # 's' lowercase
        bytes([0x73, 0xAA]),
        bytes([0x73, 0xAA, 0x99]),
    ]
    
    for seq in start_seqs:
        resp = dc.send(seq, 0.2)
        if resp:
            print(f"  {seq.hex()}: {resp.hex()} = {resp}")
    
    # Try with different terminators
    print("\n--- With Terminators ---")
    term_seqs = [
        b'SAA99RABr\r\n',           # Start, addr, reg, Restart, addr, read
        b'SAA99RABrP\r\n',          # + Stop
        b'SAA99sABrP\r\n',          # lowercase restart
        b'sAA99rABrp\r\n',          # all lowercase
    ]
    
    for seq in term_seqs:
        resp = dc.send(seq, 0.3)
        if resp:
            try:
                text = resp.decode('ascii')
                print(f"  {seq.strip()}: {text[:40]}")
            except:
                print(f"  {seq.strip()}: {resp.hex()}")
    
    # Maybe the protocol is: command character + hex bytes
    print("\n--- Command + Hex Format ---")
    cmd_hex_seqs = [
        'R AA 99',          # Read at 0xAA (0x55<<1), reg 0x99
        'W AA 99',          # Write
        'S AA',             # Start + address
        'S AA P',           # Start + address + stop
        'r55:99',           # Read format
        'R55:99',
        'R,55,99',
        'R;55;99',
    ]
    
    for cmd in cmd_hex_seqs:
        resp = dc.send(cmd + '\r\n', 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            if text:
                print(f"  '{cmd}': {text}")
    
    # Let's try the exact format from LTPowerPlay scripts
    # 0x5B,WB,0xBD,0x2B
    # This might be: address, command, register, data
    print("\n--- Exact LTPowerPlay Format ---")
    
    # Try with known working addresses from the scan
    ltpp_cmds = [
        # Format: addr,cmd,reg[,data]
        '0x55,WB,0x00,0x00',      # LTC3888: PAGE=0
        '0x55,RB,0x00',           # LTC3888: Read PAGE
        '0x14,WB,0x01,0x80',      # Vishay 0x14: OPERATION=0x80
        '0x14,RB,0x01',           # Vishay 0x14: Read OPERATION
    ]
    
    for cmd in ltpp_cmds:
        resp = dc.send(cmd + '\r\n', 0.3)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        print(f"  '{cmd}': {text if text else '(no response)'} [{resp.hex() if resp else ''}]")
    
    dc.close()
    print("\n" + "="*60)


if __name__ == "__main__":
    main()
