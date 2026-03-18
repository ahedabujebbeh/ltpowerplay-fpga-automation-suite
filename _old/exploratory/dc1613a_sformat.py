"""
DC1613A Command Format Testing
Found: 's55r99' format returns responses!
- 's55r99' = N (NACK)
- 's55w99' = 000
"""
import ftd2xx as ftd
import time


class DC1613A:
    def __init__(self):
        self.handle = None
        
    def connect(self):
        self.handle = ftd.open(0)
        self.handle.resetDevice()
        time.sleep(0.2)
        self.handle.setBitMode(0, 0)
        self.handle.setBaudRate(460800)
        self.handle.setDataCharacteristics(ftd.defines.BITS_8, ftd.defines.STOP_BITS_1, ftd.defines.PARITY_NONE)
        self.handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
        self.handle.setLatencyTimer(2)
        self.handle.setTimeouts(1000, 1000)
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.1)
        
    def close(self):
        if self.handle:
            self.handle.close()
            
    def send(self, cmd, wait=0.3):
        if isinstance(cmd, str):
            cmd = cmd.encode()
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        self.handle.write(cmd)
        time.sleep(wait)
        rx = self.handle.getQueueStatus()
        if rx > 0:
            resp = self.handle.read(rx)
            # Filter modem bytes
            filtered = bytearray()
            i = 0
            while i < len(resp):
                if i + 1 < len(resp) and resp[i] == 0x4E:
                    i += 2
                else:
                    filtered.append(resp[i])
                    i += 1
            return filtered.decode('ascii', errors='replace')
        return ''


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A 's' Command Format Test")
    print("="*60)
    
    # First scan for I2C devices
    print("\n--- Scanning I2C bus for devices ---")
    print("Format: sXX where XX = 7-bit address (hex)")
    
    # The 's' command with address likely does an I2C probe
    # Let's scan common addresses
    found_devices = []
    
    for addr in range(0x08, 0x78):  # Standard I2C address range
        cmd = f's{addr:02x}'
        resp = dc.send(cmd, 0.1)
        resp = resp.strip()
        if resp and resp != 'N':  # N = NACK (no device)
            found_devices.append((addr, resp))
            print(f"  Address 0x{addr:02X}: {resp}")
    
    if not found_devices:
        print("  No devices responded (all NACK)")
    
    # The LTC3888 should be at address 0x55
    print("\n--- Testing LTC3888 at 0x55 ---")
    
    # Try various read command formats
    read_cmds = [
        # Format variations
        ('s55', 'Basic start'),
        ('s55r', 'Start + read'),
        ('s55rB', 'Read byte'), 
        ('s55rW', 'Read word'),
        ('s55r99', 'Read register 0x99'),
        ('s55r98', 'Read register 0x98'),
        ('s55rE5', 'Read IC_DEVICE_ID (0xE5)'),
        ('s55rE6', 'Read IC_DEVICE_REV (0xE6)'),
        ('s55r79', 'Read STATUS_WORD (0x79)'),
        ('s55r7A', 'Read STATUS_VOUT (0x7A)'),
        ('s55r7B', 'Read STATUS_IOUT (0x7B)'),
        ('s55rAD', 'Read MFR_SPECIAL_ID (0xAD)'),
    ]
    
    for cmd, desc in read_cmds:
        resp = dc.send(cmd, 0.2)
        resp = resp.strip()
        print(f"  {cmd} ({desc}): '{resp}'")
    
    # Try uppercase R
    print("\n--- Testing with uppercase R ---")
    
    upper_cmds = [
        's55R99',
        's55R79',
        's55RE5',
    ]
    
    for cmd in upper_cmds:
        resp = dc.send(cmd, 0.2)
        print(f"  {cmd}: '{resp.strip()}'")
    
    # Try with 8-bit address (shifted)
    print("\n--- Testing with 8-bit address (0xAA/0xAB) ---")
    
    shifted_cmds = [
        'sAA',         # 0x55 << 1 = 0xAA (write)
        'sAB',         # 0xAA | 1 = 0xAB (read)
        'sAA99',       # Write address + reg
        'sAA99sAB',    # Write then read
        'sAA99sABr',   # Write reg, restart, read
    ]
    
    for cmd in shifted_cmds:
        resp = dc.send(cmd, 0.2)
        print(f"  {cmd}: '{resp.strip()}'")
    
    # Try bracket/special formats
    print("\n--- Testing bracket formats ---")
    
    bracket_cmds = [
        's[55]',
        's[55]r[99]',
        's(55)',
        's(55)r(99)',
    ]
    
    for cmd in bracket_cmds:
        resp = dc.send(cmd, 0.2)
        print(f"  {cmd}: '{resp.strip()}'")
    
    # Try explicit read/write commands
    print("\n--- Testing explicit read/write ---")
    
    explicit_cmds = [
        'r55:99',       # Read
        'R55:99',
        'rb55:99',      # Read byte
        'rw55:99',      # Read word
        'rb 55 99',
        'rw 55 99',
        'rb(55,99)',
        'smb r 55 99',  # SMBus read
        'smb rb 55 99',
    ]
    
    for cmd in explicit_cmds:
        resp = dc.send(cmd, 0.2)
        resp = resp.strip()
        if resp:
            print(f"  {cmd}: '{resp}'")
    
    # Try with different delimiters
    print("\n--- Testing different delimiters ---")
    
    delim_cmds = [
        's55,99',
        's55.99',
        's55/99',
        's55 99',
        's55:99',
        's55_99',
    ]
    
    for cmd in delim_cmds:
        resp = dc.send(cmd, 0.2)
        resp = resp.strip()
        if resp:
            print(f"  {cmd}: '{resp}'")
    
    # The 'N' response suggests NACK - maybe device isn't responding?
    # Let's try a different approach - raw I2C start sequence
    print("\n--- Testing raw I2C sequence ---")
    
    # 'S' might be start, 'P' might be stop
    raw_cmds = [
        'S',            # Start
        'P',            # Stop
        'SAA',          # Start + address write
        'SAAP',         # Start + address + stop
        'SAA99P',       # Start + addr + data + stop
        'SAA99RABrP',   # Full read sequence
    ]
    
    for cmd in raw_cmds:
        resp = dc.send(cmd, 0.2)
        resp = resp.strip()
        if resp:
            print(f"  {cmd}: '{resp}'")
    
    dc.close()
    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)


if __name__ == "__main__":
    main()
