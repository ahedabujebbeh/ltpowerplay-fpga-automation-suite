"""
Vishay SiC450 Programmer Module - v6
With CORRECT protocol discovered:
- Read:  [0x10, addr, 0x01, read_len, reg]
- Write: [0x10, addr, write_len, 0x00, reg, data...]
- Response format: [status_lo, status_hi, data...]
- Status 0x0010 = success

Commands:
- RESTORE_USER_ALL = 0x16 (verified working)
- STORE_USER_ALL = 0x15 with 0x6D password byte (VERIFIED WORKING!)
  Format: [0x10, addr, 0x02, 0x00, 0x15, 0x6D]
"""
import ctypes
import time
import os
import re
from typing import Optional, Tuple, List, Dict

# Constants
DLL_PATH = r'C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll'
VID = 0x205F
PID = 0x0001

EP_OUT = 0x02
EP_IN = 0x81
ALT_SETTING = 2
TIMEOUT_MS = 1000

CMD_PMBUS = 0x10
STATUS_OK = 0x10  # First byte of response when OK

# PMBus Register Addresses
PMBUS_REGS = {
    'PAGE': 0x00,
    'OPERATION': 0x01,
    'ON_OFF_CONFIG': 0x02,
    'CLEAR_FAULTS': 0x03,
    'WRITE_PROTECT': 0x10,
    'STORE_USER_ALL': 0x15,
    'RESTORE_USER_ALL': 0x16,  # CORRECTED - not 0x12!
    'VOUT_MODE': 0x20,
    'VOUT_COMMAND': 0x21,
    'VOUT_TRIM': 0x22,
    'VOUT_CAL_OFFSET': 0x23,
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
    'READ_VIN': 0x88,
    'READ_VOUT': 0x8B,
    'READ_IOUT': 0x8C,
    'READ_TEMPERATURE_1': 0x8D,
    'READ_POUT': 0x96,
    'MFR_REVISION': 0x9B,
    'MFR_OP_MODE': 0xD5,
}

# Reverse lookup
PMBUS_REG_NAMES = {v: k for k, v in PMBUS_REGS.items()}

# Global libusb
_lib = None
_ctx = None

def _get_lib():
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
        self.disconnect()
        self.handle = self.lib.libusb_open_device_with_vid_pid(self.ctx, VID, PID)
        if not self.handle:
            return False
        if self.lib.libusb_claim_interface(self.handle, 0) != 0:
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        if self.lib.libusb_set_interface_alt_setting(self.handle, 0, ALT_SETTING) != 0:
            self.lib.libusb_release_interface(self.handle, 0)
            self.lib.libusb_close(self.handle)
            self.handle = None
            return False
        self._connected = True
        time.sleep(0.1)  # Allow device to settle
        return True
    
    def disconnect(self):
        if self.handle:
            try: self.lib.libusb_release_interface(self.handle, 0)
            except: pass
            try: self.lib.libusb_close(self.handle)
            except: pass
            self.handle = None
        self._connected = False
    
    @property
    def connected(self) -> bool:
        return self._connected and self.handle is not None
    
    def transfer(self, data: List[int], timeout: int = TIMEOUT_MS) -> Optional[bytes]:
        """Send data and receive response"""
        if not self.handle:
            return None
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        if self.lib.libusb_bulk_transfer(self.handle, EP_OUT, buf, len(data), ctypes.byref(transferred), timeout) != 0:
            return None
        time.sleep(0.015)  # Small delay for device to process
        rbuf = (ctypes.c_uint8 * 64)()
        if self.lib.libusb_bulk_transfer(self.handle, EP_IN, rbuf, 64, ctypes.byref(transferred), timeout) != 0:
            return None
        return bytes(rbuf[:transferred.value])


