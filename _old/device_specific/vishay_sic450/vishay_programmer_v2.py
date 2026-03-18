"""
Vishay SiC450 Programmer Module - CORRECTED PROTOCOL
Uses Command 0x10 for PMBus reads/writes via Vishay Com Bridge USB
"""
import ctypes
import time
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

# Commands (discovered through protocol analysis)
CMD_PMBUS = 0x10  # PMBus read/write command
CMD_WRITE = 0x20  # PMBus write command (to be verified)

# PMBus Registers
REG_PAGE = 0x00
REG_OPERATION = 0x01
REG_ON_OFF_CONFIG = 0x02
REG_CLEAR_FAULTS = 0x03
REG_VOUT_MODE = 0x20
REG_VOUT_COMMAND = 0x21
REG_VOUT_MAX = 0x24
REG_VOUT_MARGIN_HIGH = 0x25
REG_VOUT_MARGIN_LOW = 0x26
REG_STATUS_BYTE = 0x78
REG_STATUS_WORD = 0x79
REG_STATUS_VOUT = 0x7A
REG_STATUS_IOUT = 0x7B
REG_READ_VOUT = 0x8B
REG_READ_IOUT = 0x8C
REG_READ_TEMP = 0x8D


class VishayComBridge:
    """Low-level USB communication with Vishay Com Bridge"""
    
    def __init__(self):
        self.lib = None
        self.ctx = None
        self.handle = None
        self._setup_ctypes()
    
    def _setup_ctypes(self):
        """Setup ctypes interface to libusb"""
        self.lib = ctypes.CDLL(DLL_PATH)
        
        class ctx_t(ctypes.Structure): pass
        class handle_t(ctypes.Structure): pass
        
        self.ctx_t = ctx_t
        self.handle_t = handle_t
        
        # Function prototypes
        self.lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.POINTER(ctx_t))]
        self.lib.libusb_init.restype = ctypes.c_int
        
        self.lib.libusb_exit.argtypes = [ctypes.POINTER(ctx_t)]
        
        self.lib.libusb_open_device_with_vid_pid.argtypes = [ctypes.POINTER(ctx_t), ctypes.c_uint16, ctypes.c_uint16]
        self.lib.libusb_open_device_with_vid_pid.restype = ctypes.POINTER(handle_t)
        
        self.lib.libusb_close.argtypes = [ctypes.POINTER(handle_t)]
        
        self.lib.libusb_claim_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
        self.lib.libusb_claim_interface.restype = ctypes.c_int
        
        self.lib.libusb_release_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
        
        self.lib.libusb_set_interface_alt_setting.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int, ctypes.c_int]
        self.lib.libusb_set_interface_alt_setting.restype = ctypes.c_int
        
        self.lib.libusb_bulk_transfer.argtypes = [
            ctypes.POINTER(handle_t), ctypes.c_uint8, 
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int, 
            ctypes.POINTER(ctypes.c_int), ctypes.c_uint
        ]
        self.lib.libusb_bulk_transfer.restype = ctypes.c_int
    
    def connect(self) -> bool:
        """Connect to Vishay Com Bridge"""
        self.ctx = ctypes.POINTER(self.ctx_t)()
        result = self.lib.libusb_init(ctypes.byref(self.ctx))
        if result != 0:
            return False
        
        self.handle = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
        if not self.handle:
            return False
        
        # Claim interface and set Alt Setting 2 (required for communication)
        result = self.lib.libusb_claim_interface(self.handle, 0)
        if result != 0:
            return False
        
        result = self.lib.libusb_set_interface_alt_setting(self.handle, 0, ALT_SETTING)
        if result != 0:
            return False
        
        return True
    
    def disconnect(self):
        """Disconnect from device"""
        if self.handle:
            self.lib.libusb_release_interface(self.handle, 0)
            self.lib.libusb_close(self.handle)
            self.handle = None
        if self.ctx:
            self.lib.libusb_exit(self.ctx)
            self.ctx = None
    
    def transfer(self, data: List[int]) -> Optional[bytes]:
        """Send command and receive response"""
        if not self.handle:
            return None
        
        # Send
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_OUT, buf, len(data), 
            ctypes.byref(transferred), TIMEOUT_MS
        )
        if result != 0:
            return None
        
        # Receive
        rbuf = (ctypes.c_uint8 * 64)()
        result = self.lib.libusb_bulk_transfer(
            self.handle, EP_IN, rbuf, 64, 
            ctypes.byref(transferred), TIMEOUT_MS
        )
        if result != 0:
            return None
        
        return bytes(rbuf[:transferred.value])


