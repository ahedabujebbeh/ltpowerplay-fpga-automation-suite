"""
LTC3888 Programmer via DC1613A USB-SMBus Adapter (V2)
=====================================================

Protocol discovered through Wireshark capture analysis:

UPPERCASE HEX FORMAT with 'Z' terminator:
- s = start 
- S = send byte marker (uppercase)
- r = restart/read
- R = read byte marker (uppercase)
- p = stop
- Z = execute/complete command

Format: sSXXSYYpZ  (send bytes 0xXX, 0xYY, stop, execute)

Init sequence (from capture):
1. L012C14Z - Set I2C clock parameters
2. a55b01Z  - Set device address and bus

SMBus commands use uppercase hex:
- Probe:      sSXXpZ          (XX = address << 1)
- Write byte: sSXXSYYSZZpZ    (XX=addr, YY=reg, ZZ=data)  
- Read byte:  sSXXSYYrSABRpZ  (send addr+reg, restart, read 1 byte)
- Read word:  sSXXSYYrSABRRpZ (read 2 bytes)

Author: FPGA Automation Suite
"""

import ftd2xx as ftd
import time
from typing import Optional, List, Tuple


class DC1613A_V2:
    """
    Analog Devices DC1613A USB-to-SMBus Adapter Interface (V2)
    Uses uppercase hex protocol with Z terminator
    """
    
    def __init__(self, serial: str = None):
        self.handle = None
        self.serial = serial
        self.connected = False
        
    def connect(self) -> bool:
        """Open connection to DC1613A adapter"""
        try:
            if self.serial:
                num_devices = ftd.listDevices()
                if num_devices is None:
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
                    return False
            else:
                self.handle = ftd.open(0)
            
            # Configure serial port
            self.handle.resetDevice()
            time.sleep(0.3)
            self.handle.setBaudRate(460800)
            self.handle.setDataCharacteristics(8, 0, 0)  # 8N1
            self.handle.setTimeouts(500, 500)
            self.handle.purge(3)  # Purge both RX and TX
            time.sleep(0.1)
            
            # Run init sequence from capture
            self._send_command('L012C14Z', 0.15)  # I2C clock config
            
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
        """Send command and receive response"""
        if not self.handle:
            return b''
            
        try:
            self.handle.purge(3)
            time.sleep(0.02)
            self.handle.write(cmd.encode())
            time.sleep(timeout)
            rx = self.handle.getQueueStatus()
            if rx > 0:
                return self.handle.read(rx)
        except Exception as e:
            print(f"Command error: {e}")
        return b''
    
    def get_device_info(self) -> str:
        """Get adapter identification string"""
        resp = self._send_command('i', 0.3)
        return resp.decode('ascii', errors='replace').strip()
    
    def smbus_probe(self, addr7: int) -> bool:
        """Probe I2C address for device presence"""
        addr_w = addr7 << 1
        cmd = f'sS{addr_w:02X}pZ'  # Uppercase hex with Z
        resp = self._send_command(cmd, 0.1)
        text = resp.decode('ascii', errors='replace').strip()
        # ACK if not 'N' and has some response
        return text != 'N' and len(text) > 0 and text != 'N\n'
    
    def smbus_read_byte(self, addr7: int, reg: int) -> Optional[int]:
        """SMBus Read Byte"""
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        # Format: start + addr_write + reg + restart + addr_read + read_1_byte + stop + execute
        cmd = f'sS{addr_w:02X}S{reg:02X}rS{addr_r:02X}RpZ'
        resp = self._send_command(cmd, 0.15)
        
        if not resp or b'N' in resp:
            return None
            
        # Parse hex response
        text = resp.decode('ascii', errors='replace').strip()
        # Response should be the data byte in hex
        try:
            # Filter out any non-hex chars
            hex_chars = ''.join(c for c in text if c in '0123456789ABCDEFabcdef')
            if len(hex_chars) >= 2:
                return int(hex_chars[:2], 16)
        except:
            pass
        return None
    
    def smbus_read_word(self, addr7: int, reg: int) -> Optional[int]:
        """SMBus Read Word (2 bytes, little-endian)"""
        addr_w = addr7 << 1
        addr_r = (addr7 << 1) | 1
        cmd = f'sS{addr_w:02X}S{reg:02X}rS{addr_r:02X}RRpZ'
        resp = self._send_command(cmd, 0.15)
        
        if not resp or b'N' in resp:
            return None
            
        text = resp.decode('ascii', errors='replace').strip()
        try:
            hex_chars = ''.join(c for c in text if c in '0123456789ABCDEFabcdef')
            if len(hex_chars) >= 4:
                lo = int(hex_chars[0:2], 16)
                hi = int(hex_chars[2:4], 16)
                return (hi << 8) | lo
        except:
            pass
        return None
    
    def smbus_write_byte(self, addr7: int, reg: int, data: int) -> bool:
        """SMBus Write Byte"""
        addr_w = addr7 << 1
        cmd = f'sS{addr_w:02X}S{reg:02X}S{data:02X}pZ'
        resp = self._send_command(cmd, 0.15)
        text = resp.decode('ascii', errors='replace').strip()
        return 'N' not in text
    
    def smbus_write_word(self, addr7: int, reg: int, data: int) -> bool:
        """SMBus Write Word (2 bytes, little-endian)"""
        addr_w = addr7 << 1
        lo = data & 0xFF
        hi = (data >> 8) & 0xFF
        cmd = f'sS{addr_w:02X}S{reg:02X}S{lo:02X}S{hi:02X}pZ'
        resp = self._send_command(cmd, 0.15)
        text = resp.decode('ascii', errors='replace').strip()
        return 'N' not in text
    
    def scan_bus(self) -> List[int]:
        """Scan I2C bus for devices"""
        devices = []
        for addr in range(0x08, 0x78):
            if self.smbus_probe(addr):
                devices.append(addr)
        return devices


