"""
Vishay SiC450 Programmer Module - v3
- Fixed reconnection issue
- Added .sicConfig file loading
- Added Clear Faults and Store User All commands
"""
import ctypes
import time
import os
import re
from typing import Optional, Tuple, List, Dict

# Constants
DLL_PATH = r'C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll'
VID = 0x205F  # Vishay
PID = 0x0001  # Com Bridge

# USB Endpoints and Settings
EP_OUT = 0x02
EP_IN = 0x81
ALT_SETTING = 2
TIMEOUT_MS = 1000

# Commands
CMD_PMBUS_READ = 0x10   # PMBus read command
CMD_PMBUS_WRITE = 0x20  # PMBus write command (to verify)

# PMBus Standard Commands
REG_PAGE = 0x00
REG_OPERATION = 0x01
REG_ON_OFF_CONFIG = 0x02
REG_CLEAR_FAULTS = 0x03
REG_WRITE_PROTECT = 0x10
REG_STORE_USER_ALL = 0x15  # Store configuration to user memory
REG_RESTORE_USER_ALL = 0x16
REG_VOUT_MODE = 0x20
REG_VOUT_COMMAND = 0x21
REG_VOUT_MAX = 0x24
REG_VOUT_MARGIN_HIGH = 0x25
REG_VOUT_MARGIN_LOW = 0x26
REG_VOUT_SCALE_LOOP = 0x29
REG_VOUT_TRANSITION_RATE = 0x27
REG_STATUS_BYTE = 0x78
REG_STATUS_WORD = 0x79
REG_STATUS_VOUT = 0x7A
REG_STATUS_IOUT = 0x7B
REG_READ_VIN = 0x88
REG_READ_VOUT = 0x8B
REG_READ_IOUT = 0x8C
REG_READ_TEMP = 0x8D
REG_READ_POUT = 0x96

# Global libusb instance (singleton pattern to avoid re-init issues)
_lib = None
_ctx = None

def _get_lib():
    """Get or create libusb instance"""
    global _lib, _ctx
    
    if _lib is None:
        _lib = ctypes.CDLL(DLL_PATH)
        
        class ctx_t(ctypes.Structure): pass
        class handle_t(ctypes.Structure): pass
        
        _lib.ctx_t = ctx_t
        _lib.handle_t = handle_t
        
        # Function prototypes
        _lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.POINTER(ctx_t))]
        _lib.libusb_init.restype = ctypes.c_int
        _lib.libusb_exit.argtypes = [ctypes.POINTER(ctx_t)]
        _lib.libusb_open_device_with_vid_pid.argtypes = [ctypes.POINTER(ctx_t), ctypes.c_uint16, ctypes.c_uint16]
        _lib.libusb_open_device_with_vid_pid.restype = ctypes.POINTER(handle_t)
        _lib.libusb_close.argtypes = [ctypes.POINTER(handle_t)]
        _lib.libusb_claim_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
        _lib.libusb_claim_interface.restype = ctypes.c_int
        _lib.libusb_release_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
        _lib.libusb_release_interface.restype = ctypes.c_int
        _lib.libusb_set_interface_alt_setting.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int, ctypes.c_int]
        _lib.libusb_set_interface_alt_setting.restype = ctypes.c_int
        _lib.libusb_bulk_transfer.argtypes = [
            ctypes.POINTER(handle_t), ctypes.c_uint8,
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int,
            ctypes.POINTER(ctypes.c_int), ctypes.c_uint
        ]
        _lib.libusb_bulk_transfer.restype = ctypes.c_int
        
        # Initialize context once
        _ctx = ctypes.POINTER(_lib.ctx_t)()
        _lib.libusb_init(ctypes.byref(_ctx))
    
    return _lib, _ctx


