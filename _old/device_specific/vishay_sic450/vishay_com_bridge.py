"""
Vishay Com Bridge - Direct I2C/PMBus Communication Module
VID: 0x205F, PID: 0x0001

This module provides direct communication with Vishay Com Bridge USB device
for programming SiC450 power supplies via PMBus/I2C.
"""

import ctypes
import libusb
import time
import yaml
from pathlib import Path

# Vishay Com Bridge USB IDs
VISHAY_VID = 0x205F
VISHAY_PID = 0x0001

# Endpoints
EP_IN = 0x81   # Bulk IN
EP_OUT = 0x02  # Bulk OUT

# PMBus Commands (from SiC450 datasheet)
PMBUS_COMMANDS = {
    'PAGE': 0x00,
    'OPERATION': 0x01,
    'ON_OFF_CONFIG': 0x02,
    'CLEAR_FAULTS': 0x03,
    'WRITE_PROTECT': 0x10,
    'STORE_USER_ALL': 0x15,
    'RESTORE_USER_ALL': 0x16,
    'VOUT_MODE': 0x20,
    'VOUT_COMMAND': 0x21,
    'VOUT_MAX': 0x24,
    'VOUT_MARGIN_HIGH': 0x25,
    'VOUT_MARGIN_LOW': 0x26,
    'VOUT_TRANSITION_RATE': 0x27,
    'VOUT_SCALE_LOOP': 0x29,
    'FREQUENCY_SWITCH': 0x33,
    'VIN_ON': 0x35,
    'VIN_OFF': 0x36,
    'INTERLEAVE': 0x37,
    'IOUT_OC_FAULT_LIMIT': 0x46,
    'IOUT_OC_FAULT_RESPONSE': 0x47,
    'IOUT_OC_WARN_LIMIT': 0x4A,
    'OT_FAULT_LIMIT': 0x4F,
    'OT_FAULT_RESPONSE': 0x50,
    'OT_WARN_LIMIT': 0x51,
    'VIN_OV_FAULT_LIMIT': 0x55,
    'VIN_OV_FAULT_RESPONSE': 0x56,
    'VIN_UV_WARN_LIMIT': 0x58,
    'POWER_GOOD_ON': 0x5E,
    'POWER_GOOD_OFF': 0x5F,
    'TON_DELAY': 0x60,
    'TON_RISE': 0x61,
    'TOFF_DELAY': 0x64,
    'TOFF_FALL': 0x65,
    'STATUS_BYTE': 0x78,
    'STATUS_WORD': 0x79,
    'STATUS_VOUT': 0x7A,
    'STATUS_IOUT': 0x7B,
    'STATUS_INPUT': 0x7C,
    'STATUS_TEMPERATURE': 0x7D,
    'STATUS_CML': 0x7E,
    'READ_VIN': 0x88,
    'READ_VOUT': 0x8B,
    'READ_IOUT': 0x8C,
    'READ_TEMPERATURE_1': 0x8D,
    'MFR_REVISION': 0x9B,
    'MFR_OP_MODE': 0xD0,
    'VOUT_OV_FAULT_LIMIT': 0x40,
    'VOUT_OV_FAULT_RESPONSE': 0x41,
    'VOUT_OV_WARN_LIMIT': 0x42,
    'VOUT_UV_WARN_LIMIT': 0x43,
    'VOUT_UV_FAULT_LIMIT': 0x44,
    'VOUT_UV_FAULT_RESPONSE': 0x45,
    'IIN_OC_WARN_LIMIT': 0x5D,
}


