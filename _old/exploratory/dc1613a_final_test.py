"""
DC1613A SMBus Read - Final Attempt
Based on analysis:
- 'i' returns device ID
- 'N' = NACK (no device at address)
- Commands like 'sXX' seem to do something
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
    print("DC1613A - LTC3888 Communication Test")
    print("="*60)
    
    # Get ID
    resp = dc.send(b'i')
    print(f"Device: {resp.decode('ascii', errors='replace').strip()[:50]}")
    
    # Based on "USBSMB,PIC" this is likely using a simple binary protocol
    # Let me try the exact protocol used by PIC-based SMBus adapters
    
    print("\n--- Testing PIC SMBus Protocol ---")
    
    # PIC SMBus adapters often use this format:
    # <cmd><addr7><reg>[<data>...]
    # Where cmd might be:
    # 0x01 or 'R' = Read byte
    # 0x02 or 'W' = Write byte
    # 0x03 = Read word
    # 0x04 = Write word
    # etc.
    
    # Try ASCII command with hex address
    print("\nTrying 'R55 99' format (Read byte from 0x55, register 0x99):")
    test_cmds = [
        'R55 99',
        'R 55 99',
        'r55 99',
        'r 55 99',
        'R5599',
        'r5599',
        'RB55 99',   # Read Byte
        'RW55 99',   # Read Word
        'rb55 99',
        'rw55 99',
    ]
    for cmd in test_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            print(f"  '{cmd}': {resp} ({resp.hex()})")
    
    # Try lowercase with different separators
    print("\nTrying lowercase with separators:")
    test_cmds = [
        'read 55 99',
        'smb_read 55 99',
        'get 55 99',
        'rb 0x55 0x99',
        'r(55,99)',
        'r[55][99]',
    ]
    for cmd in test_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            print(f"  '{cmd}': {resp} ({resp.hex()})")
    
    # Try binary protocol with specific opcodes
    print("\nTrying binary protocol:")
    # Format might be: <cmd><addr><len><reg>
    binary_tests = [
        bytes([0x01, 0x55, 0x01, 0x99]),  # Read 1 byte from 0x55 reg 0x99
        bytes([0x02, 0x55, 0x01, 0x99]),  # 
        bytes([0x10, 0x55, 0x99]),         # Read
        bytes([0x11, 0x55, 0x99]),
        bytes([0x20, 0x55, 0x99]),
        bytes([0x52, 0x55, 0x99]),         # 'R' + addr + reg
        bytes([0x72, 0x55, 0x99]),         # 'r' + addr + reg
    ]
    
    for cmd in binary_tests:
        resp = dc.send(cmd, 0.2)
        if resp:
            print(f"  {cmd.hex()}: {resp} ({resp.hex()})")
    
    # Check if the device needs to be put in a specific mode first
    print("\n--- Mode Commands ---")
    mode_cmds = [
        'mode 1',
        'mode smbus',
        'smbus',
        'i2c',
        'enable',
        'init',
        'start',
        'bus 1',
    ]
    for cmd in mode_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace')
            if text.strip():
                print(f"  '{cmd}': {text[:40]}")
    
    # After mode change, try reading again
    print("\n--- Retry reads after mode commands ---")
    
    # First try to set mode
    dc.send('smbus', 0.2)
    time.sleep(0.1)
    
    # Then try reading
    resp = dc.send('r 55 99', 0.2)
    print(f"  'r 55 99' after 'smbus': {resp}")
    
    resp = dc.send('R5599', 0.2)
    print(f"  'R5599' after 'smbus': {resp}")
    
    # Try the documented LTPowerPlay format
    # Looking at the response "A1" we got earlier - maybe that's ACK + 1 byte
    print("\n--- Testing LTPowerPlay-style format ---")
    
    # The 's' prefix might mean "start transaction"
    # Try: s<addr><r/w><reg>
    test_cmds = [
        's55r99',      # Start addr 55, read, reg 99
        's55r 99',
        's 55 r 99',
        'sAA w 99 rAB r',  # Start write, reg, restart read
        'sAAw99rABr',
    ]
    for cmd in test_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            print(f"  '{cmd}': {resp} ({resp.hex()})")
    
    dc.close()
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)
    print("\nNote: 'N' response indicates NACK (no device at address)")
    print("Make sure the LTC3888 is powered and connected to J45")


if __name__ == "__main__":
    main()
