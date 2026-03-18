"""
LTC3888 PMBus Reader via DC1613A - FINAL WORKING VERSION
=========================================================

Protocol Summary (discovered via Wireshark analysis):
- Baud: 460800 8N1
- Init: L012C14Z (100kHz I2C), a{addr:02X}b00Z, B0000Z
- Byte read: sSAAS{reg:02X}sSABQZ  (Q = read byte with NACK)
- Word read: w{reg:02X}Z  (built-in PMBus word read!)
- Write byte: sSAAS{reg:02X}S{data:02X}pZ

Commands:
- s = I2C start
- S{XX} = send byte 0xXX
- p = I2C stop
- Q = read single byte with NACK (for byte registers)
- w{XX}Z = PMBus word read of register 0xXX
- Z = execute command
"""
import ftd2xx as ftd
import time


class DC1613A:
    """DC1613A USB-SMBus Adapter Driver for LTC3888"""
    
    def __init__(self, device_addr=0x55):
        self.addr = device_addr
        self.wa = device_addr << 1       # Write address (0xAA for 0x55)
        self.ra = (device_addr << 1) | 1 # Read address (0xAB for 0x55)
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
        self._cmd('L012C14Z')  # 100kHz I2C
        self._cmd(f'a{self.addr:02X}b00Z')  # Set device address
        self._cmd('B0000Z')    # Bus config
        
        return self.probe()
    
    def close(self):
        if self.h:
            self.h.close()
            self.h = None
    
    def _cmd(self, c, wait=0.12):
        """Send command and get response"""
        self.h.purge(3)
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        resp = self.h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
        return resp
    
    def _ensure_addr(self):
        """Ensure device address is set"""
        self._cmd(f'a{self.addr:02X}b00Z', wait=0.03)
    
    def probe(self):
        """Check if device responds with ACK"""
        self._ensure_addr()
        resp = self._cmd(f'sS{self.wa:02X}pZ')
        return resp == ''  # ACK = empty response
    
    def read_byte(self, reg):
        """Read single byte from register using Q command"""
        self._ensure_addr()
        resp = self._cmd(f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}QZ')
        if resp and len(resp) == 2 and all(c in '0123456789ABCDEF' for c in resp):
            return int(resp, 16)
        return None
    
    def read_word(self, reg):
        """Read word (2 bytes) from register using w command"""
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
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ')
    
    def write_word(self, reg, data):
        """Write word (2 bytes) to register (LSB first)"""
        self._ensure_addr()
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ')


def decode_linear16(raw, vout_mode):
    """Decode LINEAR16 format (used for VOUT)"""
    if raw is None or vout_mode is None:
        return None
    exp = vout_mode & 0x1F
    if exp & 0x10:  # Negative exponent (2's complement)
        exp = exp - 32
    return raw * (2 ** exp)