class VishayComBridge:
    """Low-level USB communication with Vishay Com Bridge"""
    
    def __init__(self):
        self.lib, self.ctx = _get_lib()
        self.handle = None
        self._connected = False
    
    def connect(self) -> bool:
        """Connect to Vishay Com Bridge"""
        # Always disconnect first to ensure clean state
        self.disconnect()
        
        self.handle = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
        if not self.handle:
            return False
        
        # Claim interface
        result = self.lib.libusb_claim_interface(self.handle, 0)
        if result != 0:
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        
        # Set Alt Setting 2 (required for communication)
        result = self.lib.libusb_set_interface_alt_setting(self.handle, 0, ALT_SETTING)
        if result != 0:
            self.lib.libusb_release_interface(self.handle, 0)
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        
        self._connected = True
        return True
    
    def disconnect(self):
        """Disconnect from device - properly release all resources"""
        if self.handle:
            try:
                self.lib.libusb_release_interface(self.handle, 0)
            except:
                pass
            try:
                self.lib.libusb_close(self.handle)
            except:
                pass
            self.handle = None
        self._connected = False
    
    @property
    def connected(self) -> bool:
        return self._connected and self.handle is not None
    
    def transfer(self, data: List[int], timeout: int = TIMEOUT_MS) -> Optional[bytes]:
        """Send command and receive response"""
        if not self.handle:
            return None
        
        # Send
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_OUT, buf, len(data),
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        # Receive
        rbuf = (ctypes.c_uint8 * 64)()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_IN, rbuf, 64,
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        return bytes(rbuf[:transferred.value])
    
    def send_only(self, data: List[int], timeout: int = TIMEOUT_MS) -> bool:
        """Send command without waiting for response"""
        if not self.handle:
            return False
        
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_OUT, buf, len(data),
            ctypes.byref(transferred), timeout
        )
        return result == 0


