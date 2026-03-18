"""
LTC3888 PMBus Reader via DC1613A - WORKING VERSION
===================================================

Protocol discovery summary:
- Baud: 460800 8N1
- Init: L012C14Z (100kHz I2C), a{addr:02X}b00Z, B0000Z
- Byte read: sSAAS{reg:02X}sSABRNpZ  (lowercase 's' for repeated start!)
- Word read: w{reg:02X}Z  (built-in word read command!)
- Write byte: sSAAS{reg:02X}S{data:02X}pZ
"""
import ftd2xx as ftd
import time


class DC1613A:
    """DC1613A USB-SMBus Adapter Driver"""
    
    def __init__(self, device_addr=0x55):
        self.addr = device_addr
        self.wa = device_addr << 1       # Write address
        self.ra = (device_addr << 1) | 1 # Read address
        self.h = None
        
    def open(self):
        """Open and initialize the adapter"""
        self.h = ftd.open(0)
        self.h.resetDevice()
        time.sleep(0.3)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        
        # Initialize adapter
        self._cmd('L012C14Z')  # 100kHz I2C
        self._cmd(f'a{self.addr:02X}b00Z')  # Set device address
        self._cmd('B0000Z')    # Bus config
        
        return self.probe()
    
    def close(self):
        """Close the connection"""
        if self.h:
            self.h.close()
            self.h = None
    
    def _cmd(self, c, wait=0.12):
        """Send command and get response"""
        self.h.purge(3)
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        return self.h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    def probe(self):
        """Check if device responds"""
        self._cmd(f'a{self.addr:02X}b00Z')
        resp = self._cmd(f'sS{self.wa:02X}pZ')
        return resp == ''  # ACK = empty response
    
    def read_byte(self, reg):
        """Read single byte from register"""
        self._cmd(f'a{self.addr:02X}b00Z')
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RNpZ'
        resp = self._cmd(cmd)
        if resp and len(resp) == 2 and all(c in '0123456789ABCDEF' for c in resp):
            return int(resp, 16)
        return None
    
    def read_word(self, reg):
        """Read word (2 bytes) from register using 'w' command"""
        self._cmd(f'a{self.addr:02X}b00Z')
        resp = self._cmd(f'w{reg:02X}Z')
        if resp and len(resp) >= 4 and all(c in '0123456789ABCDEF' for c in resp[:4]):
            # PMBus word format: LSB first
            lsb = int(resp[0:2], 16)
            msb = int(resp[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_byte(self, reg, data):
        """Write single byte to register"""
        self._cmd(f'a{self.addr:02X}b00Z')
        cmd = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(cmd)
    
    def write_word(self, reg, data):
        """Write word (2 bytes) to register"""
        self._cmd(f'a{self.addr:02X}b00Z')
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        cmd = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(cmd)


def decode_linear16(raw, vout_mode):
    """Decode LINEAR16 format (VOUT)"""
    if raw is None or vout_mode is None:
        return None
    # VOUT_MODE bits[4:0] = signed exponent
    exp = vout_mode & 0x1F
    if exp & 0x10:  # Negative (2's complement)
        exp = exp - 32
    return raw * (2 ** exp)


def decode_linear11(raw):
    """Decode LINEAR11 format (current, temperature, etc.)"""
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


def main():
    dev = DC1613A(0x55)
    
    if not dev.open():
        print("ERROR: Device not responding at 0x55")
        return
    
    print("=" * 65)
    print("  LTC3888 PMBus Register Dump via DC1613A")
    print("=" * 65)
    
    # Get VOUT_MODE for voltage decoding
    vout_mode = dev.read_byte(0x20)
    exp = (vout_mode & 0x1F) - (32 if vout_mode & 0x10 else 0) if vout_mode else None
    
    # Identification
    print("\n[Identification]")
    pmbus_rev = dev.read_byte(0x98)
    print(f"  PMBUS_REVISION     : 0x{pmbus_rev:02X}" if pmbus_rev else "  PMBUS_REVISION     : error")
    
    mfr_id = dev.read_word(0xE7)
    if mfr_id:
        print(f"  MFR_SPECIAL_ID     : 0x{mfr_id:04X}  (LTC3888: 0x0124, LTC3888-1: 0x012C)")
    
    ic_id = dev.read_word(0xE6)
    if ic_id:
        print(f"  IC_DEVICE_ID       : 0x{ic_id:04X}")
    
    # Configuration
    print("\n[Configuration]")
    page = dev.read_byte(0x00)
    print(f"  PAGE               : {page}")
    
    op = dev.read_byte(0x01)
    if op is not None:
        print(f"  OPERATION          : 0x{op:02X}  (Output {'ON' if op & 0x80 else 'OFF'})")
    
    print(f"  VOUT_MODE          : 0x{vout_mode:02X}  (exponent = {exp})" if vout_mode else "  VOUT_MODE          : error")
    
    # Status
    print("\n[Status]")
    status_word = dev.read_word(0x79)
    if status_word is not None:
        print(f"  STATUS_WORD        : 0x{status_word:04X}")
        # Decode status bits
        if status_word & 0x0002: print("    - CML (Communication/Logic fault)")
        if status_word & 0x0004: print("    - TEMPERATURE fault/warning")
        if status_word & 0x0008: print("    - VIN_UV fault")
        if status_word & 0x0010: print("    - IOUT_OC fault")
        if status_word & 0x0020: print("    - VOUT_OV fault")
        if status_word & 0x0040: print("    - OFF (unit is not providing power)")
        if status_word & 0x0080: print("    - BUSY")
        if status_word & 0x0800: print("    - POWER_GOOD negated")
        if status_word & 0x1000: print("    - MFR fault")
        if status_word & 0x2000: print("    - INPUT fault")
        if status_word & 0x4000: print("    - IOUT/POUT fault")
        if status_word & 0x8000: print("    - VOUT fault")
    
    # Readback
    print("\n[Readback - Page 0]")
    
    # Read VOUT
    vout_raw = dev.read_word(0x8B)
    if vout_raw is not None:
        vout = decode_linear16(vout_raw, vout_mode)
        print(f"  READ_VOUT          : 0x{vout_raw:04X}  = {vout:.4f} V" if vout else f"  READ_VOUT          : 0x{vout_raw:04X}")
    
    # Read IOUT
    iout_raw = dev.read_word(0x8C)
    if iout_raw is not None:
        iout = decode_linear11(iout_raw)
        print(f"  READ_IOUT          : 0x{iout_raw:04X}  = {iout:.3f} A" if iout else f"  READ_IOUT          : 0x{iout_raw:04X}")
    
    # Read VIN
    vin_raw = dev.read_word(0x88)
    if vin_raw is not None:
        vin = decode_linear11(vin_raw)
        print(f"  READ_VIN           : 0x{vin_raw:04X}  = {vin:.3f} V" if vin else f"  READ_VIN           : 0x{vin_raw:04X}")
    
    # Read Temperature
    temp_raw = dev.read_word(0x8D)
    if temp_raw is not None:
        temp = decode_linear11(temp_raw)
        print(f"  READ_TEMPERATURE_1 : 0x{temp_raw:04X}  = {temp:.1f} °C" if temp else f"  READ_TEMPERATURE_1 : 0x{temp_raw:04X}")
    
    # Voltage settings
    print("\n[Voltage Settings]")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X}  = {v:.4f} V" if v else f"  VOUT_COMMAND       : 0x{vout_cmd:04X}")
    
    vout_max = dev.read_word(0x24)
    if vout_max is not None:
        v = decode_linear16(vout_max, vout_mode)
        print(f"  VOUT_MAX           : 0x{vout_max:04X}  = {v:.4f} V" if v else f"  VOUT_MAX           : 0x{vout_max:04X}")
    
    vout_ov = dev.read_word(0x40)
    if vout_ov is not None:
        v = decode_linear16(vout_ov, vout_mode)
        print(f"  VOUT_OV_FAULT      : 0x{vout_ov:04X}  = {v:.4f} V" if v else f"  VOUT_OV_FAULT      : 0x{vout_ov:04X}")
    
    vout_uv = dev.read_word(0x44)
    if vout_uv is not None:
        v = decode_linear16(vout_uv, vout_mode)
        print(f"  VOUT_UV_FAULT      : 0x{vout_uv:04X}  = {v:.4f} V" if v else f"  VOUT_UV_FAULT      : 0x{vout_uv:04X}")
    
    # Read Page 1 as well
    dev.write_byte(0x00, 0x01)  # Set PAGE = 1
    time.sleep(0.05)
    
    print("\n[Readback - Page 1]")
    
    vout_raw = dev.read_word(0x8B)
    if vout_raw is not None:
        vout = decode_linear16(vout_raw, vout_mode)
        print(f"  READ_VOUT          : 0x{vout_raw:04X}  = {vout:.4f} V" if vout else f"  READ_VOUT          : 0x{vout_raw:04X}")
    
    iout_raw = dev.read_word(0x8C)
    if iout_raw is not None:
        iout = decode_linear11(iout_raw)
        print(f"  READ_IOUT          : 0x{iout_raw:04X}  = {iout:.3f} A" if iout else f"  READ_IOUT          : 0x{iout_raw:04X}")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X}  = {v:.4f} V" if v else f"  VOUT_COMMAND       : 0x{vout_cmd:04X}")
    
    # Return to page 0
    dev.write_byte(0x00, 0x00)
    
    dev.close()
    print("\n" + "=" * 65)
    print("Done")


if __name__ == '__main__':
    main()
