"""
LTC3888 PMBus Reader - Working Implementation
Properly reads byte and word registers via DC1613A
"""
import ftd2xx as ftd
import time

class LTC3888Reader:
    def __init__(self, addr=0x55):
        self.addr = addr
        self.wa = addr << 1       # Write address 0xAA
        self.ra = (addr << 1) | 1 # Read address  0xAB
        self.h = None
        
    def open(self):
        self.h = ftd.open(0)
        self.h.resetDevice()
        time.sleep(0.5)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        
        # Initialize adapter
        self._cmd('L012C14Z')  # 100kHz I2C
        self._cmd(f'a{self.addr:02X}b00Z')  # Set device address
        self._cmd('B0000Z')    # Bus config
        
        # Verify connection
        return self.probe()
    
    def close(self):
        if self.h:
            self.h.close()
            self.h = None
    
    def _cmd(self, c, wait=0.15):
        """Send command and get response"""
        self.h.purge(3)
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        return self.h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    def probe(self):
        """Check if device responds"""
        # Make sure address is set
        self._cmd(f'a{self.addr:02X}b00Z')
        resp = self._cmd(f'sS{self.wa:02X}pZ')
        return resp == ''  # ACK = empty response
    
    def read_byte(self, reg):
        """Read single byte from register"""
        # Ensure address is set
        self._cmd(f'a{self.addr:02X}b00Z')
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RNpZ'
        resp = self._cmd(cmd)
        if resp and len(resp) == 2 and all(c in '0123456789ABCDEF' for c in resp):
            return int(resp, 16)
        return None
    
    def read_word(self, reg):
        """Read word (2 bytes, LSB first) from register"""
        # Ensure address is set
        self._cmd(f'a{self.addr:02X}b00Z')
        
        # Read 2 bytes - first with ACK (R), second with NACK (N)
        # PMBus sends LSB first
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RRNpZ'
        resp = self._cmd(cmd)
        
        # Should get 4 hex chars (2 bytes)
        if resp and len(resp) == 4 and all(c in '0123456789ABCDEF' for c in resp):
            lsb = int(resp[0:2], 16)
            msb = int(resp[2:4], 16)
            return (msb << 8) | lsb
        elif resp and len(resp) == 2:
            # Only got 1 byte
            return int(resp, 16)
        return None

    def read_block(self, reg, max_len=32):
        """Read block from register (PMBus block read format)"""
        # Ensure address is set
        self._cmd(f'a{self.addr:02X}b00Z')
        
        # First read byte count
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RNpZ'
        resp = self._cmd(cmd)
        
        if not resp or len(resp) != 2:
            return None
            
        count = int(resp, 16)
        if count == 0 or count > max_len:
            return bytes([count])  # Just return count if no data or too long
        
        # Now read count bytes
        reads = 'R' * (count - 1) + 'N'  # ACK all but last
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}R{reads}pZ'
        resp = self._cmd(cmd)
        
        if resp:
            # Parse bytes
            result = []
            for i in range(0, len(resp), 2):
                if i + 2 <= len(resp):
                    result.append(int(resp[i:i+2], 16))
            return bytes(result)
        return None


# PMBus register definitions for LTC3888
PMBUS_REGS = {
    # Control registers (byte)
    0x00: ('PAGE', 'byte'),
    0x01: ('OPERATION', 'byte'),
    0x02: ('ON_OFF_CONFIG', 'byte'),
    0x10: ('WRITE_PROTECT', 'byte'),
    
    # Status registers
    0x78: ('STATUS_BYTE', 'byte'),
    0x79: ('STATUS_WORD', 'word'),
    0x7A: ('STATUS_VOUT', 'byte'),
    0x7B: ('STATUS_IOUT', 'byte'),
    0x7C: ('STATUS_INPUT', 'byte'),
    0x7D: ('STATUS_TEMPERATURE', 'byte'),
    0x7E: ('STATUS_CML', 'byte'),
    0x80: ('STATUS_MFR_SPECIFIC', 'byte'),
    
    # Output config (typically word for voltage/current settings)
    0x20: ('VOUT_MODE', 'byte'),
    0x21: ('VOUT_COMMAND', 'word'),
    0x24: ('VOUT_MAX', 'word'),
    0x40: ('VOUT_OV_FAULT_LIMIT', 'word'),
    0x44: ('VOUT_UV_FAULT_LIMIT', 'word'),
    0x46: ('IOUT_OC_FAULT_LIMIT', 'word'),
    
    # Read-back registers (word)
    0x8B: ('READ_VOUT', 'word'),
    0x8C: ('READ_IOUT', 'word'),
    0x8D: ('READ_TEMPERATURE_1', 'word'),
    0x8E: ('READ_TEMPERATURE_2', 'word'),
    0x88: ('READ_VIN', 'word'),
    0x89: ('READ_IIN', 'word'),
    
    # Timing (word)
    0x60: ('TON_DELAY', 'word'),
    0x61: ('TON_RISE', 'word'),
    0x64: ('TOFF_DELAY', 'word'),
    
    # Identification
    0x98: ('PMBUS_REVISION', 'byte'),
    0x99: ('MFR_ID', 'block'),
    0x9A: ('MFR_MODEL', 'block'),
    0x9B: ('MFR_REVISION', 'block'),
    0xE6: ('IC_DEVICE_ID', 'word'),
    0xE7: ('MFR_SPECIAL_ID', 'word'),
    
    # Misc
    0x19: ('CAPABILITY', 'byte'),
    0x1A: ('QUERY', 'byte'),
}