def decode_linear11(raw):
    """Decode LINEAR11 format (used for current, temperature, VIN)"""
    if raw is None:
        return None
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
        print("Check connections and try power cycling the board.")
        return
    
    print("=" * 65)
    print("  LTC3888 PMBus Register Dump")
    print("=" * 65)
    
    # Get VOUT_MODE for voltage decoding
    vout_mode = dev.read_byte(0x20)
    if vout_mode is None:
        print("WARNING: Could not read VOUT_MODE, using default 0x14")
        vout_mode = 0x14
    
    exp = (vout_mode & 0x1F) - (32 if vout_mode & 0x10 else 0)
    
    # --- Identification ---
    print("\n[Identification]")
    pmbus_rev = dev.read_byte(0x98)
    print(f"  PMBUS_REVISION     : 0x{pmbus_rev:02X}" if pmbus_rev else "  PMBUS_REVISION     : error")
    
    mfr_id = dev.read_word(0xE7)
    if mfr_id is not None:
        print(f"  MFR_SPECIAL_ID     : 0x{mfr_id:04X}")
    
    # --- Configuration ---
    print("\n[Configuration]")
    page = dev.read_byte(0x00)
    print(f"  PAGE               : {page}" if page is not None else "  PAGE               : error")
    
    op = dev.read_byte(0x01)
    if op is not None:
        status = "ON" if op & 0x80 else "OFF"
        margin = (op >> 4) & 0x03
        margin_str = {0: "None", 1: "Low", 2: "High", 3: "Low"}.get(margin, "?")
        print(f"  OPERATION          : 0x{op:02X} (Output {status}, Margin {margin_str})")
    
    print(f"  VOUT_MODE          : 0x{vout_mode:02X} (exponent = {exp})")
    
    # --- Status ---
    print("\n[Status]")
    status_word = dev.read_word(0x79)
    if status_word is not None:
        print(f"  STATUS_WORD        : 0x{status_word:04X}")
        if status_word == 0:
            print("    (All clear - no faults)")
        else:
            if status_word & 0x0002: print("    - CML (Communication/Logic fault)")
            if status_word & 0x0004: print("    - TEMPERATURE fault/warning")  
            if status_word & 0x0008: print("    - VIN_UV fault")
            if status_word & 0x0010: print("    - IOUT_OC fault")
            if status_word & 0x0020: print("    - VOUT_OV fault")
            if status_word & 0x0040: print("    - OFF (unit not providing power)")
            if status_word & 0x0800: print("    - POWER_GOOD# negated")
    
    # --- Readback Page 0 ---
    dev.write_byte(0x00, 0x00)  # Ensure page 0
    time.sleep(0.02)
    
    print("\n[Readback - Channel 0]")
    
    vout = dev.read_word(0x8B)
    if vout is not None:
        v = decode_linear16(vout, vout_mode)
        print(f"  READ_VOUT          : 0x{vout:04X} = {v:.4f} V")
    
    iout = dev.read_word(0x8C)
    if iout is not None:
        i = decode_linear11(iout)
        print(f"  READ_IOUT          : 0x{iout:04X} = {i:.3f} A")
    
    vin = dev.read_word(0x88)
    if vin is not None:
        v = decode_linear11(vin)
        print(f"  READ_VIN           : 0x{vin:04X} = {v:.2f} V")
    
    temp = dev.read_word(0x8D)
    if temp is not None:
        t = decode_linear11(temp)
        print(f"  READ_TEMPERATURE_1 : 0x{temp:04X} = {t:.1f} °C")
    
    # --- Voltage Settings Page 0 ---
    print("\n[Voltage Settings - Channel 0]")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X} = {v:.4f} V")
    
    vout_max = dev.read_word(0x24)
    if vout_max is not None:
        v = decode_linear16(vout_max, vout_mode)
        print(f"  VOUT_MAX           : 0x{vout_max:04X} = {v:.4f} V")
    
    vout_ov = dev.read_word(0x40)
    if vout_ov is not None:
        v = decode_linear16(vout_ov, vout_mode)
        print(f"  VOUT_OV_FAULT_LIMIT: 0x{vout_ov:04X} = {v:.4f} V")
    
    vout_uv = dev.read_word(0x44)
    if vout_uv is not None:
        v = decode_linear16(vout_uv, vout_mode)
        print(f"  VOUT_UV_FAULT_LIMIT: 0x{vout_uv:04X} = {v:.4f} V")
    
    # --- Readback Page 1 ---
    dev.write_byte(0x00, 0x01)  # Switch to page 1
    time.sleep(0.02)
    
    print("\n[Readback - Channel 1]")
    
    vout = dev.read_word(0x8B)
    if vout is not None:
        v = decode_linear16(vout, vout_mode)
        print(f"  READ_VOUT          : 0x{vout:04X} = {v:.4f} V")
    
    iout = dev.read_word(0x8C)
    if iout is not None:
        i = decode_linear11(iout)
        print(f"  READ_IOUT          : 0x{iout:04X} = {i:.3f} A")
    
    vout_cmd = dev.read_word(0x21)
    if vout_cmd is not None:
        v = decode_linear16(vout_cmd, vout_mode)
        print(f"  VOUT_COMMAND       : 0x{vout_cmd:04X} = {v:.4f} V")
    
    # Return to page 0
    dev.write_byte(0x00, 0x00)
    
    dev.close()
    print("\n" + "=" * 65)
    print("Done!")


if __name__ == '__main__':
    main()
