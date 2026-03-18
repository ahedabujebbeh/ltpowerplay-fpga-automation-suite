"""
Vishay SiC450 Programmer Module - v4
- Fixed reconnection issue
- Proper .sicConfig file parsing (YAML-like format)
- Added Clear Faults and Store User All commands
- Complete programming sequence per test procedure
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
CMD_PMBUS_WRITE = 0x20  # PMBus write command

# PMBus Register Address Map (from SiC450 datasheet)
PMBUS_REGISTERS = {
    'PAGE': 0x00,
    'OPERATION': 0x01,
    'ON_OFF_CONFIG': 0x02,
    'CLEAR_FAULTS': 0x03,
    'WRITE_PROTECT': 0x10,
    'STORE_USER_ALL': 0x15,
    'RESTORE_USER_ALL': 0x16,
    'VOUT_MODE': 0x20,
    'VOUT_COMMAND': 0x21,
    'VOUT_TRIM': 0x22,
    'VOUT_CAL_OFFSET': 0x23,
    'VOUT_MAX': 0x24,
    'VOUT_MARGIN_HIGH': 0x25,
    'VOUT_MARGIN_LOW': 0x26,
    'VOUT_TRANSITION_RATE': 0x27,
    'VOUT_DROOP': 0x28,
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
    'STATUS_MFR_SPECIFIC': 0x80,
    'READ_VIN': 0x88,
    'READ_VOUT': 0x8B,
    'READ_IOUT': 0x8C,
    'READ_TEMPERATURE_1': 0x8D,
    'READ_POUT': 0x96,
    'MFR_ID': 0x99,
    'MFR_MODEL': 0x9A,
    'MFR_REVISION': 0x9B,
    'MFR_OP_MODE': 0xD0,
    'VOUT_OV_FAULT_LIMIT': 0x40,
    'VOUT_OV_FAULT_RESPONSE': 0x41,
    'VOUT_OV_WARN_LIMIT': 0x42,
    'VOUT_UV_WARN_LIMIT': 0x43,
    'VOUT_UV_FAULT_LIMIT': 0x44,
    'VOUT_UV_FAULT_RESPONSE': 0x45,
}

# Reverse lookup
REGISTER_NAMES = {v: k for k, v in PMBUS_REGISTERS.items()}

# Global libusb instance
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
        self.disconnect()  # Always disconnect first
        
        self.handle = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
        if not self.handle:
            return False
        
        result = self.lib.libusb_claim_interface(self.handle, 0)
        if result != 0:
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        
        result = self.lib.libusb_set_interface_alt_setting(self.handle, 0, ALT_SETTING)
        if result != 0:
            self.lib.libusb_release_interface(self.handle, 0)
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        
        self._connected = True
        return True
    
    def disconnect(self):
        """Disconnect from device"""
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
        
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_OUT, buf, len(data),
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        rbuf = (ctypes.c_uint8 * 64)()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_IN, rbuf, 64,
            ctypes.byref(transferred), timeout
        )
        if result != 0:
            return None
        
        return bytes(rbuf[:transferred.value])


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
        
        status = self.read_byte(PMBUS_REGISTERS['STATUS_BYTE'])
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
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x02, 0x00, reg, value & 0xFF])
        return resp is not None and len(resp) >= 1
    
    def write_word(self, reg: int, value: int) -> bool:
        """Write word to PMBus register (little-endian)"""
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x03, 0x00, reg, low, high])
        return resp is not None and len(resp) >= 1
    
    def send_command(self, cmd: int) -> bool:
        """Send a command with no data"""
        resp = self.bridge.transfer([CMD_PMBUS_WRITE, self.i2c_addr, 0x01, 0x00, cmd])
        return resp is not None and len(resp) >= 1
    
    def get_vout_exponent(self) -> int:
        """Get voltage exponent from VOUT_MODE"""
        mode = self.read_byte(PMBUS_REGISTERS['VOUT_MODE'])
        if mode is None:
            return -9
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
        raw = self.read_word(PMBUS_REGISTERS['READ_VOUT'])
        if raw is None:
            return None
        return self.raw_to_voltage(raw)
    
    def read_current(self) -> Optional[float]:
        """Read output current in amps (Linear11 format)"""
        raw = self.read_word(PMBUS_REGISTERS['READ_IOUT'])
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
        raw = self.read_word(PMBUS_REGISTERS['READ_TEMPERATURE_1'])
        if raw is None:
            return None
        return float(raw)
    
    def read_vin(self) -> Optional[float]:
        """Read input voltage (Linear11)"""
        raw = self.read_word(PMBUS_REGISTERS['READ_VIN'])
        if raw is None:
            return None
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def read_pout(self) -> Optional[float]:
        """Read output power (Linear11)"""
        raw = self.read_word(PMBUS_REGISTERS['READ_POUT'])
        if raw is None:
            return None
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def get_status(self) -> Dict:
        """Get comprehensive status"""
        operation = self.read_byte(PMBUS_REGISTERS['OPERATION'])
        return {
            'status_byte': self.read_byte(PMBUS_REGISTERS['STATUS_BYTE']),
            'status_word': self.read_word(PMBUS_REGISTERS['STATUS_WORD']),
            'status_vout': self.read_byte(PMBUS_REGISTERS['STATUS_VOUT']),
            'status_iout': self.read_byte(PMBUS_REGISTERS['STATUS_IOUT']),
            'operation': operation,
            'output_on': bool(operation and (operation & 0x80)),
            'vin': self.read_vin(),
            'voltage': self.read_voltage(),
            'current': self.read_current(),
            'temperature': self.read_temperature(),
            'power': self.read_pout(),
        }
    
    def clear_faults(self) -> bool:
        """Clear all fault flags"""
        return self.send_command(PMBUS_REGISTERS['CLEAR_FAULTS'])
    
    def store_user_all(self) -> bool:
        """Store configuration to non-volatile memory"""
        return self.send_command(PMBUS_REGISTERS['STORE_USER_ALL'])
    
    def restore_user_all(self) -> bool:
        """Restore configuration from user memory"""
        return self.send_command(PMBUS_REGISTERS['RESTORE_USER_ALL'])
    
    def get_config_snapshot(self) -> Dict:
        """Get current configuration values"""
        vout_cmd = self.read_word(PMBUS_REGISTERS['VOUT_COMMAND'])
        vout_max = self.read_word(PMBUS_REGISTERS['VOUT_MAX'])
        margin_hi = self.read_word(PMBUS_REGISTERS['VOUT_MARGIN_HIGH'])
        margin_lo = self.read_word(PMBUS_REGISTERS['VOUT_MARGIN_LOW'])
        
        return {
            'vout_command': self.raw_to_voltage(vout_cmd) if vout_cmd else None,
            'vout_max': self.raw_to_voltage(vout_max) if vout_max else None,
            'vout_margin_high': self.raw_to_voltage(margin_hi) if margin_hi else None,
            'vout_margin_low': self.raw_to_voltage(margin_lo) if margin_lo else None,
            'vout_scale_loop': self.read_word(PMBUS_REGISTERS['VOUT_SCALE_LOOP']),
            'on_off_config': self.read_byte(PMBUS_REGISTERS['ON_OFF_CONFIG']),
            'operation': self.read_byte(PMBUS_REGISTERS['OPERATION']),
        }


class SiCConfigParser:
    """Parse .sicConfig files from Vishay PowerUP"""
    
    @staticmethod
    def parse_file(filepath: str) -> Dict:
        """Parse a .sicConfig file and return register settings"""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Config file not found: {filepath}")
        
        config = {
            'registers': {},
            'parameters': {},
            'metadata': {}
        }
        
        with open(filepath, 'r') as f:
            content = f.read()
        
        current_section = None
        
        for line in content.split('\n'):
            line = line.rstrip()
            
            # Skip empty lines
            if not line.strip():
                continue
            
            # Detect section headers
            if line.strip().endswith(':') and not line.startswith(' ') and not line.startswith('-'):
                current_section = line.strip()[:-1].lower()
                continue
            
            # Parse based on current section
            if current_section == 'sources':
                # Format: "  - REGISTER_NAME: 0xVALUE"
                match = re.match(r'\s*-?\s*(\w+):\s*(0x[0-9A-Fa-f]+|\d+)', line)
                if match:
                    reg_name = match.group(1).upper()
                    value_str = match.group(2)
                    
                    if value_str.startswith('0x'):
                        value = int(value_str, 16)
                    else:
                        value = int(value_str)
                    
                    # Look up register address
                    if reg_name in PMBUS_REGISTERS:
                        reg_addr = PMBUS_REGISTERS[reg_name]
                        config['registers'][reg_addr] = {
                            'name': reg_name,
                            'value': value,
                            'size': 2 if value > 255 else 1  # Guess size
                        }
            
            elif current_section == 'parameter':
                # Format: "  - param.name: 'value'"
                match = re.match(r"\s*-\s*([\w.]+):\s*'([^']*)'", line)
                if match:
                    param_name = match.group(1)
                    param_value = match.group(2)
                    config['parameters'][param_name] = param_value
            
            elif current_section == 'info':
                # Format: "  Key: Value"
                match = re.match(r'\s*(\w+):\s*(.+)', line)
                if match:
                    config['metadata'][match.group(1)] = match.group(2)
        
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
            
            # Extract target voltage from parameters
            vout = self.config.get('parameters', {}).get('vout.command', 'N/A')
            
            return True, f"Loaded config: {reg_count} registers, Target Vout={vout}V"
        except Exception as e:
            return False, f"Failed to load config: {e}"
    
    def program_registers(self) -> Tuple[bool, str]:
        """Program all registers from loaded configuration"""
        if not self.is_connected():
            return False, "Not connected"
        
        if not self.config or not self.config.get('registers'):
            return False, "No configuration loaded"
        
        errors = []
        success_count = 0
        
        for reg_addr, reg_info in self.config['registers'].items():
            value = reg_info['value']
            name = reg_info['name']
            
            # Skip command-only registers
            if reg_addr in [0x03, 0x15, 0x16]:  # CLEAR_FAULTS, STORE/RESTORE
                continue
            
            # Determine write size based on value
            if value > 255:
                result = self.sic450.write_word(reg_addr, value)
            else:
                result = self.sic450.write_byte(reg_addr, value)
            
            if result:
                success_count += 1
                self.log(f"  {name} (0x{reg_addr:02X}) = 0x{value:04X}")
            else:
                errors.append(name)
                self.log(f"  FAILED: {name} (0x{reg_addr:02X})")
        
        if errors:
            return False, f"Wrote {success_count} registers, {len(errors)} failed: {', '.join(errors)}"
        return True, f"Successfully wrote {success_count} registers"
    
    def clear_faults(self) -> Tuple[bool, str]:
        """Clear all faults"""
        if not self.is_connected():
            return False, "Not connected"
        
        if self.sic450.clear_faults():
            time.sleep(0.1)
            return True, "Faults cleared"
        return False, "Failed to clear faults"
    
    def store_user_all(self) -> Tuple[bool, str]:
        """Store configuration to non-volatile memory"""
        if not self.is_connected():
            return False, "Not connected"
        
        self.log("Storing to NVM (this may take a moment)...")
        if self.sic450.store_user_all():
            time.sleep(2.0)  # NVM write takes time
            return True, "Configuration stored to user memory - Done."
        return False, "Failed to store configuration"
    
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
        return False, f"Voltage mismatch: {actual:.4f}V (expected {expected}V ±{tolerance}V)"
    
    def run_full_programming_sequence(self, config_file: str,
                                       progress_callback=None) -> Tuple[bool, str]:
        """
        Run the complete programming sequence per test procedure:
        1. Load config file
        2. Program all registers
        3. Clear faults
        4. Store to user memory
        """
        steps = [
            ("Loading configuration file", lambda: self.load_config_file(config_file)),
            ("Programming registers", lambda: self.program_registers()),
            ("Clearing faults", lambda: self.clear_faults()),
            ("Storing to user memory", lambda: self.store_user_all()),
        ]
        
        for i, (step_name, step_func) in enumerate(steps):
            if progress_callback:
                progress_callback(i, len(steps), step_name)
            
            self.log(f"\n[Step {i+1}/{len(steps)}] {step_name}...")
            success, msg = step_func()
            self.log(f"  → {msg}")
            
            if not success:
                return False, f"Failed at '{step_name}': {msg}"
            
            time.sleep(0.2)  # Small delay between steps
        
        if progress_callback:
            progress_callback(len(steps), len(steps), "Complete!")
        
        return True, "Programming sequence completed successfully!"


def test_module():
    """Test the module"""
    print("=" * 60)
    print("Vishay SiC450 Programmer v4 - Test")
    print("=" * 60)
    
    # Test connection
    prog = VishayProgrammer(0x14)
    
    print("\n[1] Testing connection...")
    success, msg = prog.detect_device()
    print(f"    {msg}")
    
    if success:
        print("\n[2] Reading status...")
        info = prog.get_device_info()
        status = info['status']
        print(f"    Vin:     {status['vin']:.2f}V" if status['vin'] else "    Vin: N/A")
        print(f"    Vout:    {status['voltage']:.4f}V" if status['voltage'] else "    Vout: N/A")
        print(f"    Iout:    {status['current']:.3f}A" if status['current'] else "    Iout: N/A")
        print(f"    Temp:    {status['temperature']}°C" if status['temperature'] else "    Temp: N/A")
        print(f"    Output:  {'ON' if status['output_on'] else 'OFF'}")
        
        print("\n[3] Testing config file parsing...")
        config_path = r"C:\ITXR_Validation\POWER_SUPPLIES\SiC450_0V85_Feb8a.sicConfig"
        if os.path.exists(config_path):
            success, msg = prog.load_config_file(config_path)
            print(f"    {msg}")
            if success:
                print(f"    Registers to program: {list(prog.config['registers'].keys())[:5]}...")
        else:
            print(f"    Config file not found: {config_path}")
        
        print("\n[4] Testing reconnection...")
        prog.disconnect()
        success, msg = prog.detect_device()
        print(f"    {msg}")
        
        prog.disconnect()
    
    print("\n" + "=" * 60)
    print("Test complete!")


if __name__ == "__main__":
    test_module()
