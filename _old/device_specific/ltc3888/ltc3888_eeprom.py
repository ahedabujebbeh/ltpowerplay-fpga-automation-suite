"""
LTC3888 EEPROM Writer - Store configuration to EEPROM
Address: 0x55 (write=0xAA, read=0xAB)
"""
import ftd2xx as ftd
import time

class DC1613A:
    def __init__(self, addr=0x55):
        self.addr = addr
        self.wa = addr << 1        # 0xAA
        self.ra = (addr << 1) | 1  # 0xAB
        self.h = None
        
    def open(self):
        self.h = ftd.open(0)
        self.h.resetDevice()
        time.sleep(0.3)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        
        # Initialize DC1613A
        self._cmd('L012C14Z')  # 100kHz I2C
        self._cmd(f'a{self.addr:02X}b00Z')  # Set address
        self._cmd('B0000Z')    # Bus config
        print(f"DC1613A opened, target address 0x{self.addr:02X}")
        return True
        
    def close(self):
        if self.h:
            self.h.close()
            
    def _cmd(self, c, wait=0.15):
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_byte(self, reg):
        """Read single byte using Q command"""
        c = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}QZ'
        r = self._cmd(c)
        if len(r) == 2:
            return int(r, 16)
        return None
    
    def read_word(self, reg):
        """Read word using w command (PMBus word read)"""
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_byte(self, reg, data):
        """Write single byte"""
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        r = self._cmd(c)
        return r
    
    def write_word(self, reg, data):
        """Write word (LSB first per PMBus)"""
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        r = self._cmd(c)
        return r
    
    def send_command(self, cmd):
        """Send command byte only (no data) - for commands like STORE_USER_ALL"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        r = self._cmd(c, wait=0.5)  # Longer wait for EEPROM operations
        return r
    
    def set_page(self, page):
        """Set PAGE register (0x00) for channel selection"""
        return self.write_byte(0x00, page)


# PMBus Commands
PAGE = 0x00
OPERATION = 0x01
VOUT_COMMAND = 0x21
VOUT_MAX = 0x24
VOUT_MARGIN_HIGH = 0x25
VOUT_MARGIN_LOW = 0x26
STORE_USER_ALL = 0x15
RESTORE_USER_ALL = 0x16
CLEAR_FAULTS = 0x03
MFR_EEPROM_STATUS = 0xF1  # LTC specific


def voltage_to_linear16(voltage, exponent=-12):
    """Convert voltage to LINEAR16 format"""
    mantissa = int(voltage * (2 ** (-exponent)))
    return mantissa & 0xFFFF


def linear16_to_voltage(raw, exponent=-12):
    """Convert LINEAR16 to voltage"""
    return raw * (2 ** exponent)


def main():
    dev = DC1613A(0x55)
    
    if not dev.open():
        print("Failed to open device")
        return
    
    try:
        print("\n" + "="*65)
        print("  LTC3888 EEPROM Configuration Writer")
        print("="*65)
        
        # Clear any faults first
        print("\n[1] Clearing faults...")
        dev.send_command(CLEAR_FAULTS)
        time.sleep(0.1)
        
        # Read current settings
        print("\n[2] Current Settings:")
        
        # Channel 0
        dev.set_page(0)
        vout_cmd_0 = dev.read_word(VOUT_COMMAND)
        vout_max_0 = dev.read_word(VOUT_MAX)
        operation_0 = dev.read_byte(OPERATION)
        read_vout_0 = dev.read_word(0x8B)
        
        if vout_cmd_0 is not None:
            print(f"  CH0 VOUT_COMMAND : 0x{vout_cmd_0:04X} = {linear16_to_voltage(vout_cmd_0):.4f} V")
        if vout_max_0 is not None:
            print(f"  CH0 VOUT_MAX     : 0x{vout_max_0:04X} = {linear16_to_voltage(vout_max_0):.4f} V")
        if operation_0 is not None:
            print(f"  CH0 OPERATION    : 0x{operation_0:02X}")
        if read_vout_0 is not None:
            print(f"  CH0 READ_VOUT    : 0x{read_vout_0:04X} = {linear16_to_voltage(read_vout_0):.4f} V")
        
        # Channel 1
        dev.set_page(1)
        vout_cmd_1 = dev.read_word(VOUT_COMMAND)
        vout_max_1 = dev.read_word(VOUT_MAX)
        operation_1 = dev.read_byte(OPERATION)
        read_vout_1 = dev.read_word(0x8B)
        
        if vout_cmd_1 is not None:
            print(f"  CH1 VOUT_COMMAND : 0x{vout_cmd_1:04X} = {linear16_to_voltage(vout_cmd_1):.4f} V")
        if vout_max_1 is not None:
            print(f"  CH1 VOUT_MAX     : 0x{vout_max_1:04X} = {linear16_to_voltage(vout_max_1):.4f} V")
        if operation_1 is not None:
            print(f"  CH1 OPERATION    : 0x{operation_1:02X}")
        if read_vout_1 is not None:
            print(f"  CH1 READ_VOUT    : 0x{read_vout_1:04X} = {linear16_to_voltage(read_vout_1):.4f} V")
        
        # Example: Set new voltage (uncomment to use)
        # WARNING: Change these values carefully!
        
        # Voltage limits for safety
        # CH0: min=0.825V, typ=0.850V, max=0.876V
        # CH1: min=1.164V, typ=1.200V, max=1.236V
        
        print("\n[3] Writing Configuration...")
        
        # Set CH0 to 0.83V
        new_vout_0 = voltage_to_linear16(0.83)
        dev.set_page(0)
        dev.write_word(VOUT_COMMAND, new_vout_0)
        print(f"  CH0 VOUT_COMMAND set to 0x{new_vout_0:04X} ({linear16_to_voltage(new_vout_0):.4f} V)")
        
        # Set CH1 to 1.185V
        new_vout_1 = voltage_to_linear16(1.185)
        dev.set_page(1)
        dev.write_word(VOUT_COMMAND, new_vout_1)
        print(f"  CH1 VOUT_COMMAND set to 0x{new_vout_1:04X} ({linear16_to_voltage(new_vout_1):.4f} V)")
        
        # Store to EEPROM
        print("\n[4] Storing to EEPROM...")
        print("  Sending STORE_USER_ALL (0x15)...")
        result = dev.send_command(STORE_USER_ALL)
        print(f"  Response: '{result}'")
        
        # Wait for EEPROM write to complete
        print("  Waiting for EEPROM write (500ms)...")
        time.sleep(0.5)
        
        # Verify by reading back
        print("\n[5] Verifying stored values...")
        dev.set_page(0)
        vout_verify_0 = dev.read_word(VOUT_COMMAND)
        dev.set_page(1)
        vout_verify_1 = dev.read_word(VOUT_COMMAND)
        
        if vout_verify_0 is not None:
            print(f"  CH0 VOUT_COMMAND : 0x{vout_verify_0:04X} = {linear16_to_voltage(vout_verify_0):.4f} V")
        if vout_verify_1 is not None:
            print(f"  CH1 VOUT_COMMAND : 0x{vout_verify_1:04X} = {linear16_to_voltage(vout_verify_1):.4f} V")
        
        print("\n" + "="*65)
        print("  EEPROM Store Complete!")
        print("="*65)
        
    finally:
        dev.close()


if __name__ == '__main__':
    main()
