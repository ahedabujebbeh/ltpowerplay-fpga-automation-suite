"""
LTC3888 Programmer via DC1613A USB-SMBus Adapter
=================================================

Protocol discovered through reverse engineering:
- Serial port at 460800 baud
- Text-based command protocol
- 's' = start, 'r' = restart/read, 'p' = stop
- 'N' = NACK response

SMBus Read Byte:  s<addr_w><reg>r<addr_r>rp
SMBus Write Byte: s<addr_w><reg><data>p
SMBus Read Word:  s<addr_w><reg>r<addr_r>rrp  
SMBus Write Word: s<addr_w><reg><data_lo><data_hi>p

Where:
- addr_w = (7-bit address) << 1
- addr_r = ((7-bit address) << 1) | 1

Requirements:
- LTC3888 must be powered (VIN applied)
- 570XPS cable connected to J45
- FTDI D2XX driver installed

Author: FPGA Automation Suite
"""

import ftd2xx as ftd
import time
from typing import Optional, List, Tuple


class DC1613A:
    """
    Analog Devices DC1613A USB-to-SMBus Adapter Interface
    Uses FTDI FT232B chip with PIC-based SMBus protocol
    """
    
    def __init__(self, serial: str = None):
        """
        Initialize DC1613A adapter
        
        Args:
            serial: Optional serial number (e.g., "LTTN77543D")
                   If None, uses first available device
        """
        self.handle = None
        self.serial = serial
        self.connected = False
        
    def connect(self) -> bool:
        """
        Open connection to DC1613A adapter
        
        Returns:
            True if connected successfully
        """
        try:
            if self.serial:
                # Find device by serial number
                num_devices = ftd.listDevices()
                if num_devices is None:
                    print("Error: No FTDI devices found")
                    return False
                    
                for i in range(len(num_devices)):
                    try:
                        serial = ftd.getDeviceInfoDetail(i)['serial'].decode()
                        if serial == self.serial:
                            self.handle = ftd.open(i)
                            break
                    except:
                        continue
                        
                if self.handle is None:
                    print(f"Error: Device with serial {self.serial} not found")
                    return False
            else:
                # Open first device
                self.handle = ftd.open(0)
            
            # Configure serial port
            self.handle.resetDevice()
            time.sleep(0.3)
            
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
            
            self.connected = True
            return True
            
        except Exception as e:
            print(f"Connection error: {e}")
            return False
    
    def disconnect(self):
        """Close connection"""
        if self.handle:
            try:
                self.handle.close()
            except:
                pass
            self.handle = None
        self.connected = False
    
    def _send_command(self, cmd: str, timeout: float = 0.15) -> bytes:
        """
        Send command and receive response
        
        Args:
            cmd: Command string
            timeout: Response timeout in seconds
            
        Returns:
            Filtered response bytes
        """
        if not self.connected:
            return b''
            
        try:
            # Clear buffers
            self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
            time.sleep(0.02)
            
            # Send command
            self.handle.write(cmd.encode())
            time.sleep(timeout)
            
            # Read response
            rx = self.handle.getQueueStatus()
            if rx > 0:
                response = self.handle.read(rx)
                # Filter modem status bytes (0x4E XX and 0x01 XX)
                filtered = bytearray()
                i = 0
                while i < len(response):
                    if i + 1 < len(response) and response[i] in [0x4E, 0x01]:
                        i += 2
                    else:
                        filtered.append(response[i])
                        i += 1
                return bytes(filtered)
                
        except Exception as e:
            print(f"Command error: {e}")
            
        return b''
    
    def get_device_info(self) -> str:
        """Get adapter identification string"""
        resp = self._send_command('i', 0.3)
        return resp.decode('ascii', errors='replace').strip()
    
    def smbus_probe(self, addr7: int) -> bool:
        """
        Probe I2C address for device presence
        
        Args:
            addr7: 7-bit I2C address
            
        Returns:
            True if device ACKs
        """
        addr_w = addr7 << 1
        cmd = f's{addr_w:02x}p'
        resp = self._send_command(cmd, 0.1)
        text = resp.decode('ascii', errors='replace').strip()
        return text != 'N' and text != ''
    
    def smbus_read_byte(self, addr7: int, reg: int) -> Optional[int]:
        """
        SMBus Read Byte
        
        Args:
            addr7: 7-bit I2C address
            reg: Register address
            
        Returns:
            Byte value or None if NACK
        """
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        cmd = f's{addr_w:02x}{reg:02x}r{addr_r:02x}rp'
        resp = self._send_command(cmd, 0.15)
        
        if not resp or resp == b'N':
            return None
            
        # Response should be hex byte value
        try:
            text = resp.decode('ascii').strip()
            if len(text) == 2:
                return int(text, 16)
        except:
            pass
            
        return None
    
    def smbus_write_byte(self, addr7: int, reg: int, data: int) -> bool:
        """
        SMBus Write Byte
        
        Args:
            addr7: 7-bit I2C address
            reg: Register address
            data: Byte to write
            
        Returns:
            True if ACK received
        """
        addr_w = addr7 << 1
        cmd = f's{addr_w:02x}{reg:02x}{data:02x}p'
        resp = self._send_command(cmd, 0.15)
        text = resp.decode('ascii', errors='replace').strip()
        return text != 'N'
    
    def smbus_read_word(self, addr7: int, reg: int) -> Optional[int]:
        """
        SMBus Read Word (little-endian)
        
        Args:
            addr7: 7-bit I2C address
            reg: Register address
            
        Returns:
            Word value or None if NACK
        """
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        # Read two bytes
        cmd = f's{addr_w:02x}{reg:02x}r{addr_r:02x}rrp'
        resp = self._send_command(cmd, 0.2)
        
        if not resp or resp == b'N':
            return None
            
        try:
            text = resp.decode('ascii').strip()
            if len(text) == 4:
                # Little-endian: low byte first
                lo = int(text[0:2], 16)
                hi = int(text[2:4], 16)
                return (hi << 8) | lo
        except:
            pass
            
        return None
    
    def smbus_write_word(self, addr7: int, reg: int, data: int) -> bool:
        """
        SMBus Write Word (little-endian)
        
        Args:
            addr7: 7-bit I2C address
            reg: Register address  
            data: Word to write
            
        Returns:
            True if ACK received
        """
        addr_w = addr7 << 1
        lo = data & 0xFF
        hi = (data >> 8) & 0xFF
        cmd = f's{addr_w:02x}{reg:02x}{lo:02x}{hi:02x}p'
        resp = self._send_command(cmd, 0.15)
        text = resp.decode('ascii', errors='replace').strip()
        return text != 'N'
    
    def smbus_read_block(self, addr7: int, reg: int, length: int) -> Optional[bytes]:
        """
        SMBus Block Read
        
        Args:
            addr7: 7-bit I2C address
            reg: Register address
            length: Number of bytes to read
            
        Returns:
            Bytes or None if NACK
        """
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        # Build read command with multiple 'r' for each byte
        reads = 'r' * length
        cmd = f's{addr_w:02x}{reg:02x}r{addr_r:02x}{reads}p'
        resp = self._send_command(cmd, 0.1 + 0.01 * length)
        
        if not resp or resp == b'N':
            return None
            
        try:
            text = resp.decode('ascii').strip()
            if len(text) == length * 2:
                return bytes.fromhex(text)
        except:
            pass
            
        return None
    
    def scan_bus(self) -> List[int]:
        """
        Scan I2C bus for devices
        
        Returns:
            List of responding 7-bit addresses
        """
        found = []
        for addr in range(0x08, 0x78):
            if self.smbus_probe(addr):
                # Double-check with a read attempt
                if self.smbus_read_byte(addr, 0x00) is not None:
                    found.append(addr)
        return found


