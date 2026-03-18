"""
DC1613A Protocol Test - Based on common PIC SMBus adapter protocols
Discovered:
  - 'i' or 'I' returns device ID: "USBSMB,PIC,00,01,DC,DC1613,---"
  - Uses 460800 baud
  - Response includes 0x4E XX modem status bytes
"""
import ftd2xx as ftd
import time


class DC1613A:
    """Interface to Analog Devices DC1613A USB-to-SMBus adapter"""
    
    # From "USBSMB,PIC,00,01,DC,DC1613" - this is a PIC-based adapter
    # Common protocol is binary commands with specific opcodes
    
    # Typical SMBus adapter command codes
    CMD_START = 'S'      # Start condition
    CMD_STOP = 'P'       # Stop condition  
    CMD_RESTART = 'R'    # Restart
    CMD_ACK = 'A'        # ACK
    CMD_NACK = 'N'       # NACK
    CMD_WRITE = 'W'      # Write byte
    CMD_READ = 'r'       # Read byte
    
    def __init__(self):
        self.handle = None
        
    def connect(self):
        """Open connection to DC1613A"""
        self.handle = ftd.open(0)
        self.handle.resetDevice()
        time.sleep(0.2)
        
        # Configure for 460800 baud
        self.handle.setBitMode(0, 0)  # Serial mode
        self.handle.setBaudRate(460800)
        self.handle.setDataCharacteristics(
            ftd.defines.BITS_8,
            ftd.defines.STOP_BITS_1,
            ftd.defines.PARITY_NONE
        )
        self.handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
        self.handle.setLatencyTimer(2)
        self.handle.setTimeouts(1000, 1000)
        
        # Clear buffers
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.2)
        return True
        
    def close(self):
        """Close connection"""
        if self.handle:
            self.handle.close()
            self.handle = None
            
    def raw_send(self, data, wait=0.2):
        """Send raw data and return filtered response"""
        if isinstance(data, str):
            data = data.encode()
            
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        self.handle.write(data)
        time.sleep(wait)
        
        rx = self.handle.getQueueStatus()
        if rx > 0:
            response = self.handle.read(rx)
            return self._filter_response(response)
        return b''
    
    def _filter_response(self, response):
        """Filter out modem status bytes (0x4E XX)"""
        filtered = bytearray()
        i = 0
        while i < len(response):
            if i + 1 < len(response) and response[i] == 0x4E:
                i += 2
            elif i + 1 < len(response) and response[i] == 0x01:
                i += 2  # Also filter 0x01 XX
            else:
                filtered.append(response[i])
                i += 1
        return bytes(filtered)
    
    def get_info(self):
        """Get device identification"""
        resp = self.raw_send(b'i', 0.3)
        return resp.decode('ascii', errors='replace')


def test_smbus_protocol():
    """Test various SMBus protocol commands"""
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A SMBus Protocol Test")
    print("="*60)
    
    # Get info first
    info = dc.get_info()
    print(f"Device: {info.strip()}")
    
    # Test command bytes (uppercase letters typically)
    # Many PIC SMBus bridges use single-byte commands
    print("\n--- Single Byte Commands ---")
    
    # From typical SMBus adapter protocols:
    # S = Start
    # P = Stop (stoP)
    # R = Restart
    # W/w = Write
    # r = Read
    # A = ACK
    # N = NACK
    
    byte_cmds = [
        (b'S', "Start"),
        (b'P', "Stop"),
        (b'R', "Restart"),
        (b'A', "ACK"),
        (b'N', "NACK"),
        (b'E', "Exit/End"),
        (b'C', "Clear"),
        (b'X', "Reset"),
        (b'G', "Get"),
        (b'M', "Mode"),
        (b'F', "Freq"),
        (b'H', "High speed"),
        (b'L', "Low speed"),
        (b'Q', "Query"),
        (b'B', "Bus"),
        (b'D', "Data"),
        (b'Z', "Zero"),
        (b'T', "Test"),
    ]
    
    for cmd, desc in byte_cmds:
        resp = dc.raw_send(cmd, 0.15)
        if resp and len(resp) > 0:
            # Show response
            if all(32 <= b < 127 for b in resp):
                print(f"  {cmd.decode()} ({desc}): {resp.decode()}")
            else:
                print(f"  {cmd.decode()} ({desc}): hex={resp.hex()}")
    
    # Now try SMBus read sequence
    print("\n--- SMBus Read Test (Address 0x55, Register 0x99) ---")
    
    # Address 0x55:
    # Write address = 0x55 << 1 = 0xAA
    # Read address = (0x55 << 1) | 1 = 0xAB
    
    # Common sequence for SMBus read:
    # Start, Addr+W, Command, Restart, Addr+R, Read, NACK, Stop
    
    # Try different command sequences
    sequences = [
        # Format: (bytes, description)
        (b'S\xAA\x99R\xABrNP', "Start-AddrW-Cmd-Restart-AddrR-Read-NACK-Stop"),
        (b'SAARNANP', "Try with ASCII"),
        (b'S\xAA', "Start + Write Address"),
        (b'SP', "Start-Stop"),
    ]
    
    for seq, desc in sequences:
        resp = dc.raw_send(seq, 0.3)
        print(f"  {desc}:")
        print(f"    Sent: {seq.hex()}")
        if resp:
            print(f"    Response: {resp.hex()} = {resp}")
        else:
            print(f"    No response")
    
    # Try different hex byte values as commands
    print("\n--- Scanning For Binary Commands ---")
    
    # Scan some binary command bytes
    results = []
    for byte_val in range(0, 256, 16):  # Sample every 16th byte
        resp = dc.raw_send(bytes([byte_val]), 0.1)
        if resp and len(resp) > 0:
            results.append((byte_val, resp))
    
    for val, resp in results:
        if all(32 <= b < 127 for b in resp):
            print(f"  0x{val:02X}: {resp.decode()[:40]}")
        else:
            print(f"  0x{val:02X}: {resp.hex()[:40]}")
    
    # Try sequence with brackets/special chars (some adapters use these)
    print("\n--- Alternative Command Formats ---")
    
    alt_cmds = [
        '[55]',         # Bracketed address
        '(55)',         # Parentheses
        '<55>',         # Angle brackets
        '@55',          # @ prefix
        '#55',          # # prefix
        '!55',          # ! prefix
        ':55',          # Colon
        '/55',          # Slash
        '55,99',        # Comma separated
        '55;99',        # Semicolon separated
        '0x55',         # Hex prefix
        '$55',          # Dollar hex
        'x55',          # x prefix
        'U55',          # U prefix
        'u55',          # u prefix
    ]
    
    for cmd in alt_cmds:
        resp = dc.raw_send(cmd.encode(), 0.15)
        if resp and len(resp) > 1:
            try:
                text = resp.decode('ascii', errors='replace')
                print(f"  '{cmd}': {text[:40]}")
            except:
                print(f"  '{cmd}': {resp.hex()[:40]}")
    
    dc.close()
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)


if __name__ == "__main__":
    test_smbus_protocol()