class SiC450:
    """Interface to Vishay SiC450 Power Module"""
    
    def __init__(self, i2c_addr: int = 0x14):
        self.bridge = VishayComBridge()
        self.i2c_addr = i2c_addr
        self._connected = False
    
    @property
    def connected(self) -> bool:
        return self._connected and self.bridge.connected
    
    def connect(self) -> Tuple[bool, str]:
        """Connect to SiC450 via Com Bridge"""
        if not self.bridge.connect():
            return False, "Failed to connect to Vishay Com Bridge. Is PowerUP closed?"
        
        # Verify communication by reading STATUS_BYTE
        status = self.read_byte(REG_STATUS_BYTE)
        if status is None:
            self.bridge.disconnect()
            return False, "Com Bridge connected but SiC450 not responding"
        
        self._connected = True
        return True, f"Connected to SiC450 @ 0x{self.i2c_addr:02X}"
    
    def disconnect(self):
        """Disconnect from device"""
        self.bridge.disconnect()
        self._connected = False
    
    def read_byte(self, reg: int) -> Optional[int]:
        """Read single byte from PMBus register"""
        resp = self.bridge.transfer([CMD_PMBUS_READ, self.i2c_addr, 0x01, 0x01, reg])
        if resp and len(resp) >= 2:
            return resp[-1]
        return None
    
    def read_word(self, reg: int) -> Optional[int]:
        """Read word (2 bytes, little-endian) from PMBus register"""
        resp = self.bridge.transfer([CMD_PMBUS_READ, self.i2c_addr, 0x01, 0x02, reg])
        if resp and len(resp) >= 3:
            low = resp[-2]
            high = resp[-1]
            return (high << 8) | low
        return None
    
    def write_byte(self, reg: int, value: int) -> bool:
        """Write single byte to PMBus register"""
        # Try command 0x20 for write
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x02, 0x00, reg, value])
        if resp and len(resp) >= 1:
            return resp[0] == CMD_PMBUS_WRITE  # Check echo
        return False
    
    def write_word(self, reg: int, value: int) -> bool:
        """Write word to PMBus register (little-endian)"""
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x03, 0x00, reg, low, high])
        if resp and len(resp) >= 1:
            return resp[0] == CMD_PMBUS_WRITE
        return False
    
    def send_command(self, cmd: int) -> bool:
        """Send a command with no data (like CLEAR_FAULTS, STORE_USER_ALL)"""
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x01, 0x00, cmd])
        if resp and len(resp) >= 1:
            return resp[0] == CMD_PMBUS_WRITE
        return False
    
    def get_vout_exponent(self) -> int:
        """Get voltage exponent from VOUT_MODE"""
        mode = self.read_byte(REG_VOUT_MODE)
        if mode is None:
            return -9  # Default
        exp = mode & 0x1F
        if exp > 15:
            exp = exp - 32
        return exp
    
    def voltage_to_raw(self, voltage: float) -> int:
        """Convert voltage to raw register value"""
        exp = self.get_vout_exponent()
        return int(voltage / (2 ** exp))
    
    def raw_to_voltage(self, raw: int) -> float:
        """Convert raw register value to voltage"""
        exp = self.get_vout_exponent()
        return raw * (2 ** exp)
    
    def read_voltage(self) -> Optional[float]:
        """Read output voltage in volts"""
        raw = self.read_word(REG_READ_VOUT)
        if raw is None:
            return None
        return self.raw_to_voltage(raw)
    
    def read_current(self) -> Optional[float]:
        """Read output current in amps (Linear11 format)"""
        raw = self.read_word(REG_READ_IOUT)
        if raw is None:
            return None
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def read_temperature(self) -> Optional[float]:
        """Read temperature in Celsius"""
        raw = self.read_word(REG_READ_TEMP)
        if raw is None:
            return None
        return float(raw)
    
    def read_vin(self) -> Optional[float]:
        """Read input voltage"""
        raw = self.read_word(REG_READ_VIN)
        if raw is None:
            return None
        # Linear11 format
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def read_pout(self) -> Optional[float]:
        """Read output power"""
        raw = self.read_word(REG_READ_POUT)
        if raw is None:
            return None
        # Linear11 format
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def get_status(self) -> Dict:
        """Get comprehensive status"""
        return {
            'status_byte': self.read_byte(REG_STATUS_BYTE),
            'status_word': self.read_word(REG_STATUS_WORD),
            'status_vout': self.read_byte(REG_STATUS_VOUT),
            'status_iout': self.read_byte(REG_STATUS_IOUT),
            'operation': self.read_byte(REG_OPERATION),
            'output_on': bool(self.read_byte(REG_OPERATION) and (self.read_byte(REG_OPERATION) & 0x80)),
            'vin': self.read_vin(),
            'voltage': self.read_voltage(),
            'current': self.read_current(),
            'temperature': self.read_temperature(),
            'power': self.read_pout(),
        }
    
    # ==========================================================================
    # Configuration Commands
    # ==========================================================================
    
    def clear_faults(self) -> bool:
        """Clear all fault flags (PMBus CLEAR_FAULTS command)"""
        return self.send_command(REG_CLEAR_FAULTS)
    
    def store_user_all(self) -> bool:
        """Store current configuration to user memory (non-volatile)"""
        # STORE_USER_ALL is a send-byte command
        return self.send_command(REG_STORE_USER_ALL)
    
    def restore_user_all(self) -> bool:
        """Restore configuration from user memory"""
        return self.send_command(REG_RESTORE_USER_ALL)
    
    def set_vout_command(self, voltage: float) -> bool:
        """Set VOUT_COMMAND register"""
        raw = self.voltage_to_raw(voltage)
        return self.write_word(REG_VOUT_COMMAND, raw)
    
    def set_vout_max(self, voltage: float) -> bool:
        """Set VOUT_MAX register"""
        raw = self.voltage_to_raw(voltage)
        return self.write_word(REG_VOUT_MAX, raw)
    
    def set_vout_margin_high(self, voltage: float) -> bool:
        """Set VOUT_MARGIN_HIGH register"""
        raw = self.voltage_to_raw(voltage)
        return self.write_word(REG_VOUT_MARGIN_HIGH, raw)
    
    def set_vout_margin_low(self, voltage: float) -> bool:
        """Set VOUT_MARGIN_LOW register"""
        raw = self.voltage_to_raw(voltage)
        return self.write_word(REG_VOUT_MARGIN_LOW, raw)
    
    def get_config_snapshot(self) -> Dict:
        """Get current configuration values"""
        return {
            'vout_command': self.raw_to_voltage(self.read_word(REG_VOUT_COMMAND) or 0),
            'vout_max': self.raw_to_voltage(self.read_word(REG_VOUT_MAX) or 0),
            'vout_margin_high': self.raw_to_voltage(self.read_word(REG_VOUT_MARGIN_HIGH) or 0),
            'vout_margin_low': self.raw_to_voltage(self.read_word(REG_VOUT_MARGIN_LOW) or 0),
            'vout_scale_loop': self.read_byte(REG_VOUT_SCALE_LOOP),
            'on_off_config': self.read_byte(REG_ON_OFF_CONFIG),
            'operation': self.read_byte(REG_OPERATION),
        }