class LTC3888:
    """
    LTC3888 Power Supply Controller Interface
    
    PMBus registers for LTC3888:
    - 0x00: PAGE
    - 0x01: OPERATION
    - 0x02: ON_OFF_CONFIG
    - 0x10: WRITE_PROTECT
    - 0x15: STORE_USER_ALL
    - 0x79: STATUS_WORD
    - 0x88: READ_VIN
    - 0x8B: READ_VOUT
    - 0x8C: READ_IOUT
    - 0x8D: READ_TEMPERATURE_1
    - 0x99: MFR_SPECIAL_ID
    - 0xE5: IC_DEVICE_ID
    - 0xE6: IC_DEVICE_REV
    """
    
    # PMBus register addresses
    PAGE = 0x00
    OPERATION = 0x01
    ON_OFF_CONFIG = 0x02
    WRITE_PROTECT = 0x10
    STORE_USER_ALL = 0x15
    STATUS_WORD = 0x79
    READ_VIN = 0x88
    READ_VOUT = 0x8B
    READ_IOUT = 0x8C
    READ_TEMP = 0x8D
    MFR_SPECIAL_ID = 0x99
    IC_DEVICE_ID = 0xE5
    IC_DEVICE_REV = 0xE6
    MFR_RESET = 0xFD
    
    def __init__(self, adapter: DC1613A, address: int = 0x55):
        """
        Initialize LTC3888 interface
        
        Args:
            adapter: DC1613A adapter instance
            address: 7-bit I2C address (default 0x55)
        """
        self.adapter = adapter
        self.address = address
        
    def is_present(self) -> bool:
        """Check if device is present on bus"""
        return self.adapter.smbus_probe(self.address)
    
    def get_device_id(self) -> Optional[int]:
        """Read IC_DEVICE_ID register"""
        return self.adapter.smbus_read_word(self.address, self.IC_DEVICE_ID)
    
    def get_revision(self) -> Optional[int]:
        """Read IC_DEVICE_REV register"""
        return self.adapter.smbus_read_word(self.address, self.IC_DEVICE_REV)
    
    def set_page(self, page: int) -> bool:
        """Set PAGE register (0 or 1 for channel selection)"""
        return self.adapter.smbus_write_byte(self.address, self.PAGE, page)
    
    def get_status(self) -> Optional[int]:
        """Read STATUS_WORD register"""
        return self.adapter.smbus_read_word(self.address, self.STATUS_WORD)
    
    def read_vin(self) -> Optional[float]:
        """Read input voltage (LINEAR11 format)"""
        raw = self.adapter.smbus_read_word(self.address, self.READ_VIN)
        if raw is None:
            return None
        return self._linear11_to_float(raw)
    
    def read_vout(self) -> Optional[float]:
        """Read output voltage (LINEAR16 format with VOUT_MODE)"""
        raw = self.adapter.smbus_read_word(self.address, self.READ_VOUT)
        if raw is None:
            return None
        # Assuming VOUT_MODE = -12 for typical LTC3888
        return raw * (2 ** -12)
    
    def read_iout(self) -> Optional[float]:
        """Read output current (LINEAR11 format)"""
        raw = self.adapter.smbus_read_word(self.address, self.READ_IOUT)
        if raw is None:
            return None
        return self._linear11_to_float(raw)
    
    def read_temperature(self) -> Optional[float]:
        """Read temperature (LINEAR11 format)"""
        raw = self.adapter.smbus_read_word(self.address, self.READ_TEMP)
        if raw is None:
            return None
        return self._linear11_to_float(raw)
    
    def store_to_nvm(self) -> bool:
        """
        Store current settings to NVM
        
        Note: LTC3888 may require specific unlock sequence
        """
        # First disable write protection
        self.adapter.smbus_write_byte(self.address, self.WRITE_PROTECT, 0x00)
        time.sleep(0.01)
        
        # Send STORE_USER_ALL command
        result = self.adapter.smbus_write_byte(self.address, self.STORE_USER_ALL, 0x00)
        
        # Wait for NVM write
        time.sleep(0.5)
        
        return result
    
    def reset(self) -> bool:
        """Send MFR_RESET command"""
        return self.adapter.smbus_write_byte(self.address, self.MFR_RESET, 0x00)
    
    def _linear11_to_float(self, raw: int) -> float:
        """Convert LINEAR11 format to float"""
        # LINEAR11: 5-bit signed exponent, 11-bit signed mantissa
        exponent = (raw >> 11) & 0x1F
        if exponent & 0x10:  # Sign extend
            exponent -= 32
        mantissa = raw & 0x7FF
        if mantissa & 0x400:  # Sign extend
            mantissa -= 2048
        return mantissa * (2 ** exponent)


