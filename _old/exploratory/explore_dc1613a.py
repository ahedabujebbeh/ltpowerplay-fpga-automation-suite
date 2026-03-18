"""
DC1613A Deep Command Exploration
Found: "USBSMB,PIC,00,01,DC,DC1613" identification string
"""
import ftd2xx as ftd
import time


class DC1613A:
    """Interface to Analog Devices DC1613A USB-to-SMBus adapter"""
    
    def __init__(self):
        self.handle = None
        
    def connect(self):
        """Open connection to DC1613A"""
        self.handle = ftd.open(0)
        self.handle.resetDevice()
        time.sleep(0.1)
        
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
        time.sleep(0.1)
        
    def close(self):
        """Close connection"""
        if self.handle:
            self.handle.close()
            self.handle = None
            
    def send(self, data, wait=0.2):
        """Send data and receive response"""
        if isinstance(data, str):
            data = data.encode()
            
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        self.handle.write(data)
        time.sleep(wait)
        
        rx = self.handle.getQueueStatus()
        if rx > 0:
            response = self.handle.read(rx)
            # Filter modem status bytes (0x4E XX)
            filtered = bytearray()
            i = 0
            while i < len(response):
                if i + 1 < len(response) and response[i] == 0x4E:
                    i += 2
                else:
                    filtered.append(response[i])
                    i += 1
            return filtered
        return b''
    
    def send_text(self, cmd, wait=0.3):
        """Send text command with newline"""
        if not cmd.endswith('\r\n'):
            cmd = cmd + '\r\n'
        resp = self.send(cmd, wait)
        try:
            return resp.decode('ascii', errors='replace')
        except:
            return resp.hex()


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A USB-SMBus Adapter - Command Exploration")
    print("="*60)
    
    # Get device info first
    print("\n>>> Getting device info...")
    
    # The i2c r command gave device info - try variations
    info_commands = [
        'i',           # Just i
        'i2c',         # i2c
        'ver',         # version
        'V',           # V
        '?',           # help
        'h',           # help
        'id',          # id
        'I',           # I
        '#',           # possible ident
        '*',           # possible ident
    ]
    
    for cmd in info_commands:
        resp = dc.send_text(cmd)
        resp = resp.strip()
        if resp and len(resp) > 1:
            print(f"  '{cmd}' -> {resp[:100]}")
    
    # Now try SMBus specific commands
    print("\n" + "="*60)
    print("SMBus Read Commands - LTC3888 at 0x55")
    print("="*60)
    
    # The LTC3888 uses PMBus protocol
    # Common PMBus registers:
    #   0x99 = MFR_SPECIAL_ID (should return device ID)
    #   0xE5 = IC_DEVICE_ID
    #   0xE6 = IC_DEVICE_REV
    #   0xAD = MFR_IOUT_MAX
    
    # Try different command formats
    read_formats = [
        # Various read command syntaxes
        ('s 55', 'Start 55'),
        ('S 55', 'Start 55'),
        ('A 55', 'Address'),
        ('a55', 'Addr'),
        ('55', 'Just addr'),
        ('r55', 'r+addr'),
        ('R55', 'R+addr'),
        ('sAB', 'Start AB (55 write)'),
        ('sAA', 'Start AA (55 read)'),  # 0x55 << 1 = 0xAA for read
        ('sAB 99', 'Write 55 reg 99'),
        ('sAB 99 sAA', 'Write then read'),
    ]
    
    for cmd, desc in read_formats:
        resp = dc.send_text(cmd, 0.3)
        resp = resp.strip()
        if resp:
            print(f"  '{cmd}' ({desc}) -> {resp[:80]}")
    
    print("\n" + "="*60)
    print("Trying Binary SMBus Protocol")
    print("="*60)
    
    # Some USB-SMBus adapters use binary protocol
    # Start byte, command, addr, data...
    
    binary_cmds = [
        bytes([0x01]),           # Command 1
        bytes([0x02]),           # Command 2
        bytes([0x00, 0x55]),     # Possible address
        bytes([0x01, 0xAB]),     # Start + addr (write)
        bytes([0x01, 0xAA]),     # Start + addr (read) 
        bytes([0x01, 0xAB, 0x99]),  # Write addr + reg
        bytes([0xFE]),           # Reset command
        bytes([0x20, 0x55]),     # Read from 0x55
    ]
    
    for cmd in binary_cmds:
        resp = dc.send(cmd, 0.2)
        if resp:
            # Check if ASCII or binary response
            try:
                text = resp.decode('ascii')
                if text.isprintable():
                    print(f"  {cmd.hex()} -> ASCII: {text[:50]}")
                else:
                    print(f"  {cmd.hex()} -> {resp.hex()[:50]}")
            except:
                print(f"  {cmd.hex()} -> {resp.hex()[:50]}")
    
    print("\n" + "="*60)
    print("Searching for Command Syntax...")  
    print("="*60)
    
    # Single char commands
    single_chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*()_+-='
    
    print("\nSingle character commands with response:")
    for c in single_chars:
        resp = dc.send_text(c, 0.15)
        resp = resp.strip()
        if resp and len(resp) > 1 and resp != c:
            print(f"  '{c}' -> {resp[:60]}")
    
    dc.close()
    print("\n" + "="*60)
    print("EXPLORATION COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()