class SiCConfigParser:
    """Parse .sicConfig files from Vishay PowerUP"""
    
    @staticmethod
    def parse_file(filepath: str) -> Dict:
        """Parse a .sicConfig file and return register settings"""
        config = {
            'registers': {},
            'metadata': {}
        }
        
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Config file not found: {filepath}")
        
        with open(filepath, 'r') as f:
            content = f.read()
        
        # .sicConfig files are typically XML or key-value format
        # Let's try to detect the format
        
        if content.strip().startswith('<?xml') or content.strip().startswith('<'):
            # XML format
            config = SiCConfigParser._parse_xml(content)
        else:
            # Try key-value format
            config = SiCConfigParser._parse_keyvalue(content)
        
        return config
    
    @staticmethod
    def _parse_xml(content: str) -> Dict:
        """Parse XML format sicConfig"""
        import xml.etree.ElementTree as ET
        
        config = {'registers': {}, 'metadata': {}}
        
        try:
            root = ET.fromstring(content)
            
            # Look for register elements
            for elem in root.iter():
                # Common patterns in sicConfig files
                if 'register' in elem.tag.lower() or 'reg' in elem.tag.lower():
                    addr = elem.get('address') or elem.get('addr') or elem.get('cmd')
                    value = elem.get('value') or elem.get('data') or elem.text
                    if addr and value:
                        try:
                            addr_int = int(addr, 16) if addr.startswith('0x') else int(addr)
                            val_int = int(value, 16) if value.startswith('0x') else int(value)
                            config['registers'][addr_int] = val_int
                        except:
                            pass
                
                # Look for voltage settings
                if 'vout' in elem.tag.lower():
                    try:
                        config['metadata']['vout'] = float(elem.text or elem.get('value', '0'))
                    except:
                        pass
        except ET.ParseError:
            pass
        
        return config
    
    @staticmethod
    def _parse_keyvalue(content: str) -> Dict:
        """Parse key-value format sicConfig"""
        config = {'registers': {}, 'metadata': {}}
        
        # Common patterns: "REGISTER_NAME = VALUE" or "0xADDR = 0xVALUE"
        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('//'):
                continue
            
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                # Try to match register patterns
                reg_match = re.match(r'(?:0x)?([0-9A-Fa-f]+)', key)
                val_match = re.match(r'(?:0x)?([0-9A-Fa-f]+)', value)
                
                if reg_match and val_match:
                    try:
                        addr = int(reg_match.group(1), 16)
                        val = int(val_match.group(1), 16)
                        config['registers'][addr] = val
                    except:
                        pass
                else:
                    config['metadata'][key] = value
        
        return config