def decode_vout(raw, vout_mode):
    """Decode VOUT value using VOUT_MODE exponent"""
    if raw is None or vout_mode is None:
        return None
    # VOUT_MODE format: bits[4:0] = signed exponent (2's complement for negative)
    exp = vout_mode & 0x1F
    if exp & 0x10:  # Negative exponent
        exp = exp - 32
    return raw * (2 ** exp)


def decode_linear11(raw):
    """Decode LINEAR11 format (for current, temperature, etc.)"""
    if raw is None:
        return None
    # LINEAR11: bits[15:11] = signed exponent, bits[10:0] = signed mantissa
    exp = (raw >> 11) & 0x1F
    if exp & 0x10:
        exp = exp - 32
    mantissa = raw & 0x7FF
    if mantissa & 0x400:
        mantissa = mantissa - 2048
    return mantissa * (2 ** exp)


if __name__ == '__main__':
    reader = LTC3888Reader(0x55)
    
    if not reader.open():
        print("ERROR: Device not responding at 0x55")
        exit(1)
    
    print("=" * 60)
    print("LTC3888 PMBus Register Dump")
    print("=" * 60)
    
    # Get VOUT_MODE for decoding voltage
    vout_mode = reader.read_byte(0x20)
    print(f"\nVOUT_MODE: 0x{vout_mode:02X}" if vout_mode else "VOUT_MODE: error")
    
    print("\n--- Identification ---")
    for reg in [0x98, 0xE6, 0xE7]:
        name, rtype = PMBUS_REGS.get(reg, ('?', 'byte'))
        if rtype == 'word':
            val = reader.read_word(reg)
            if val is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X} ({val})")
            else:
                print(f"  {name:20s} (0x{reg:02X}): error")
        else:
            val = reader.read_byte(reg)
            if val is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:02X} ({val})")
            else:
                print(f"  {name:20s} (0x{reg:02X}): error")
    
    print("\n--- Status ---")
    for reg in [0x78, 0x79, 0x7A, 0x7B, 0x7D, 0x7E, 0x80]:
        name, rtype = PMBUS_REGS.get(reg, ('?', 'byte'))
        if rtype == 'word':
            val = reader.read_word(reg)
            if val is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X}")
            else:
                print(f"  {name:20s} (0x{reg:02X}): error")
        else:
            val = reader.read_byte(reg)
            if val is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:02X}")
            else:
                print(f"  {name:20s} (0x{reg:02X}): error")
    
    print("\n--- Control ---")
    for reg in [0x00, 0x01, 0x02]:
        name, _ = PMBUS_REGS.get(reg, ('?', 'byte'))
        val = reader.read_byte(reg)
        if val is not None:
            print(f"  {name:20s} (0x{reg:02X}): 0x{val:02X}")
        else:
            print(f"  {name:20s} (0x{reg:02X}): error")
    
    print("\n--- Readback (Page 0) ---")
    # Make sure we're on page 0
    reader._cmd(f'sS{reader.wa:02X}S00S00pZ')  # PAGE = 0
    time.sleep(0.05)
    
    for reg in [0x8B, 0x8C, 0x88, 0x8D]:
        name, _ = PMBUS_REGS.get(reg, ('?', 'word'))
        val = reader.read_word(reg)
        if val is not None:
            decoded = None
            if reg == 0x8B:  # VOUT - use VOUT_MODE
                decoded = decode_vout(val, vout_mode)
                unit = 'V'
            elif reg in [0x8C, 0x89]:  # Current
                decoded = decode_linear11(val)
                unit = 'A'
            elif reg in [0x8D, 0x8E]:  # Temperature
                decoded = decode_linear11(val)
                unit = '°C'
            elif reg == 0x88:  # VIN
                decoded = decode_linear11(val)
                unit = 'V'
            
            if decoded is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X} = {decoded:.3f} {unit}")
            else:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X}")
        else:
            print(f"  {name:20s} (0x{reg:02X}): error")
    
    print("\n--- Voltage Settings ---")
    for reg in [0x21, 0x24, 0x40, 0x44]:
        name, _ = PMBUS_REGS.get(reg, ('?', 'word'))
        val = reader.read_word(reg)
        if val is not None:
            decoded = decode_vout(val, vout_mode)
            if decoded is not None:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X} = {decoded:.3f} V")
            else:
                print(f"  {name:20s} (0x{reg:02X}): 0x{val:04X}")
        else:
            print(f"  {name:20s} (0x{reg:02X}): error")
    
    reader.close()
    print("\n" + "=" * 60)
    print("Done")
