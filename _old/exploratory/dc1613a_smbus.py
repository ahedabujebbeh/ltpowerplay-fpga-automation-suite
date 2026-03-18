"""
DC1613A - Confirmed Protocol: s<addr_w><reg>r<addr_r>rp
'N' = NACK (no device)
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
    
    def smbus_read_byte(self, addr7, reg):
        """
        SMBus Read Byte
        Protocol: s<addr_w><reg>r<addr_r>rp
        - s = start
        - addr_w = 7-bit address << 1 (write)
        - reg = register
        - r = restart
        - addr_r = (7-bit address << 1) | 1 (read)
        - r = read byte
        - p = stop
        """
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        cmd = f's{addr_w:02X}{reg:02X}r{addr_r:02X}rp'.lower()
        return self.send(cmd, 0.15)
    
    def smbus_write_byte(self, addr7, reg, data):
        """
        SMBus Write Byte
        Protocol: s<addr_w><reg><data>p
        """
        addr_w = addr7 << 1
        cmd = f's{addr_w:02X}{reg:02X}{data:02X}p'.lower()
        return self.send(cmd, 0.15)
    
    def smbus_probe(self, addr7):
        """
        Probe I2C address
        Protocol: s<addr_w>p
        """
        addr_w = addr7 << 1
        cmd = f's{addr_w:02X}p'.lower()
        return self.send(cmd, 0.1)


def main():
    dc = DC1613A()
    dc.connect()
    
    print("="*60)
    print("DC1613A - SMBus Protocol Confirmed!")
    print("="*60)
    print("Protocol: s<addr_w><reg>r<addr_r>rp")
    print("  s = Start")
    print("  addr_w = Write address (7-bit << 1)")
    print("  reg = Register")
    print("  r = Restart / Read")
    print("  addr_r = Read address ((7-bit << 1) | 1)")
    print("  p = Stop")
    print("  N = NACK (no device)")
    print()
    
    # Full I2C bus scan with the confirmed protocol
    print("--- I2C Bus Scan ---")
    found_devices = []
    
    for addr in range(0x08, 0x78):
        resp = dc.smbus_probe(addr)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        
        # 'N' means NACK (no device)
        # Anything else might be ACK
        if text and text != 'N':
            found_devices.append((addr, text))
            print(f"  0x{addr:02X}: ACK - {text}")
    
    if not found_devices:
        print("  No I2C devices found on the bus!")
        print()
        print("  This means either:")
        print("  1. The LTC3888 is not powered")
        print("  2. The cable is not connected properly")
        print("  3. The I2C bus has a hardware issue")
    else:
        print(f"\n  Found {len(found_devices)} device(s)")
        
        # Try to read from found devices
        print("\n--- Reading from Found Devices ---")
        for addr, _ in found_devices:
            print(f"\n  Device at 0x{addr:02X}:")
            
            # Try common PMBus registers
            regs = [
                (0x00, "PAGE"),
                (0x01, "OPERATION"),
                (0x79, "STATUS_WORD"),
                (0x99, "MFR_SPECIAL_ID"),
                (0xE5, "IC_DEVICE_ID"),
            ]
            
            for reg, name in regs:
                resp = dc.smbus_read_byte(addr, reg)
                text = resp.decode('ascii', errors='replace').strip() if resp else ''
                if text and text != 'N':
                    print(f"    {name} (0x{reg:02X}): {text}")
    
    # Let's also verify by trying specific addresses
    print("\n--- Specific Address Tests ---")
    
    test_addrs = [
        (0x14, "Vishay SiC450"),
        (0x55, "LTC3888"),
        (0x56, "LTC3888 alt"),
        (0x5B, "Generic PMBus"),
    ]
    
    for addr, name in test_addrs:
        resp = dc.smbus_probe(addr)
        text = resp.decode('ascii', errors='replace').strip() if resp else ''
        status = "ACK" if text and text != 'N' else "NACK"
        print(f"  0x{addr:02X} ({name}): {status}")
    
    dc.close()
    print("\n" + "="*60)


if __name__ == "__main__":
    main()