class SiC450:
    """SiC450 Power Module communication via Com Bridge"""
    
    def __init__(self, i2c_addr: int = 0x14):
        self.bridge = VishayComBridge()
        self.i2c_addr = i2c_addr
        self._connected = False
    
    @property
    def connected(self) -> bool:
        return self._connected and self.bridge.connected
    
    def connect(self) -> Tuple[bool, str]:
        if not self.bridge.connect():
            return False, "Failed to connect to Vishay Com Bridge. Is PowerUP closed?"
        # Verify communication
        status = self.read_byte(PMBUS_REGS['STATUS_BYTE'])
        if status is None:
            self.bridge.disconnect()
            return False, "Com Bridge connected but SiC450 not responding"
        self._connected = True
        return True, f"Connected to SiC450 @ 0x{self.i2c_addr:02X}"
    
    def disconnect(self):
        self.bridge.disconnect()
        self._connected = False
    
    def _parse_response(self, resp: bytes) -> Tuple[bool, bytes]:
        """Parse response: [status_lo, status_hi, data...]"""
        if not resp or len(resp) < 2:
            return False, b''
        status = resp[0]  # First byte is status
        return status == STATUS_OK, resp[2:] if len(resp) > 2 else b''
    
    # ==========================================================================
    # Read/Write Operations
    # ==========================================================================
    
    def read_byte(self, reg: int) -> Optional[int]:
        """Read single byte from register"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x01, reg])
        ok, data = self._parse_response(resp)
        return data[0] if ok and data else None
    
    def read_word(self, reg: int) -> Optional[int]:
        """Read 16-bit word from register (little-endian)"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x02, reg])
        ok, data = self._parse_response(resp)
        return (data[1] << 8) | data[0] if ok and len(data) >= 2 else None
    
    def write_byte(self, reg: int, value: int) -> bool:
        """Write single byte to register"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x02, 0x00, reg, value & 0xFF])
        ok, _ = self._parse_response(resp)
        return ok
    
    def write_word(self, reg: int, value: int) -> bool:
        """Write 16-bit word to register (little-endian)"""
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x03, 0x00, reg, low, high])
        ok, _ = self._parse_response(resp)
        return ok
    
    def send_command(self, cmd: int) -> bool:
        """Send PMBus command with no data (like CLEAR_FAULTS, STORE_USER_ALL)"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x00, cmd])
        ok, _ = self._parse_response(resp)
        return ok
    
    # ==========================================================================
    # Voltage Conversion Helpers
    # ==========================================================================
    
    def get_vout_exponent(self) -> int:
        """Get VOUT_MODE exponent for voltage conversion"""
        mode = self.read_byte(PMBUS_REGS['VOUT_MODE'])
        if mode is None:
            return -9  # Default
        exp = mode & 0x1F
        if exp > 15:
            exp = exp - 32  # Sign extend 5-bit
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
        """Read actual output voltage (READ_VOUT)"""
        raw = self.read_word(PMBUS_REGS['READ_VOUT'])
        return self.raw_to_voltage(raw) if raw is not None else None
    
    def read_vout_command(self) -> Optional[float]:
        """Read commanded output voltage (VOUT_COMMAND)"""
        raw = self.read_word(PMBUS_REGS['VOUT_COMMAND'])
        return self.raw_to_voltage(raw) if raw is not None else None
    
    def read_vin(self) -> Optional[float]:
        """Read input voltage (Linear11 format)"""
        raw = self.read_word(PMBUS_REGS['READ_VIN'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def read_current(self) -> Optional[float]:
        """Read output current (Linear11 format)"""
        raw = self.read_word(PMBUS_REGS['READ_IOUT'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def read_temperature(self) -> Optional[float]:
        """Read temperature in degrees C"""
        raw = self.read_word(PMBUS_REGS['READ_TEMPERATURE_1'])
        return float(raw) if raw is not None else None
    
    def read_pout(self) -> Optional[float]:
        """Read output power (Linear11 format)"""
        raw = self.read_word(PMBUS_REGS['READ_POUT'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def get_status(self) -> Dict:
        """Get comprehensive device status"""
        op = self.read_byte(PMBUS_REGS['OPERATION'])
        return {
            'status_byte': self.read_byte(PMBUS_REGS['STATUS_BYTE']),
            'status_word': self.read_word(PMBUS_REGS['STATUS_WORD']),
            'operation': op,
            'output_on': bool(op and (op & 0x80)),
            'vin': self.read_vin(),
            'vout': self.read_voltage(),
            'vout_command': self.read_vout_command(),
            'current': self.read_current(),
            'temperature': self.read_temperature(),
            'power': self.read_pout(),
        }
    
    # ==========================================================================
    # PMBus Commands
    # ==========================================================================
    
    def clear_faults(self) -> bool:
        """Send CLEAR_FAULTS command"""
        return self.send_command(PMBUS_REGS['CLEAR_FAULTS'])
    
    def store_user_all(self) -> bool:
        """Send STORE_USER_ALL command to save config to NVM
        
        Complete sequence discovered from USB capture of PowerUP:
        1. Write 0x0F to OPERATION (REG 0x03) - prepare for NVM write
        2. Write MFR unlock sequence to REG 0xDB - [0x02, 0x34, 0x12, 0x3F]
        3. STORE_USER_ALL (0x15) with 0x6D password byte
        """
        # Step 1: Write 0x0F to OPERATION register (0x03)
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x02, 0x00, 0x03, 0x0F])
        ok, _ = self._parse_response(resp)
        if not ok:
            return False
        time.sleep(0.05)
        
        # Step 2: Write MFR unlock sequence to REG 0xDB
        # [0x02, 0x34, 0x12, 0x3F] - this unlocks NVM for writing
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x05, 0x00, 0xDB, 
                                     0x02, 0x34, 0x12, 0x3F])
        ok, _ = self._parse_response(resp)
        if not ok:
            return False
        time.sleep(0.05)
        
        # Step 3: STORE_USER_ALL with 0x6D password byte
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x02, 0x00, 
                                     PMBUS_REGS['STORE_USER_ALL'], 0x6D])
        ok, _ = self._parse_response(resp)
        if ok:
            time.sleep(2.0)  # Wait for EEPROM write to complete
        return ok
    
    def restore_user_all(self) -> bool:
        """Send RESTORE_USER_ALL command to load config from NVM"""
        result = self.send_command(PMBUS_REGS['RESTORE_USER_ALL'])
        if result:
            time.sleep(0.5)  # Wait for EEPROM read to complete
        return result