class VishayComBridge:
    """Direct communication with Vishay Com Bridge USB device."""
    
    def __init__(self, i2c_address=0x14):
        """
        Initialize Vishay Com Bridge.
        
        Args:
            i2c_address: I2C address of the SiC450 device (default 0x14)
        """
        self.i2c_address = i2c_address
        self.ctx = None
        self.handle = None
        self.connected = False
        
    def connect(self):
        """Connect to the Vishay Com Bridge device."""
        try:
            # Initialize libusb
            self.ctx = ctypes.POINTER(libusb.context)()
            result = libusb.init(ctypes.byref(self.ctx))
            if result < 0:
                raise Exception(f"Failed to initialize libusb: {result}")
            
            # Open device
            self.handle = libusb.open_device_with_vid_pid(self.ctx, VISHAY_VID, VISHAY_PID)
            if not self.handle:
                raise Exception("Vishay Com Bridge not found!")
            
            # Claim interface
            result = libusb.claim_interface(self.handle, 0)
            if result < 0:
                raise Exception(f"Failed to claim interface: {result}")
            
            # Set alt setting 1 (with endpoints)
            result = libusb.set_interface_alt_setting(self.handle, 0, 1)
            if result < 0:
                raise Exception(f"Failed to set alt setting: {result}")
            
            self.connected = True
            print("✓ Connected to Vishay Com Bridge")
            return True
            
        except Exception as e:
            print(f"✗ Connection failed: {e}")
            self.disconnect()
            return False
    
    def disconnect(self):
        """Disconnect from the device."""
        if self.handle:
            libusb.release_interface(self.handle, 0)
            libusb.close(self.handle)
            self.handle = None
        if self.ctx:
            libusb.exit(self.ctx)
            self.ctx = None
        self.connected = False
        print("Disconnected from Vishay Com Bridge")
    
    def _send_command(self, data, timeout=1000):
        """Send raw data to the device."""
        buf = (ctypes.c_ubyte * len(data))(*data)
        transferred = ctypes.c_int()
        result = libusb.bulk_transfer(
            self.handle, EP_OUT, buf, len(data),
            ctypes.byref(transferred), timeout
        )
        if result < 0:
            raise Exception(f"Send failed: {libusb.strerror(result)}")
        return transferred.value
    
    def _receive_response(self, length=64, timeout=1000):
        """Receive data from the device."""
        buf = (ctypes.c_ubyte * length)()
        transferred = ctypes.c_int()
        result = libusb.bulk_transfer(
            self.handle, EP_IN, buf, length,
            ctypes.byref(transferred), timeout
        )
        if result < 0:
            raise Exception(f"Receive failed: {libusb.strerror(result)}")
        return bytes(buf[:transferred.value])
    
    def i2c_write(self, address, data):
        """
        Write data to I2C device.
        
        The protocol for Vishay Com Bridge appears to be:
        - Command byte indicating I2C operation
        - Target address
        - Data length
        - Data bytes
        """
        # Try different protocol formats - Vishay may use their own format
        # Format 1: Simple I2C write
        cmd = [0x01, address, len(data)] + list(data)
        self._send_command(cmd)
        return self._receive_response()
    
    def i2c_read(self, address, register, length=1):
        """
        Read data from I2C device.
        """
        # I2C read: first write register, then read
        cmd = [0x02, address, register, length]
        self._send_command(cmd)
        return self._receive_response()
    
    def pmbus_write_byte(self, command, value):
        """Write a single byte to PMBus register."""
        data = [command, value]
        return self.i2c_write(self.i2c_address, data)
    
    def pmbus_write_word(self, command, value):
        """Write a word (2 bytes) to PMBus register."""
        # PMBus is little-endian
        data = [command, value & 0xFF, (value >> 8) & 0xFF]
        return self.i2c_write(self.i2c_address, data)
    
    def pmbus_read_byte(self, command):
        """Read a single byte from PMBus register."""
        return self.i2c_read(self.i2c_address, command, 1)
    
    def pmbus_read_word(self, command):
        """Read a word (2 bytes) from PMBus register."""
        return self.i2c_read(self.i2c_address, command, 2)
    
    def clear_faults(self):
        """Clear all faults on the device."""
        print("Clearing faults...")
        return self.pmbus_write_byte(PMBUS_COMMANDS['CLEAR_FAULTS'], 0x00)
    
    def store_user_all(self):
        """Store all settings to NVM."""
        print("Storing to NVM...")
        return self.pmbus_write_byte(PMBUS_COMMANDS['STORE_USER_ALL'], 0x00)
    
    def load_config_file(self, config_path):
        """
        Load configuration from .sicConfig file (YAML format).
        
        Args:
            config_path: Path to .sicConfig file
        """
        print(f"Loading config: {config_path}")
        
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Get the Sources section with register values
        sources = config.get('Sources', [])
        if not sources:
            raise Exception("No Sources found in config file")
        
        # Convert to dict
        registers = {}
        for item in sources:
            if isinstance(item, dict):
                registers.update(item)
            elif ': ' in str(item):
                parts = str(item).split(': ')
                registers[parts[0]] = parts[1]
        
        return registers
    
    def program_registers(self, registers):
        """
        Program all registers from config.
        
        Args:
            registers: Dict of register_name: hex_value
        """
        print(f"Programming {len(registers)} registers...")
        
        # Map register names to PMBus commands
        for reg_name, hex_value in registers.items():
            if reg_name in PMBUS_COMMANDS:
                cmd = PMBUS_COMMANDS[reg_name]
                
                # Parse hex value
                if isinstance(hex_value, str):
                    value = int(hex_value, 16)
                else:
                    value = hex_value
                
                # Determine if byte or word based on value
                if value > 0xFF:
                    print(f"  {reg_name} (0x{cmd:02X}) = 0x{value:04X}")
                    self.pmbus_write_word(cmd, value)
                else:
                    print(f"  {reg_name} (0x{cmd:02X}) = 0x{value:02X}")
                    self.pmbus_write_byte(cmd, value)
                
                time.sleep(0.01)  # Small delay between writes
            else:
                print(f"  Skipping unknown register: {reg_name}")
        
        print("✓ Register programming complete")
    
    def program_from_file(self, config_path):
        """
        Full programming sequence from config file.
        
        1. Load config
        2. Write registers
        3. Clear faults
        4. Store to NVM
        """
        if not self.connected:
            raise Exception("Not connected to device")
        
        print("=" * 50)
        print("Starting SiC450 Programming")
        print("=" * 50)
        
        # Load configuration
        registers = self.load_config_file(config_path)
        
        # Disable write protection first
        print("\nDisabling write protection...")
        self.pmbus_write_byte(PMBUS_COMMANDS['WRITE_PROTECT'], 0x00)
        time.sleep(0.05)
        
        # Program all registers
        print("\nProgramming registers...")
        self.program_registers(registers)
        
        # Clear any faults
        print("\nClearing faults...")
        self.clear_faults()
        time.sleep(0.05)
        
        # Store to NVM
        print("\nStoring to NVM (this may take a few seconds)...")
        self.store_user_all()
        time.sleep(0.5)  # NVM write takes time
        
        print("\n" + "=" * 50)
        print("✓ Programming Complete!")
        print("=" * 50)
        return True


