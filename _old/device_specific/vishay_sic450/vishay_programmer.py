"""
Vishay Com Bridge - SiC450 PMBus Programming Module
====================================================
Direct I2C/PMBus communication with Vishay Com Bridge USB device.

Protocol (Discovered):
- Alt Setting 2 required
- Command 0x11: I2C Write+Read  [0x11, addr, write_len, read_len, ...data...]
- Command 0x12: I2C Read only   [0x12, addr, length]
- Command 0x13: Combined operation
- Response: [cmd, status, ...data...] where status 0x00 = success

USB Device: VID 0x205F, PID 0x0001
"""

import ctypes
import libusb
import time
import yaml
from pathlib import Path

# USB constants
VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02

# Default I2C address for SiC450
DEFAULT_I2C_ADDR = 0x14

# PMBus command codes
PMBUS_CMD = {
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
    'VOUT_OV_FAULT_LIMIT': 0x40,
    'VOUT_OV_FAULT_RESPONSE': 0x41,
    'VOUT_OV_WARN_LIMIT': 0x42,
    'VOUT_UV_WARN_LIMIT': 0x43,
    'VOUT_UV_FAULT_LIMIT': 0x44,
    'VOUT_UV_FAULT_RESPONSE': 0x45,
    'IOUT_OC_FAULT_LIMIT': 0x46,
    'IOUT_OC_FAULT_RESPONSE': 0x47,
    'IOUT_OC_WARN_LIMIT': 0x4A,
    'OT_FAULT_LIMIT': 0x4F,
    'OT_FAULT_RESPONSE': 0x50,
    'OT_WARN_LIMIT': 0x51,
    'VIN_OV_FAULT_LIMIT': 0x55,
    'VIN_OV_FAULT_RESPONSE': 0x56,
    'VIN_UV_WARN_LIMIT': 0x58,
    'IIN_OC_WARN_LIMIT': 0x5D,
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
}

# Register sizes (1 = byte, 2 = word)
PMBUS_REG_SIZE = {
    'OPERATION': 1, 'ON_OFF_CONFIG': 1, 'CLEAR_FAULTS': 0, 'WRITE_PROTECT': 1,
    'STORE_USER_ALL': 0, 'RESTORE_USER_ALL': 0, 'VOUT_MODE': 1,
    'VOUT_COMMAND': 2, 'VOUT_MAX': 2, 'VOUT_MARGIN_HIGH': 2, 'VOUT_MARGIN_LOW': 2,
    'VOUT_TRANSITION_RATE': 2, 'VOUT_SCALE_LOOP': 2, 'FREQUENCY_SWITCH': 2,
    'VIN_ON': 2, 'VIN_OFF': 2, 'INTERLEAVE': 2,
    'VOUT_OV_FAULT_LIMIT': 2, 'VOUT_OV_FAULT_RESPONSE': 1, 'VOUT_OV_WARN_LIMIT': 2,
    'VOUT_UV_WARN_LIMIT': 2, 'VOUT_UV_FAULT_LIMIT': 2, 'VOUT_UV_FAULT_RESPONSE': 1,
    'IOUT_OC_FAULT_LIMIT': 2, 'IOUT_OC_FAULT_RESPONSE': 1, 'IOUT_OC_WARN_LIMIT': 2,
    'OT_FAULT_LIMIT': 2, 'OT_FAULT_RESPONSE': 1, 'OT_WARN_LIMIT': 2,
    'VIN_OV_FAULT_LIMIT': 2, 'VIN_OV_FAULT_RESPONSE': 1, 'VIN_UV_WARN_LIMIT': 2,
    'IIN_OC_WARN_LIMIT': 2, 'POWER_GOOD_ON': 2, 'POWER_GOOD_OFF': 2,
    'TON_DELAY': 2, 'TON_RISE': 2, 'TOFF_DELAY': 2, 'TOFF_FALL': 2,
    'STATUS_BYTE': 1, 'STATUS_WORD': 2, 'MFR_REVISION': 2, 'MFR_OP_MODE': 1,
}