def test_connection():
    """Test DC1613A connection and scan for devices"""
    print("="*60)
    print("DC1613A / LTC3888 Connection Test")
    print("="*60)
    
    adapter = DC1613A()
    
    if not adapter.connect():
        print("Failed to connect to DC1613A adapter!")
        return False
    
    print(f"✓ Connected to adapter")
    print(f"  Device info: {adapter.get_device_info()}")
    
    # Scan I2C bus
    print("\n--- Scanning I2C Bus ---")
    devices = adapter.scan_bus()
    
    if devices:
        print(f"Found {len(devices)} device(s):")
        for addr in devices:
            print(f"  0x{addr:02X}")
            
        # Check for LTC3888
        if 0x55 in devices:
            print("\n✓ LTC3888 found at 0x55!")
            
            ltc = LTC3888(adapter, 0x55)
            
            # Read device info
            dev_id = ltc.get_device_id()
            if dev_id:
                print(f"  Device ID: 0x{dev_id:04X}")
            
            rev = ltc.get_revision()
            if rev:
                print(f"  Revision: 0x{rev:04X}")
            
            status = ltc.get_status()
            if status:
                print(f"  Status: 0x{status:04X}")
        else:
            print("\n✗ LTC3888 NOT found at 0x55")
            print("  Check: Is VIN applied to the power supply?")
            print("  Check: Is the 570XPS cable connected to J45?")
    else:
        print("No I2C devices found!")
        print("\nPossible causes:")
        print("1. LTC3888 not powered (VIN not applied)")
        print("2. 570XPS cable not connected to board")
        print("3. I2C bus issue")
    
    adapter.disconnect()
    return len(devices) > 0


if __name__ == "__main__":
    test_connection()