class LTC3888_V2:
    """LTC3888 Power Management Controller (using V2 protocol)"""
    
    # PMBus registers
    PAGE = 0x00
    OPERATION = 0x01
    ON_OFF_CONFIG = 0x02
    CLEAR_FAULTS = 0x03
    VOUT_MODE = 0x20
    VOUT_COMMAND = 0x21
    VOUT_MAX = 0x24
    VOUT_MARGIN_HIGH = 0x25
    VOUT_MARGIN_LOW = 0x26
    STATUS_BYTE = 0x78
    STATUS_WORD = 0x79
    READ_VIN = 0x88
    READ_VOUT = 0x8B
    READ_IOUT = 0x8C
    READ_TEMP = 0x8D
    MFR_ID = 0x99
    MFR_MODEL = 0x9A
    
    def __init__(self, adapter: DC1613A_V2, address: int = 0x55):
        self.adapter = adapter
        self.address = address
        
    def read_byte(self, reg: int) -> Optional[int]:
        return self.adapter.smbus_read_byte(self.address, reg)
        
    def read_word(self, reg: int) -> Optional[int]:
        return self.adapter.smbus_read_word(self.address, reg)
        
    def write_byte(self, reg: int, data: int) -> bool:
        return self.adapter.smbus_write_byte(self.address, reg, data)
        
    def write_word(self, reg: int, data: int) -> bool:
        return self.adapter.smbus_write_word(self.address, reg, data)
    
    def set_page(self, page: int) -> bool:
        """Select channel (0 or 1)"""
        return self.write_byte(self.PAGE, page)
    
    def get_vout_mode(self) -> Optional[int]:
        """Get VOUT_MODE register"""
        return self.read_byte(self.VOUT_MODE)
    
    def read_vout(self) -> Optional[float]:
        """Read output voltage"""
        raw = self.read_word(self.READ_VOUT)
        if raw is None:
            return None
        # L16 format with 5-bit exponent from VOUT_MODE
        mode = self.get_vout_mode()
        if mode is None:
            return None
        exp = mode & 0x1F
        if exp > 15:
            exp -= 32
        return raw * (2.0 ** exp)
    
    def read_iout(self) -> Optional[float]:
        """Read output current"""
        raw = self.read_word(self.READ_IOUT)
        if raw is None:
            return None
        # L11 format
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp -= 32
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa -= 2048
        return mantissa * (2.0 ** exp)


def test():
    """Test the V2 protocol"""
    print("="*60)
    print("DC1613A V2 Protocol Test")
    print("="*60)
    
    adapter = DC1613A_V2()
    if not adapter.connect():
        print("Failed to connect!")
        return
        
    print(f"\nDevice: {adapter.get_device_info()}")
    
    print("\nScanning I2C bus...")
    devices = adapter.scan_bus()
    print(f"Found {len(devices)} devices: {[hex(a) for a in devices]}")
    
    if 0x55 in devices:
        print("\nLTC3888 found at 0x55!")
        ltc = LTC3888_V2(adapter, 0x55)
        
        # Try reading some registers
        mode = ltc.get_vout_mode()
        print(f"VOUT_MODE: {hex(mode) if mode else 'N/A'}")
        
        for page in [0, 1]:
            ltc.set_page(page)
            vout = ltc.read_vout()
            iout = ltc.read_iout()
            print(f"Channel {page}: VOUT={vout:.3f}V, IOUT={iout:.3f}A" if vout else f"Channel {page}: N/A")
    else:
        print("\nLTC3888 not found at 0x55")
        if devices:
            print("Trying first device found...")
            ltc = LTC3888_V2(adapter, devices[0])
            mode = ltc.get_vout_mode()
            print(f"VOUT_MODE at 0x{devices[0]:02X}: {hex(mode) if mode else 'N/A'}")
    
    adapter.disconnect()
    print("\nDone!")


if __name__ == "__main__":
    test()
