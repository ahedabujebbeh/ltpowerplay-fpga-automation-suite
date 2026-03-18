"""
DC1613A - Testing LTPowerPlay Script Format
Format: <addr>,<cmd>,<reg>[,<data>]
Commands: WB=WriteByte, RB=ReadByte, WW=WriteWord, RW=ReadWord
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


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A - LTPowerPlay Script Format Test")
    print("="*60)
    
    # Get ID
    resp = dc.send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()[:50]}")
    
    # Test LTPowerPlay script format
    print("\n--- LTPowerPlay Script Format ---")
    print("Format: <addr>,<cmd>,<reg>[,<data>]")
    print("Testing with LTC3888 at 0x55\n")
    
    # Try various formats
    test_cmds = [
        # LTPowerPlay format (from script file)
        '0x55,RB,0x99',           # Read Byte, reg 0x99 (MFR_SPECIAL_ID)
        '0x55,RB,0x99,',          # With trailing comma
        '0x55,RW,0x99',           # Read Word
        '0x55,RW,0x99,',
        '0x55,R,0x99',            # Just R
        '0x55,r,0x99',            # lowercase
        
        # Without 0x prefix
        '55,RB,99',
        '55,RW,99',
        '55,R,99',
        
        # Different separators
        '0x55 RB 0x99',           # Space
        '0x55;RB;0x99',           # Semicolon
        '0x55:RB:0x99',           # Colon
        
        # Lowercase
        '0x55,rb,0x99',
        '0x55,rw,0x99',
        
        # PMBus registers to try
        '0x55,RB,0x79',           # STATUS_WORD
        '0x55,RW,0x79',           # STATUS_WORD as word
        '0x55,RB,0x00',           # PAGE
        '0x55,RB,0x01',           # OPERATION
        '0x55,RB,0x88',           # READ_VIN
        '0x55,RB,0x8B',           # READ_VOUT
        '0x55,RW,0xE5',           # IC_DEVICE_ID
    ]
    
    for cmd in test_cmds:
        resp = dc.send(cmd + '\r\n', 0.3)  # Add newline
        if resp:
            try:
                text = resp.decode('ascii', errors='replace')
                text = text.strip()
                if text and len(text) < 50:
                    print(f"  '{cmd}' -> {text}")
            except:
                print(f"  '{cmd}' -> {resp.hex()}")
    
    # Try write command format too
    print("\n--- Write Command Format ---")
    write_cmds = [
        '0x55,WB,0x00,0x00',      # Write PAGE = 0
        '55,WB,00,00',
    ]
    
    for cmd in write_cmds:
        resp = dc.send(cmd + '\r\n', 0.3)
        if resp:
            text = resp.decode('ascii', errors='replace').strip()
            print(f"  '{cmd}' -> {text if text else '(no response)'}")
    
    # Try binary representation of the command
    print("\n--- Binary Command Format ---")
    
    # The cable might use binary SMBus packets
    # Format: <start><addr_w><reg><restart><addr_r><read_count>
    
    # Address 0x55:
    # Write address = 0x55 << 1 = 0xAA
    # Read address = (0x55 << 1) | 1 = 0xAB
    
    binary_cmds = [
        # Try framed binary
        bytes([0x02, 0x55, 0x99]),           # Length-prefixed?
        bytes([0x03, 0x55, 0x99, 0x01]),     # With read length
        bytes([0x55, 0x99, 0x01]),           # Addr, reg, count
        bytes([0xAA, 0x99, 0xAB]),           # 8-bit addr write, reg, read
    ]
    
    for cmd in binary_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            print(f"  {cmd.hex()} -> {resp.hex()} = {resp}")
    
    dc.close()
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)


if __name__ == "__main__":
    main()
