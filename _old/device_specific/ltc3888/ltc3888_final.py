"""
LTC3888 PMBus Reader via DC1613A - FINAL WORKING VERSION
=========================================================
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
        time.sleep(0.5)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        
        # Initialize adapter
        self._cmd('L012C14Z', wait=0.1)  # 100kHz I2C
        self._cmd(f'a{self.addr:02X}b00Z', wait=0.1)  # Set device address
        self._cmd('B0000Z', wait=0.1)    # Bus config
        
        return self.probe()
    
    def close(self):
        """Close the connection"""
        if self.h:
            self.h.close()
            self.h = None
    
    def _cmd(self, c, wait=0.15):
        """Send command and get response"""
        self.h.purge(3)
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        resp = self.h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
        # Check for RESET error
        if 'RESET' in resp:
            # Re-init
            time.sleep(0.2)
            self._cmd('L012C14Z', wait=0.1)
            self._cmd(f'a{self.addr:02X}b00Z', wait=0.1)
            self._cmd('B0000Z', wait=0.1)
            return ''
        return resp
    
    def _ensure_addr(self):
        """Ensure device address is set"""
        self._cmd(f'a{self.addr:02X}b00Z', wait=0.05)
    
    def probe(self):
        """Check if device responds"""
        self._ensure_addr()
        resp = self._cmd(f'sS{self.wa:02X}pZ')
        return resp == ''  # ACK = empty response
    
    def read_byte(self, reg):
        """Read single byte from register"""
        self._ensure_addr()
        cmd = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RNpZ'
        resp = self._cmd(cmd)
        if resp and len(resp) == 2 and all(c in '0123456789ABCDEF' for c in resp):
            return int(resp, 16)
        return None
    
    def read_word(self, reg):
        """Read word (2 bytes) from register using 'w' command"""
        self._ensure_addr()
        resp = self._cmd(f'w{reg:02X}Z')
        if resp and len(resp) >= 4 and all(c in '0123456789ABCDEF' for c in resp[:4]):
            # PMBus word format: LSB first
            lsb = int(resp[0:2], 16)
            msb = int(resp[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_byte(self, reg, data):
        """Write single byte to register"""
        self._ensure_addr()
        cmd = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(cmd)
    
    def write_word(self, reg, data):
        """Write word (2 bytes) to register"""
        self._ensure_addr()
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
        print("Try power cycling the board.")
        return
    
    print("=" * 65)
    print("  LTC3888 PMBus Register Dump via DC1613A")
    print("=" * 65)
    
    # Get VOUT_MODE for voltage decoding
    vout_mode = dev.read_byte(0x20)
    if vout_mode is None:
        print("ERROR: Cannot read VOUT_MODE. Device may need power cycle.")
        dev.close()
        return
        
    exp = (vout_mode & 0x1F) - (32 if vout_mode & 0x10 else 0)
    
    # Identification
    print("\n[Identification]")
    pmbus_rev = dev.read_byte(0x98)
    print(f"  PMBUS_REVISION     : 0x{pmbus_rev:02X}" if pmbus_rev else "  PMBUS_REVISION     : error")
    
    # Configuration
    print("\n[Configuration]")
    page = dev.read_byte(0x00)
    print(f"  PAGE               : {page}" if page is not None else "  PAGE               : error")
    
    op = dev.read_byte(0x01)
    if op is not None:
        print(f"  OPERATION          : 0x{op:02X}  (Output {'ON' if op & 0x80 else 'OFF'})")
    
    print(f"  VOUT_MODE          : 0x{vout_mode:02X}  (exponent = {exp})")
    
    cap = dev.read_byte(0x19)
    if cap is not None:
        print(f"  CAPABILITY         : 0x{cap:02X}")
    
    # Status
    print("\n[Status]")
    status_word = dev.read_word(0x79)
    if status_word is not None:
        print(f"  STATUS_WORD        : 0x{status_word:04X}")
        if status_word == 0:
            print("    (all clear)")
        else:
            if status_word & 0x0002: print("    - CML fault")
            if status_word & 0x0004: print("    - TEMPERATURE fault/warning")
            if status_word & 0x0008: print("    - VIN_UV fault")
            if status_word & 0x0010: print("    - IOUT_OC fault")
            if status_word & 0x0020: print("    - VOUT_OV fault")
            if status_word & 0x0040: print("    - OFF (not providing power)")
            if status_word & 0x0800: print("    - POWER_GOOD# negated")
    else:
        print("  STATUS_WORD        : error")
    
    # Readback - ensure page 0
    dev.write_byte(0x00, 0x00)
    time.sleep(0.03)
    
    print("\n[Readback - Page 0]")
    
    vout_raw = dev.read_word(0x8B)
    if vout_raw is not None:
        vout = decode_linear16(vout_raw, vout_mode)
        print(f"  READ_VOUT          : 0x{vout_raw:04X}  = {vout:.4f} V")
    else:
        print("  READ_VOUT          : error")
    
    iout_raw = dev.read_word(0x8C)
    if iout_raw is not None:
        iout = decode_linear11(iout_raw)
        print(f"  READ_IOUT          : 0x{iout_raw:04X}  = {iout:.3f} A" if iout else f"  READ_IOUT          : 0x{iout_raw:04X}")
    else:
        print("  READ_IOUT          : error")
    
    vin_raw = dev.read_word(0x88)
    if vin_raw is not None:
        vin = decode_linear11(vin_raw)
        print(f"  READ_VIN           : 0x{vin_raw:04X}  = {vin:.3f} V" if vin else f"  READ_VIN           : 0x{vin_raw:04X}")
    else:
        print("  READ_VIN          : error")
    
    temp_raw = dev.read_word(0x8D)
    if temp_raw is not None:
        temp = decode_linear11(temp_raw)
        print(f"  READ_TEMPERATURE_1 : 0x{temp_raw:04X}  = {temp:.1f} °C" if temp else f"  READ_TEMPERATURE_1 : 0x{temp_raw:04X}")
    else:
        print("  READ_TEMPERATURE_1 : error")
    
    # Voltage settings
    print("\n[Voltage Settings - Page 0]")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X}  = {v:.4f} V")
    
    vout_max = dev.read_word(0x24)
    if vout_max is not None:
        v = decode_linear16(vout_max, vout_mode)
        print(f"  VOUT_MAX           : 0x{vout_max:04X}  = {v:.4f} V")
    
    vout_ov = dev.read_word(0x40)
    if vout_ov is not None:
        v = decode_linear16(vout_ov, vout_mode)
        print(f"  VOUT_OV_FAULT      : 0x{vout_ov:04X}  = {v:.4f} V")
    
    # Page 1
    dev.write_byte(0x00, 0x01)
    time.sleep(0.03)
    
    print("\n[Readback - Page 1]")
    
    vout_raw = dev.read_word(0x8B)
    if vout_raw is not None:
        vout = decode_linear16(vout_raw, vout_mode)
        print(f"  READ_VOUT          : 0x{vout_raw:04X}  = {vout:.4f} V")
    
    iout_raw = dev.read_word(0x8C)
    if iout_raw is not None:
        iout = decode_linear11(iout_raw)
        print(f"  READ_IOUT          : 0x{iout_raw:04X}  = {iout:.3f} A" if iout else f"  READ_IOUT          : 0x{iout_raw:04X}")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X}  = {v:.4f} V")
    
    # Return to page 0
    dev.write_byte(0x00, 0x00)
    
    dev.close()
    print("\n" + "=" * 65)
    print("Done")


if __name__ == '__main__':
    main()