class SiCConfigParser:
    """Parser for Vishay .sicConfig files"""
    
    @staticmethod
    def parse_file(filepath: str) -> Dict:
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Config file not found: {filepath}")
        
        config = {'registers': {}, 'parameters': {}, 'metadata': {}}
        
        with open(filepath, 'r') as f:
            content = f.read()
        
        section = None
        for line in content.split('\n'):
            line = line.rstrip()
            if not line.strip():
                continue
            
            # Detect section headers
            if line.strip().endswith(':') and not line.startswith(' ') and not line.startswith('-'):
                section = line.strip()[:-1].lower()
                continue
            
            # Parse Sources section (raw register values)
            if section == 'sources':
                match = re.match(r'\s*-?\s*(\w+):\s*(0x[0-9A-Fa-f]+|\d+)', line)
                if match:
                    reg_name = match.group(1).upper()
                    val_str = match.group(2)
                    value = int(val_str, 16) if val_str.startswith('0x') else int(val_str)
                    if reg_name in PMBUS_REGS:
                        config['registers'][PMBUS_REGS[reg_name]] = {
                            'name': reg_name,
                            'value': value,
                            'length': 2 if value > 255 else 1
                        }
            
            # Parse Parameter section (human-readable values)
            elif section == 'parameter':
                match = re.match(r"\s*-\s*([\w.]+):\s*'([^']*)'", line)
                if match:
                    config['parameters'][match.group(1)] = match.group(2)
            
            # Parse Info section (metadata)
            elif section == 'info':
                match = re.match(r'\s*(\w+):\s*(.+)', line)
                if match:
                    config['metadata'][match.group(1)] = match.group(2)
        
        return config