class VishayComBridge:
    """
    Vishay Com Bridge USB-to-I2C interface for PMBus programming.
    
    Usage:
        bridge = VishayComBridge()
        if bridge.connect():
            bridge.program_from_file("config.sicConfig")
            bridge.disconnect()
    """
    
    def __init__(self, i2c_address=DEFAULT_I2C_ADDR):
        self.i2c_address = i2c_address
        self.ctx = None
        self.handle = None
        self.connected = False
        self.callback = None  # For GUI progress updates
        
    def set_callback(self, callback):
        """Set callback function for progress updates: callback(message, progress_percent)"""
        self.callback = callback
        
    def _log(self, message, progress=None):
        """Log message and optionally update progress."""
        print(message)
        if self.callback:
            self.callback(message, progress)
    
    def connect(self):
        """Connect to the Vishay Com Bridge USB device."""
        try:
            self._log("Connecting to Vishay Com Bridge...")
            
            # Initialize libusb
            self.ctx = ctypes.POINTER(libusb.context)()
            result = libusb.init(ctypes.byref(self.ctx))
            if result < 0:
                raise Exception(f"Failed to initialize USB: error {result}")
            
            # Open device
            self.handle = libusb.open_device_with_vid_pid(self.ctx, VISHAY_VID, VISHAY_PID)
            if not self.handle:
                raise Exception("Vishay Com Bridge not found! Is it plugged in?")
            
            # Claim interface
            result = libusb.claim_interface(self.handle, 0)
            if result < 0:
                raise Exception(f"Failed to claim USB interface: error {result}")
            
            # CRITICAL: Set alt setting 2 (required for communication)
            result = libusb.set_interface_alt_setting(self.handle, 0, 2)
            if result < 0:
                raise Exception(f"Failed to set alt setting: error {result}")
            
            self.connected = True
            self._log("✓ Connected to Vishay Com Bridge", 5)
            return True
            
        except Exception as e:
            self._log(f"✗ Connection failed: {e}")
            self.disconnect()
            return False
    
    def disconnect(self):
        """Disconnect from the USB device."""
        if self.handle:
            try:
                libusb.release_interface(self.handle, 0)
                libusb.close(self.handle)
            except:
                pass
            self.handle = None
        if self.ctx:
            try:
                libusb.exit(self.ctx)
            except:
                pass
            self.ctx = None
        self.connected = False
    
    def _transfer(self, data, timeout=1000):
        """Send data and receive response."""
        if not self.connected:
            return None
            
        buf_out = (ctypes.c_ubyte * len(data))(*data)
        transferred = ctypes.c_int()
        
        # Send
        result = libusb.bulk_transfer(
            self.handle, EP_OUT, buf_out, len(data),
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        # Receive
        buf_in = (ctypes.c_ubyte * 64)()
        result = libusb.bulk_transfer(
            self.handle, EP_IN, buf_in, 64,
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        return bytes(buf_in[:transferred.value])
    
    def i2c_write(self, data):
        """
        Write data to the I2C device.
        
        Args:
            data: List of bytes to write (including PMBus command)
        
        Returns:
            True on success, False on failure
        """
        # Protocol: [0x11, addr, write_len, read_len=0, ...data...]
        cmd = [0x11, self.i2c_address, len(data), 0x00] + list(data)
        resp = self._transfer(cmd)
        
        if resp and len(resp) >= 2:
            # Check for success (status byte 0x00)
            if resp[1] == 0x00:
                return True
            # 0xD0 also indicates success for write-only
            if resp[1] == 0xD0 or (len(resp) == 2 and resp[1] != 0xC9):
                return True
        return False
    
    def i2c_read(self, cmd_byte, read_len=1):
        """
        Write command and read response from I2C device.
        
        Args:
            cmd_byte: PMBus command byte
            read_len: Number of bytes to read
        
        Returns:
            Bytes read, or None on failure
        """
        # Protocol: [0x11, addr, write_len=1, read_len, cmd_byte]
        cmd = [0x11, self.i2c_address, 0x01, read_len, cmd_byte]
        resp = self._transfer(cmd)
        
        if resp and len(resp) >= 2 and resp[1] == 0x00:
            # Data starts at byte 2
            return resp[2:2+read_len] if len(resp) >= 2+read_len else None
        return None
    
    def check_device_present(self):
        """Check if the SiC450 device is present on the I2C bus."""
        self._log(f"Checking for device at I2C address 0x{self.i2c_address:02X}...")
        
        # Try to read STATUS_BYTE
        data = self.i2c_read(PMBUS_CMD['STATUS_BYTE'], 1)
        
        if data is not None:
            self._log(f"✓ Device found! STATUS_BYTE = 0x{data[0]:02X}", 10)
            return True
        else:
            self._log("✗ No device response - is the board connected?")
            return False
    
    def pmbus_write_byte(self, cmd, value):
        """Write a single byte to PMBus register."""
        return self.i2c_write([cmd, value])
    
    def pmbus_write_word(self, cmd, value):
        """Write a word (2 bytes, little-endian) to PMBus register."""
        lo = value & 0xFF
        hi = (value >> 8) & 0xFF
        return self.i2c_write([cmd, lo, hi])
    
    def pmbus_read_byte(self, cmd):
        """Read a single byte from PMBus register."""
        data = self.i2c_read(cmd, 1)
        return data[0] if data else None
    
    def pmbus_read_word(self, cmd):
        """Read a word (2 bytes) from PMBus register."""
        data = self.i2c_read(cmd, 2)
        if data and len(data) >= 2:
            return data[0] | (data[1] << 8)
        return None
    
    def clear_faults(self):
        """Clear all faults."""
        self._log("  Clearing faults...")
        # CLEAR_FAULTS is a send-byte command (no data)
        return self.i2c_write([PMBUS_CMD['CLEAR_FAULTS']])
    
    def store_to_nvm(self):
        """Store all settings to non-volatile memory."""
        self._log("  Storing to NVM (please wait)...")
        success = self.i2c_write([PMBUS_CMD['STORE_USER_ALL']])
        if success:
            time.sleep(0.5)  # NVM write takes time
        return success
    
    def parse_config_file(self, config_path):
        """
        Parse a .sicConfig file (YAML format).
        
        Returns:
            Dict of register_name: value
        """
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        sources = config.get('Sources', [])
        registers = {}
        
        for item in sources:
            if isinstance(item, dict):
                for key, val in item.items():
                    # Parse hex string like "0x88" or "0x019A"
                    if isinstance(val, str) and val.startswith('0x'):
                        registers[key] = int(val, 16)
                    elif isinstance(val, int):
                        registers[key] = val
        
        return registers
    
    def program_registers(self, registers, progress_start=20, progress_end=80):
        """
        Program all registers from config.
        
        Args:
            registers: Dict of register_name: value
            progress_start/end: Progress bar range
        """
        total = len(registers)
        success_count = 0
        fail_count = 0
        
        for i, (reg_name, value) in enumerate(registers.items()):
            progress = progress_start + (progress_end - progress_start) * i // total
            
            if reg_name in PMBUS_CMD:
                cmd = PMBUS_CMD[reg_name]
                size = PMBUS_REG_SIZE.get(reg_name, 2 if value > 0xFF else 1)
                
                if size == 0:
                    # Send-byte command (no data)
                    success = self.i2c_write([cmd])
                elif size == 1:
                    self._log(f"  {reg_name} = 0x{value:02X}", progress)
                    success = self.pmbus_write_byte(cmd, value)
                else:
                    self._log(f"  {reg_name} = 0x{value:04X}", progress)
                    success = self.pmbus_write_word(cmd, value)
                
                if success:
                    success_count += 1
                else:
                    fail_count += 1
                    self._log(f"    ✗ Write failed!")
                
                time.sleep(0.01)  # Small delay between writes
            else:
                self._log(f"  Skipping unknown register: {reg_name}")
        
        return success_count, fail_count
    
    def program_from_file(self, config_path):
        """
        Full programming sequence from .sicConfig file.
        
        Steps:
        1. Check device present
        2. Disable write protection
        3. Program all registers
        4. Clear faults
        5. Store to NVM
        
        Args:
            config_path: Path to .sicConfig file
        
        Returns:
            True on success, False on failure
        """
        if not self.connected:
            self._log("✗ Not connected to Vishay Com Bridge")
            return False
        
        self._log("=" * 50)
        self._log("SiC450 Programming Started")
        self._log("=" * 50)
        
        # Step 1: Check device
        if not self.check_device_present():
            self._log("\n✗ Programming aborted - no device found")
            return False
        
        # Step 2: Load config
        self._log(f"\nLoading config: {Path(config_path).name}", 15)
        try:
            registers = self.parse_config_file(config_path)
            self._log(f"  Found {len(registers)} register values")
        except Exception as e:
            self._log(f"✗ Failed to load config: {e}")
            return False
        
        # Step 3: Disable write protection
        self._log("\nDisabling write protection...", 18)
        if not self.pmbus_write_byte(PMBUS_CMD['WRITE_PROTECT'], 0x00):
            self._log("  Warning: Could not disable write protection")
        time.sleep(0.05)
        
        # Step 4: Program registers
        self._log("\nProgramming registers...")
        success, fail = self.program_registers(registers)
        self._log(f"\n  Programmed: {success} OK, {fail} failed", 85)
        
        # Step 5: Clear faults
        self._log("\nFinalizing...", 90)
        self.clear_faults()
        time.sleep(0.05)
        
        # Step 6: Store to NVM
        self._log("\nStoring to NVM...", 95)
        if not self.store_to_nvm():
            self._log("  Warning: NVM store may have failed")
        
        self._log("\n" + "=" * 50)
        self._log("✓ Programming Complete!", 100)
        self._log("=" * 50)
        
        return fail == 0


def check_bridge_connected():
    """Quick check if Vishay Com Bridge is connected."""
    ctx = ctypes.POINTER(libusb.context)()
    libusb.init(ctypes.byref(ctx))
    handle = libusb.open_device_with_vid_pid(ctx, VISHAY_VID, VISHAY_PID)
    connected = handle is not None
    if handle:
        libusb.close(handle)
    libusb.exit(ctx)
    return connected


def program_sic450(config_path=None, i2c_address=0x14, callback=None):
    """
    High-level function to program SiC450.
    
    Args:
        config_path: Path to .sicConfig file
        i2c_address: I2C address of device (default 0x14)
        callback: Optional callback(message, progress) for GUI
    
    Returns:
        True on success, False on failure
    """
    if config_path is None:
        config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V8_Jul15a.sicConfig"
    
    bridge = VishayComBridge(i2c_address)
    if callback:
        bridge.set_callback(callback)
    
    try:
        if not bridge.connect():
            return False
        return bridge.program_from_file(config_path)
    finally:
        bridge.disconnect()


# =============================================================================
# CLI Interface
# =============================================================================

if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("Vishay Com Bridge - SiC450 PMBus Programmer")
    print("=" * 60)
    
    # Check if bridge is connected
    if not check_bridge_connected():
        print("\n✗ Vishay Com Bridge not found!")
        print("  Please connect the USB device and try again.")
        sys.exit(1)
    
    print("\n✓ Vishay Com Bridge detected")
    
    # Default config path
    config_path = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES\KX50_SiC450_0V8_Jul15a.sicConfig"
    
    # Allow override from command line
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    
    print(f"\nConfig file: {config_path}")
    
    if not Path(config_path).exists():
        print(f"✗ Config file not found!")
        sys.exit(1)
    
    # Ask for confirmation
    response = input("\nProgram SiC450? (y/n): ")
    if response.lower() != 'y':
        print("Aborted.")
        sys.exit(0)
    
    # Program
    success = program_sic450(config_path)
    sys.exit(0 if success else 1)
