"""
Vishay Com Bridge - DECODED PROTOCOL
=====================================
Command 0x11 = I2C Write (returns status + read data)
Command 0x12 = I2C Read  
Command 0x13 = Combined Write/Read
Command 0x10 = Config

Response format after 0x11:
  [0x11, 0x00, DATA_BYTE] - success with 1 byte data
  [0x11, 0x00, LO, HI]    - success with 2 byte data (word)
"""

import ctypes
import libusb
import time
import struct

VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02


class VishayBridge:
    """Vishay Com Bridge I2C interface."""
    
    def __init__(self):
        self.ctx = None
        self.handle = None
        
    def connect(self):
        self.ctx = ctypes.POINTER(libusb.context)()
        libusb.init(ctypes.byref(self.ctx))
        
        self.handle = libusb.open_device_with_vid_pid(self.ctx, VISHAY_VID, VISHAY_PID)
        if not self.handle:
            raise Exception("Vishay Com Bridge not found!")
        
        libusb.claim_interface(self.handle, 0)
        libusb.set_interface_alt_setting(self.handle, 0, 2)  # Alt 2 is required!
        return True
    
    def disconnect(self):
        if self.handle:
            libusb.release_interface(self.handle, 0)
            libusb.close(self.handle)
        if self.ctx:
            libusb.exit(self.ctx)
    
    def _transfer(self, data, timeout=500):
        buf_out = (ctypes.c_ubyte * len(data))(*data)
        transferred = ctypes.c_int()
        
        result = libusb.bulk_transfer(self.handle, EP_OUT, buf_out, len(data), 
                                       ctypes.byref(transferred), timeout)
        if result != 0:
            return None
        
        buf_in = (ctypes.c_ubyte * 64)()
        result = libusb.bulk_transfer(self.handle, EP_IN, buf_in, 64,
                                       ctypes.byref(transferred), timeout)
        if result != 0:
            return None
        
        return bytes(buf_in[:transferred.value])
    
    def i2c_write_read(self, addr, write_data, read_len=0):
        """
        Perform I2C write followed by read.
        
        Args:
            addr: 7-bit I2C address
            write_data: bytes to write
            read_len: number of bytes to read (0 for write-only)
        
        Returns:
            bytes read, or None on error
        """
        # Command 0x11 for write+read
        # Format: [0x11, addr, write_len, read_len, ...write_data...]
        cmd = [0x11, addr, len(write_data), read_len] + list(write_data)
        
        resp = self._transfer(cmd)
        if resp and len(resp) >= 2 and resp[0] == 0x11 and resp[1] == 0x00:
            # Success - return data after header
            return resp[2:]
        return None
    
    def i2c_write(self, addr, data):
        """Write data to I2C device."""
        return self.i2c_write_read(addr, data, read_len=0)
    
    def i2c_read(self, addr, length):
        """Read data from I2C device."""
        # Command 0x12 for read-only
        cmd = [0x12, addr, length]
        resp = self._transfer(cmd)
        if resp:
            return resp[2:] if len(resp) > 2 else resp
        return None
    
    def pmbus_write_byte(self, addr, cmd, value):
        """Write a byte to PMBus register."""
        return self.i2c_write(addr, [cmd, value])
    
    def pmbus_write_word(self, addr, cmd, value):
        """Write a word to PMBus register."""
        lo = value & 0xFF
        hi = (value >> 8) & 0xFF
        return self.i2c_write(addr, [cmd, lo, hi])
    
    def pmbus_read_byte(self, addr, cmd):
        """Read a byte from PMBus register."""
        data = self.i2c_write_read(addr, [cmd], read_len=1)
        if data and len(data) >= 1:
            return data[0]
        return None
    
    def pmbus_read_word(self, addr, cmd):
        """Read a word from PMBus register."""
        data = self.i2c_write_read(addr, [cmd], read_len=2)
        if data and len(data) >= 2:
            return data[0] | (data[1] << 8)
        return None


def test_pmbus_reads():
    """Test PMBus register reads."""
    bridge = VishayBridge()
    
    try:
        bridge.connect()
        print("✓ Connected to Vishay Com Bridge")
        
        I2C_ADDR = 0x14
        
        print("\n" + "=" * 60)
        print("PMBus Register Reads")
        print("=" * 60)
        
        # Read status registers
        registers = [
            (0x78, 'STATUS_BYTE', 1),
            (0x79, 'STATUS_WORD', 2),
            (0x01, 'OPERATION', 1),
            (0x02, 'ON_OFF_CONFIG', 1),
            (0x10, 'WRITE_PROTECT', 1),
            (0x20, 'VOUT_MODE', 1),
            (0x21, 'VOUT_COMMAND', 2),
            (0x24, 'VOUT_MAX', 2),
            (0x88, 'READ_VIN', 2),
            (0x8B, 'READ_VOUT', 2),
            (0x8C, 'READ_IOUT', 2),
            (0x8D, 'READ_TEMPERATURE_1', 2),
            (0x9B, 'MFR_REVISION', 2),
        ]
        
        for cmd, name, size in registers:
            if size == 1:
                value = bridge.pmbus_read_byte(I2C_ADDR, cmd)
                if value is not None:
                    print(f"   {name:25} (0x{cmd:02X}): 0x{value:02X}")
                else:
                    print(f"   {name:25} (0x{cmd:02X}): READ FAILED")
            else:
                value = bridge.pmbus_read_word(I2C_ADDR, cmd)
                if value is not None:
                    print(f"   {name:25} (0x{cmd:02X}): 0x{value:04X}")
                else:
                    print(f"   {name:25} (0x{cmd:02X}): READ FAILED")
        
        print("\n" + "=" * 60)
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        bridge.disconnect()


def test_raw_protocol():
    """Test raw protocol to verify format."""
    bridge = VishayBridge()
    
    try:
        bridge.connect()
        print("✓ Connected")
        
        I2C_ADDR = 0x14
        
        print("\nTesting raw command formats:")
        
        # Test different packet formats for 0x11 command
        test_cmds = [
            # [cmd, addr, write_len, read_len, ...data...]
            [0x11, I2C_ADDR, 0x01, 0x00, 0x78],           # Write 1 byte (STATUS_BYTE cmd), read 0
            [0x11, I2C_ADDR, 0x01, 0x01, 0x78],           # Write 1 byte, read 1 byte
            [0x11, I2C_ADDR, 0x01, 0x02, 0x78],           # Write 1 byte, read 2 bytes
            [0x11, I2C_ADDR, 0x01, 0x02, 0x79],           # STATUS_WORD
            [0x11, I2C_ADDR, 0x01, 0x02, 0x8B],           # READ_VOUT
            [0x11, I2C_ADDR, 0x01, 0x02, 0x21],           # VOUT_COMMAND
            
            # Without length bytes
            [0x11, I2C_ADDR, 0x78],                        # Simple format
            [0x11, I2C_ADDR, 0x78, 0x01],                  # With read len
            [0x11, I2C_ADDR, 0x78, 0x02],                  # With read len 2
        ]
        
        for cmd in test_cmds:
            resp = bridge._transfer(cmd)
            print(f"   {[f'{x:02X}' for x in cmd]} -> {resp.hex() if resp else 'None'}")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        bridge.disconnect()


if __name__ == "__main__":
    print("=" * 60)
    print("Vishay Com Bridge - Protocol Test")
    print("=" * 60)
    
    test_raw_protocol()
    print()
    test_pmbus_reads()