class VishayProgrammer:
    """High-level programmer interface for SiC450"""
    
    def __init__(self, i2c_addr: int = 0x14):
        self.sic450 = None
        self.i2c_addr = i2c_addr
        self.config = {}
        self._log_callback = None
    
    def set_log_callback(self, cb):
        self._log_callback = cb
    
    def log(self, msg: str):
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
        return self.sic450 is not None and self.sic450.connected
    
    def get_device_info(self) -> Dict:
        """Get device information and current status"""
        if not self.is_connected():
            return {}
        status = self.sic450.get_status()
        return {
            'i2c_address': f"0x{self.i2c_addr:02X}",
            'status': status,
        }
    
    def load_config_file(self, filepath: str) -> Tuple[bool, str]:
        """Load and parse a .sicConfig file"""
        try:
            self.config = SiCConfigParser.parse_file(filepath)
            reg_count = len(self.config.get('registers', {}))
            vout = self.config.get('parameters', {}).get('vout.command', 'N/A')
            return True, f"Loaded {reg_count} registers, Target Vout={vout}V"
        except Exception as e:
            return False, f"Failed: {e}"
    
    def program_registers(self) -> Tuple[bool, str]:
        """Write all registers from loaded config to device"""
        if not self.is_connected():
            return False, "Not connected"
        if not self.config or not self.config.get('registers'):
            return False, "No config loaded"
        
        errors = []
        count = 0
        
        for addr, info in self.config['registers'].items():
            value = info['value']
            name = info['name']
            length = info.get('length', 2 if value > 255 else 1)
            
            # Skip command registers (not writable)
            if addr in [0x03, 0x15, 0x16]:
                continue
            
            if length == 2:
                ok = self.sic450.write_word(addr, value)
            else:
                ok = self.sic450.write_byte(addr, value)
            
            if ok:
                count += 1
                self.log(f"  0x{addr:02X} {name}: 0x{value:04X}")
            else:
                errors.append(name)
                self.log(f"  FAILED: 0x{addr:02X} {name}")
            
            time.sleep(0.02)
        
        if errors:
            return False, f"Wrote {count}, failed {len(errors)}: {', '.join(errors[:3])}"
        return True, f"Wrote {count} registers successfully"
    
    def clear_faults(self) -> Tuple[bool, str]:
        """Clear device faults"""
        if not self.is_connected():
            return False, "Not connected"
        if self.sic450.clear_faults():
            time.sleep(0.1)
            return True, "Faults cleared"
        return False, "Failed to clear faults"
    
    def store_user_all(self) -> Tuple[bool, str]:
        """Store current config to user NVM"""
        if not self.is_connected():
            return False, "Not connected"
        self.log("Storing to NVM (this may take a moment)...")
        if self.sic450.store_user_all():
            time.sleep(2.0)  # NVM write takes time
            return True, "Store command sent"
        return False, "Store command failed"
    
    def restore_user_all(self) -> Tuple[bool, str]:
        """Restore config from user NVM"""
        if not self.is_connected():
            return False, "Not connected"
        if self.sic450.restore_user_all():
            time.sleep(0.5)
            return True, "Restored from NVM"
        return False, "Restore command failed"
    
    def verify_voltage(self, expected: float, tolerance: float = 0.05) -> Tuple[bool, str]:
        """Verify output voltage is within tolerance"""
        if not self.is_connected():
            return False, "Not connected"
        actual = self.sic450.read_voltage()
        if actual is None:
            return False, "Could not read voltage"
        diff = abs(actual - expected)
        if diff <= tolerance:
            return True, f"OK: {actual:.4f}V (expected {expected:.4f}V)"
        return False, f"Mismatch: {actual:.4f}V (expected {expected:.4f}V)"
    
    def run_full_programming_sequence(self, config_file: str, progress_cb=None) -> Tuple[bool, str]:
        """Run complete programming sequence: Load -> Program -> Clear Faults -> Store"""
        steps = [
            ("Loading config", lambda: self.load_config_file(config_file)),
            ("Programming registers", lambda: self.program_registers()),
            ("Clearing faults", lambda: self.clear_faults()),
            ("Storing to NVM", lambda: self.store_user_all()),
        ]
        
        for i, (name, func) in enumerate(steps):
            if progress_cb:
                progress_cb(i, len(steps), name)
            self.log(f"\n[Step {i+1}/{len(steps)}] {name}...")
            ok, msg = func()
            self.log(f"  → {msg}")
            if not ok:
                return False, f"Failed at '{name}': {msg}"
            time.sleep(0.2)
        
        if progress_cb:
            progress_cb(len(steps), len(steps), "Complete!")
        return True, "Programming sequence complete!"


def test():
    """Quick test of connection and read/write"""
    print("="*60)
    print("SiC450 Programmer Test - v6")
    print("="*60)
    
    prog = VishayProgrammer(0x14)
    ok, msg = prog.detect_device()
    print(f"Connect: {msg}")
    
    if not ok:
        return
    
    # Read status
    print("\nDevice Status:")
    info = prog.get_device_info()
    status = info.get('status', {})
    print(f"  Input Voltage:  {status.get('vin', 'N/A'):.2f}V" if status.get('vin') else "  Input Voltage:  N/A")
    print(f"  Output Voltage: {status.get('vout', 'N/A'):.4f}V" if status.get('vout') else "  Output Voltage: N/A")
    print(f"  VOUT Command:   {status.get('vout_command', 'N/A'):.4f}V" if status.get('vout_command') else "  VOUT Command:   N/A")
    print(f"  Output Current: {status.get('current', 'N/A'):.3f}A" if status.get('current') else "  Output Current: N/A")
    print(f"  Temperature:    {status.get('temperature', 'N/A'):.1f}°C" if status.get('temperature') else "  Temperature:    N/A")
    print(f"  Output Power:   {status.get('power', 'N/A'):.2f}W" if status.get('power') else "  Output Power:   N/A")
    print(f"  Output Enabled: {'Yes' if status.get('output_on') else 'No'}")
    
    # Read current VOUT_COMMAND
    vout_raw = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"\nVOUT_COMMAND: 0x{vout_raw:04X} ({prog.sic450.raw_to_voltage(vout_raw):.4f}V)")
    
    prog.disconnect()
    print("\nDone.")


if __name__ == "__main__":
    test()