def test_connection():
    """Test connection to Vishay Com Bridge."""
    bridge = VishayComBridge(i2c_address=0x14)
    
    if bridge.connect():
        print("\nTesting communication...")
        
        # Try to read status
        try:
            response = bridge.pmbus_read_byte(PMBUS_COMMANDS['STATUS_BYTE'])
            print(f"Status byte response: {response.hex() if response else 'None'}")
        except Exception as e:
            print(f"Read test failed: {e}")
        
        bridge.disconnect()
        return True
    return False


def program_sic450(config_path=None):
    """
    Program SiC450 with configuration file.
    
    Args:
        config_path: Path to .sicConfig file (defaults to KX50 config)
    """
    if config_path is None:
        config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V8_Jul15a.sicConfig"
    
    bridge = VishayComBridge(i2c_address=0x14)
    
    if bridge.connect():
        try:
            bridge.program_from_file(config_path)
            return True
        except Exception as e:
            print(f"Programming failed: {e}")
            return False
        finally:
            bridge.disconnect()
    return False


if __name__ == "__main__":
    print("Vishay Com Bridge Test")
    print("=" * 50)
    
    # First test connection
    if test_connection():
        print("\nConnection test passed!")
        
        # Ask if user wants to program
        response = input("\nProgram SiC450 with default config? (y/n): ")
        if response.lower() == 'y':
            program_sic450()
    else:
        print("\nConnection test failed!")