class VishayProgrammer:
    """High-level programmer interface for GUI integration"""
    
    def __init__(self, i2c_addr: int = 0x14):
        self.sic450 = None
        self.i2c_addr = i2c_addr
        self.config = {}
        self._log_callback = None
    
    def set_log_callback(self, callback):
        """Set callback for logging"""
        self._log_callback = callback
    
    def log(self, msg: str):
        """Log a message"""
        if self._log_callback:
            self._log_callback(msg)
        else:
            print(msg)
    
    def detect_device(self) -> Tuple[bool, str]:
        """Detect and connect to SiC450"""
        # Always create fresh instance
        if self.sic450:
            self.sic450.disconnect()
        
        self.sic450 = SiC450(self.i2c_addr)
        success, msg = self.sic450.connect()
        if not success:
            self.sic450 = None
        return success, msg
    
    def disconnect(self):
        """Disconnect from device"""
        if self.sic450:
            self.sic450.disconnect()
            self.sic450 = None
    
    def is_connected(self) -> bool:
        """Check if connected"""
        return self.sic450 is not None and self.sic450.connected
    
    def get_device_info(self) -> Dict:
        """Get device information"""
        if not self.is_connected():
            return {}
        
        return {
            'i2c_address': f"0x{self.i2c_addr:02X}",
            'status': self.sic450.get_status(),
            'config': self.sic450.get_config_snapshot(),
        }
    
    def load_config_file(self, filepath: str) -> Tuple[bool, str]:
        """Load and parse a .sicConfig file"""
        try:
            self.config = SiCConfigParser.parse_file(filepath)
            reg_count = len(self.config.get('registers', {}))
            return True, f"Loaded config with {reg_count} register settings"
        except Exception as e:
            return False, f"Failed to load config: {e}"
    
    def program_config(self) -> Tuple[bool, str]:
        """Program the loaded configuration to the device"""
        if not self.is_connected():
            return False, "Not connected"
        
        if not self.config or not self.config.get('registers'):
            return False, "No configuration loaded"
        
        errors = []
        success_count = 0
        
        for reg, value in self.config['registers'].items():
            # Determine if byte or word based on value size
            if value > 255:
                result = self.sic450.write_word(reg, value)
            else:
                result = self.sic450.write_byte(reg, value)
            
            if result:
                success_count += 1
                self.log(f"  Wrote 0x{value:04X} to reg 0x{reg:02X}")
            else:
                errors.append(f"Failed to write reg 0x{reg:02X}")
        
        if errors:
            return False, f"Programmed {success_count} registers, {len(errors)} failed"
        return True, f"Successfully programmed {success_count} registers"
    
    def clear_faults(self) -> Tuple[bool, str]:
        """Clear all faults"""
        if not self.is_connected():
            return False, "Not connected"
        
        if self.sic450.clear_faults():
            time.sleep(0.1)  # Allow time for faults to clear
            return True, "Faults cleared"
        return False, "Failed to clear faults"
    
    def store_user_all(self) -> Tuple[bool, str]:
        """Store configuration to non-volatile memory"""
        if not self.is_connected():
            return False, "Not connected"
        
        self.log("Storing configuration to NVM...")
        if self.sic450.store_user_all():
            # Store operation takes time
            time.sleep(1.0)
            return True, "Configuration stored to user memory"
        return False, "Failed to store configuration"
    
    def program_voltage(self, voltage: float) -> Tuple[bool, str]:
        """Program output voltage"""
        if not self.is_connected():
            return False, "Not connected"
        
        if self.sic450.set_vout_command(voltage):
            time.sleep(0.1)
            actual = self.sic450.read_voltage()
            if actual:
                return True, f"Set to {voltage}V, reading {actual:.4f}V"
            return True, f"Set to {voltage}V"
        return False, "Write failed"
    
    def verify_voltage(self, expected: float, tolerance: float = 0.05) -> Tuple[bool, str]:
        """Verify output voltage is within tolerance"""
        if not self.is_connected():
            return False, "Not connected"
        
        actual = self.sic450.read_voltage()
        if actual is None:
            return False, "Could not read voltage"
        
        diff = abs(actual - expected)
        if diff <= tolerance:
            return True, f"Voltage OK: {actual:.4f}V (expected {expected}V ±{tolerance}V)"
        return False, f"Voltage OUT OF SPEC: {actual:.4f}V (expected {expected}V ±{tolerance}V)"
    
    def run_full_programming_sequence(self, config_file: str, 
                                       progress_callback=None) -> Tuple[bool, str]:
        """
        Run the complete programming sequence:
        1. Load config file
        2. Program registers
        3. Clear faults
        4. Store to user memory
        """
        steps = [
            ("Loading config file", lambda: self.load_config_file(config_file)),
            ("Programming registers", lambda: self.program_config()),
            ("Clearing faults", lambda: self.clear_faults()),
            ("Storing to user memory", lambda: self.store_user_all()),
        ]
        
        for i, (step_name, step_func) in enumerate(steps):
            if progress_callback:
                progress_callback(i, len(steps), step_name)
            
            self.log(f"Step {i+1}: {step_name}...")
            success, msg = step_func()
            self.log(f"  Result: {msg}")
            
            if not success:
                return False, f"Failed at step '{step_name}': {msg}"
        
        if progress_callback:
            progress_callback(len(steps), len(steps), "Complete")
        
        return True, "Programming sequence completed successfully"


# Test function
def test_connection():
    """Test the connection and read registers"""
    programmer = VishayProgrammer(0x14)
    
    print("Test 1: Initial connection")
    success, msg = programmer.detect_device()
    print(f"  {msg}")
    
    if success:
        info = programmer.get_device_info()
        status = info['status']
        print(f"  Voltage: {status['voltage']:.4f}V" if status['voltage'] else "  Voltage: N/A")
        print(f"  Vin: {status['vin']:.2f}V" if status['vin'] else "  Vin: N/A")
        print(f"  Current: {status['current']:.3f}A" if status['current'] else "  Current: N/A")
        print(f"  Temp: {status['temperature']}°C" if status['temperature'] else "  Temp: N/A")
        
        print("\nTest 2: Disconnect and reconnect")
        programmer.disconnect()
        print("  Disconnected")
        
        success, msg = programmer.detect_device()
        print(f"  Reconnect: {msg}")
        
        if success:
            v = programmer.sic450.read_voltage()
            print(f"  Voltage after reconnect: {v:.4f}V" if v else "  Voltage: N/A")
        
        programmer.disconnect()
    
    return success


if __name__ == "__main__":
    test_connection()