class SiC450:
    """Interface to Vishay SiC450 Power Module"""
    
    def __init__(self, i2c_addr: int = 0x14):
        self.bridge = VishayComBridge()
        self.i2c_addr = i2c_addr
        self.connected = False
    
    def connect(self) -> Tuple[bool, str]:
        """Connect to SiC450 via Com Bridge"""
        if not self.bridge.connect():
            return False, "Failed to connect to Vishay Com Bridge. Is PowerUP closed?"
        
        # Verify communication by reading STATUS_BYTE
        status = self.read_byte(REG_STATUS_BYTE)
        if status is None:
            self.bridge.disconnect()
            return False, "Com Bridge connected but SiC450 not responding"
        
        self.connected = True
        return True, f"Connected to SiC450 @ 0x{self.i2c_addr:02X}"
    
    def disconnect(self):
        """Disconnect from device"""
        self.bridge.disconnect()
        self.connected = False
    
    def read_byte(self, reg: int) -> Optional[int]:
        """Read single byte from PMBus register"""
        # Command format: [0x10, i2c_addr, write_len, read_len, reg]
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x01, reg])
        if resp and len(resp) >= 2:
            return resp[-1]  # Data is last byte
        return None
    
    def read_word(self, reg: int) -> Optional[int]:
        """Read word (2 bytes, little-endian) from PMBus register"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x02, reg])
        if resp and len(resp) >= 3:
            low = resp[-2]
            high = resp[-1]
            return (high << 8) | low
        return None
    
    def write_byte(self, reg: int, value: int) -> bool:
        """Write single byte to PMBus register"""
        # Write command format: [0x20, i2c_addr, write_len, read_len, reg, data]
        # Note: May need to verify this format
        resp = self.bridge.transfer([CMD_WRITE, self.i2c_addr, 0x02, 0x00, reg, value])
        return resp is not None
    
    def write_word(self, reg: int, value: int) -> bool:
        """Write word to PMBus register"""
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        resp = self.bridge.transfer([CMD_WRITE, self.i2c_addr, 0x03, 0x00, reg, low, high])
        return resp is not None
    
    def get_vout_exponent(self) -> int:
        """Get voltage exponent from VOUT_MODE"""
        mode = self.read_byte(REG_VOUT_MODE)
        if mode is None:
            return -9  # Default
        exp = mode & 0x1F
        if exp > 15:
            exp = exp - 32  # Two's complement for negative
        return exp
    
    def read_voltage(self) -> Optional[float]:
        """Read output voltage in volts"""
        raw = self.read_word(REG_READ_VOUT)
        if raw is None:
            return None
        exp = self.get_vout_exponent()
        return raw * (2 ** exp)
    
    def read_current(self) -> Optional[float]:
        """Read output current in amps (Linear11 format)"""
        raw = self.read_word(REG_READ_IOUT)
        if raw is None:
            return None
        # Linear11: mantissa in bits [10:0], exponent in bits [15:11]
        mantissa = raw & 0x7FF
        if mantissa > 1023:
            mantissa = mantissa - 2048  # Two's complement
        exp = (raw >> 11) & 0x1F
        if exp > 15:
            exp = exp - 32
        return mantissa * (2 ** exp)
    
    def read_temperature(self) -> Optional[float]:
        """Read temperature in Celsius (Linear11 format)"""
        raw = self.read_word(REG_READ_TEMP)
        if raw is None:
            return None
        # Simpler format - often just the value directly
        # SiC450 may use different encoding
        return float(raw)  # May need calibration
    
    def get_status(self) -> Dict:
        """Get comprehensive status"""
        status_byte = self.read_byte(REG_STATUS_BYTE)
        status_word = self.read_word(REG_STATUS_WORD)
        status_vout = self.read_byte(REG_STATUS_VOUT)
        status_iout = self.read_byte(REG_STATUS_IOUT)
        operation = self.read_byte(REG_OPERATION)
        
        return {
            'status_byte': status_byte,
            'status_word': status_word,
            'status_vout': status_vout,
            'status_iout': status_iout,
            'operation': operation,
            'output_on': bool(operation and (operation & 0x80)),
            'voltage': self.read_voltage(),
            'current': self.read_current(),
            'temperature': self.read_temperature(),
        }
    
    def set_voltage(self, voltage: float) -> bool:
        """Set output voltage"""
        exp = self.get_vout_exponent()
        raw = int(voltage / (2 ** exp))
        return self.write_word(REG_VOUT_COMMAND, raw)
    
    def enable_output(self) -> bool:
        """Enable power output"""
        return self.write_byte(REG_OPERATION, 0x80)
    
    def disable_output(self) -> bool:
        """Disable power output"""
        return self.write_byte(REG_OPERATION, 0x00)
    
    def clear_faults(self) -> bool:
        """Clear all fault flags"""
        return self.write_byte(REG_CLEAR_FAULTS, 0xFF)


# GUI-friendly status checking class
class VishayProgrammer:
    """High-level programmer interface for GUI integration"""
    
    def __init__(self):
        self.sic450 = None
        self.config = {}
    
    def detect_device(self) -> Tuple[bool, str]:
        """Detect and connect to SiC450"""
        self.sic450 = SiC450(0x14)
        success, msg = self.sic450.connect()
        if not success:
            self.sic450 = None
        return success, msg
    
    def get_device_info(self) -> Dict:
        """Get device information"""
        if not self.sic450 or not self.sic450.connected:
            return {}
        
        return {
            'i2c_address': f"0x{self.sic450.i2c_addr:02X}",
            'status': self.sic450.get_status(),
        }
    
    def program_voltage(self, voltage: float) -> Tuple[bool, str]:
        """Program output voltage"""
        if not self.sic450:
            return False, "Not connected"
        
        if self.sic450.set_voltage(voltage):
            time.sleep(0.1)  # Allow settling
            actual = self.sic450.read_voltage()
            if actual:
                return True, f"Set to {voltage}V, reading {actual:.4f}V"
            return True, f"Set to {voltage}V"
        return False, "Write failed"
    
    def verify_voltage(self, expected: float, tolerance: float = 0.05) -> Tuple[bool, str]:
        """Verify output voltage is within tolerance"""
        if not self.sic450:
            return False, "Not connected"
        
        actual = self.sic450.read_voltage()
        if actual is None:
            return False, "Could not read voltage"
        
        diff = abs(actual - expected)
        if diff <= tolerance:
            return True, f"Voltage OK: {actual:.4f}V (expected {expected}V ±{tolerance}V)"
        return False, f"Voltage OUT OF SPEC: {actual:.4f}V (expected {expected}V ±{tolerance}V)"
    
    def disconnect(self):
        """Disconnect from device"""
        if self.sic450:
            self.sic450.disconnect()
            self.sic450 = None


# Test function
def test_connection():
    """Test the connection and read registers"""
    programmer = VishayProgrammer()
    
    success, msg = programmer.detect_device()
    print(f"Connection: {msg}")
    
    if success:
        info = programmer.get_device_info()
        print(f"Address: {info['i2c_address']}")
        status = info['status']
        print(f"Output: {'ON' if status['output_on'] else 'OFF'}")
        print(f"Voltage: {status['voltage']:.4f}V" if status['voltage'] else "Voltage: N/A")
        print(f"Status Word: 0x{status['status_word']:04X}" if status['status_word'] else "Status: N/A")
        
        programmer.disconnect()
    
    return success


if __name__ == "__main__":
    test_connection()
