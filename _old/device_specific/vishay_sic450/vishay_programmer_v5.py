"""
Vishay SiC450 Programmer Module - v5
CORRECT PROTOCOL DISCOVERED:
- Read:  [0x10, addr, 0x01, read_len, reg]
- Write: [0x10, addr, write_len, 0x00, reg, data...]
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

# Single command byte for both read AND write!
CMD_PMBUS = 0x10

# PMBus Register Addresses
PMBUS_REGS = {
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
    'MFR_OP_MODE': 0xD0,
    'VOUT_OV_FAULT_LIMIT': 0x40,
    'VOUT_OV_FAULT_RESPONSE': 0x41,
    'VOUT_OV_WARN_LIMIT': 0x42,
    'VOUT_UV_WARN_LIMIT': 0x43,
    'VOUT_UV_FAULT_LIMIT': 0x44,
    'VOUT_UV_FAULT_RESPONSE': 0x45,
}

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
        if not self.handle:
            return None
        buf = (ctypes.c_uint8 * len(data))(*data)
        transferred = ctypes.c_int()
        if self.lib.libusb_bulk_transfer(self.handle, EP_OUT, buf, len(data), ctypes.byref(transferred), timeout) != 0:
            return None
        rbuf = (ctypes.c_uint8 * 64)()
        if self.lib.libusb_bulk_transfer(self.handle, EP_IN, rbuf, 64, ctypes.byref(transferred), timeout) != 0:
            return None
        return bytes(rbuf[:transferred.value])


class SiC450:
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
        status = self.read_byte(PMBUS_REGS['STATUS_BYTE'])
        if status is None:
            self.bridge.disconnect()
            return False, "Com Bridge connected but SiC450 not responding"
        self._connected = True
        return True, f"Connected to SiC450 @ 0x{self.i2c_addr:02X}"
    
    def disconnect(self):
        self.bridge.disconnect()
        self._connected = False
    
    # ==========================================================================
    # CORRECTED PROTOCOL - Read/Write use same command 0x10!
    # ==========================================================================
    
    def read_byte(self, reg: int) -> Optional[int]:
        """Read: [0x10, addr, 0x01, 0x01, reg] -> [0x10, 0x00, data]"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x01, reg])
        if resp and len(resp) >= 2:
            return resp[-1]
        return None
    
    def read_word(self, reg: int) -> Optional[int]:
        """Read word: [0x10, addr, 0x01, 0x02, reg] -> [0x10, 0x00, low, high]"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x02, reg])
        if resp and len(resp) >= 4:
            return (resp[3] << 8) | resp[2]
        return None
    
    def write_byte(self, reg: int, value: int) -> bool:
        """Write byte: [0x10, addr, 0x02, 0x00, reg, data]"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x02, 0x00, reg, value & 0xFF])
        return resp is not None and len(resp) >= 1 and resp[0] == CMD_PMBUS
    
    def write_word(self, reg: int, value: int) -> bool:
        """Write word: [0x10, addr, 0x03, 0x00, reg, low, high]"""
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x03, 0x00, reg, low, high])
        return resp is not None and len(resp) >= 1 and resp[0] == CMD_PMBUS
    
    def send_command(self, cmd: int) -> bool:
        """Send command with no data (like CLEAR_FAULTS)"""
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x01, 0x00, cmd])
        return resp is not None and len(resp) >= 1 and resp[0] == CMD_PMBUS
    
    # ==========================================================================
    # Voltage helpers
    # ==========================================================================
    
    def get_vout_exponent(self) -> int:
        mode = self.read_byte(PMBUS_REGS['VOUT_MODE'])
        if mode is None:
            return -9
        exp = mode & 0x1F
        if exp > 15:
            exp = exp - 32
        return exp
    
    def voltage_to_raw(self, voltage: float) -> int:
        exp = self.get_vout_exponent()
        return int(voltage / (2 ** exp))
    
    def raw_to_voltage(self, raw: int) -> float:
        exp = self.get_vout_exponent()
        return raw * (2 ** exp)
    
    def read_voltage(self) -> Optional[float]:
        raw = self.read_word(PMBUS_REGS['READ_VOUT'])
        return self.raw_to_voltage(raw) if raw else None
    
    def read_vin(self) -> Optional[float]:
        raw = self.read_word(PMBUS_REGS['READ_VIN'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def read_current(self) -> Optional[float]:
        raw = self.read_word(PMBUS_REGS['READ_IOUT'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def read_temperature(self) -> Optional[float]:
        raw = self.read_word(PMBUS_REGS['READ_TEMPERATURE_1'])
        return float(raw) if raw else None
    
    def read_pout(self) -> Optional[float]:
        raw = self.read_word(PMBUS_REGS['READ_POUT'])
        if raw is None:
            return None
        m = raw & 0x7FF
        if m > 1023: m -= 2048
        e = (raw >> 11) & 0x1F
        if e > 15: e -= 32
        return m * (2 ** e)
    
    def get_status(self) -> Dict:
        op = self.read_byte(PMBUS_REGS['OPERATION'])
        return {
            'status_byte': self.read_byte(PMBUS_REGS['STATUS_BYTE']),
            'status_word': self.read_word(PMBUS_REGS['STATUS_WORD']),
            'operation': op,
            'output_on': bool(op and (op & 0x80)),
            'vin': self.read_vin(),
            'voltage': self.read_voltage(),
            'current': self.read_current(),
            'temperature': self.read_temperature(),
            'power': self.read_pout(),
        }
    
    # ==========================================================================
    # PMBus Commands
    # ==========================================================================
    
    def clear_faults(self) -> bool:
        return self.send_command(PMBUS_REGS['CLEAR_FAULTS'])
    
    def store_user_all(self) -> bool:
        """Send STORE_USER_ALL command to save config to NVM
        IMPORTANT: Requires 0x6D password byte for EEPROM write enable!
        """
        resp = self.bridge.transfer([CMD_PMBUS, self.i2c_addr, 0x02, 0x00, 
                                     PMBUS_REGS['STORE_USER_ALL'], 0x6D])
        ok, _ = self._parse_response(resp)
        if ok:
            import time
            time.sleep(0.5)  # Wait for EEPROM write
        return ok
    
    def restore_user_all(self) -> bool:
        return self.send_command(PMBUS_REGS['RESTORE_USER_ALL'])


class SiCConfigParser:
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
            if line.strip().endswith(':') and not line.startswith(' ') and not line.startswith('-'):
                section = line.strip()[:-1].lower()
                continue
            
            if section == 'sources':
                match = re.match(r'\s*-?\s*(\w+):\s*(0x[0-9A-Fa-f]+|\d+)', line)
                if match:
                    reg_name = match.group(1).upper()
                    val_str = match.group(2)
                    value = int(val_str, 16) if val_str.startswith('0x') else int(val_str)
                    if reg_name in PMBUS_REGS:
                        config['registers'][PMBUS_REGS[reg_name]] = {
                            'name': reg_name,
                            'value': value
                        }
            elif section == 'parameter':
                match = re.match(r"\s*-\s*([\w.]+):\s*'([^']*)'", line)
                if match:
                    config['parameters'][match.group(1)] = match.group(2)
            elif section == 'info':
                match = re.match(r'\s*(\w+):\s*(.+)', line)
                if match:
                    config['metadata'][match.group(1)] = match.group(2)
        
        return config


class VishayProgrammer:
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
        if self.sic450:
            self.sic450.disconnect()
        self.sic450 = SiC450(self.i2c_addr)
        success, msg = self.sic450.connect()
        if not success:
            self.sic450 = None
        return success, msg
    
    def disconnect(self):
        if self.sic450:
            self.sic450.disconnect()
            self.sic450 = None
    
    def is_connected(self) -> bool:
        return self.sic450 is not None and self.sic450.connected
    
    def get_device_info(self) -> Dict:
        if not self.is_connected():
            return {}
        return {
            'i2c_address': f"0x{self.i2c_addr:02X}",
            'status': self.sic450.get_status(),
        }
    
    def load_config_file(self, filepath: str) -> Tuple[bool, str]:
        try:
            self.config = SiCConfigParser.parse_file(filepath)
            reg_count = len(self.config.get('registers', {}))
            vout = self.config.get('parameters', {}).get('vout.command', 'N/A')
            return True, f"Loaded {reg_count} registers, Target Vout={vout}V"
        except Exception as e:
            return False, f"Failed: {e}"
    
    def program_registers(self) -> Tuple[bool, str]:
        if not self.is_connected():
            return False, "Not connected"
        if not self.config or not self.config.get('registers'):
            return False, "No config loaded"
        
        errors = []
        count = 0
        
        for addr, info in self.config['registers'].items():
            value = info['value']
            name = info['name']
            
            # Skip send-only commands
            if addr in [0x03, 0x15, 0x16]:
                continue
            
            if value > 255:
                ok = self.sic450.write_word(addr, value)
            else:
                ok = self.sic450.write_byte(addr, value)
            
            if ok:
                count += 1
                self.log(f"  {name}: 0x{value:04X}")
            else:
                errors.append(name)
                self.log(f"  FAILED: {name}")
        
        if errors:
            return False, f"Wrote {count}, failed {len(errors)}: {', '.join(errors[:3])}"
        return True, f"Wrote {count} registers"
    
    def clear_faults(self) -> Tuple[bool, str]:
        if not self.is_connected():
            return False, "Not connected"
        if self.sic450.clear_faults():
            time.sleep(0.1)
            return True, "Faults cleared"
        return False, "Failed"
    
    def store_user_all(self) -> Tuple[bool, str]:
        if not self.is_connected():
            return False, "Not connected"
        self.log("Storing to NVM...")
        if self.sic450.store_user_all():
            time.sleep(2.0)
            return True, "Done."
        return False, "Failed"
    
    def verify_voltage(self, expected: float, tolerance: float = 0.05) -> Tuple[bool, str]:
        if not self.is_connected():
            return False, "Not connected"
        actual = self.sic450.read_voltage()
        if actual is None:
            return False, "Could not read"
        diff = abs(actual - expected)
        if diff <= tolerance:
            return True, f"OK: {actual:.4f}V"
        return False, f"Mismatch: {actual:.4f}V (expected {expected}V)"
    
    def run_full_programming_sequence(self, config_file: str, progress_cb=None) -> Tuple[bool, str]:
        steps = [
            ("Loading config", lambda: self.load_config_file(config_file)),
            ("Programming registers", lambda: self.program_registers()),
            ("Clearing faults", lambda: self.clear_faults()),
            ("Storing to NVM", lambda: self.store_user_all()),
        ]
        
        for i, (name, func) in enumerate(steps):
            if progress_cb:
                progress_cb(i, len(steps), name)
            self.log(f"\n[Step {i+1}] {name}...")
            ok, msg = func()
            self.log(f"  → {msg}")
            if not ok:
                return False, f"Failed at '{name}': {msg}"
            time.sleep(0.2)
        
        if progress_cb:
            progress_cb(len(steps), len(steps), "Complete!")
        return True, "Programming complete!"


def test_write():
    """Test that writes actually work"""
    print("="*60)
    print("SiC450 Write Test - v5")
    print("="*60)
    
    prog = VishayProgrammer(0x14)
    ok, msg = prog.detect_device()
    print(f"Connect: {msg}")
    
    if not ok:
        return
    
    # Read initial voltage
    initial = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"\nInitial VOUT_COMMAND: 0x{initial:04X} ({prog.sic450.raw_to_voltage(initial):.4f}V)")
    
    # Write new value
    new_val = 0x019F  # ~0.811V
    print(f"\nWriting VOUT_COMMAND: 0x{new_val:04X}...")
    ok = prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], new_val)
    print(f"  Write result: {'OK' if ok else 'FAILED'}")
    
    # Read back
    time.sleep(0.1)
    readback = prog.sic450.read_word(PMBUS_REGS['VOUT_COMMAND'])
    print(f"  Readback: 0x{readback:04X} ({prog.sic450.raw_to_voltage(readback):.4f}V)")
    
    if readback == new_val:
        print("\n✓ WRITE VERIFIED!")
    else:
        print("\n✗ WRITE FAILED - value not changed")
    
    # Read actual output voltage
    actual = prog.sic450.read_voltage()
    print(f"\nActual READ_VOUT: {actual:.4f}V")
    
    # Restore original
    print(f"\nRestoring original value 0x{initial:04X}...")
    prog.sic450.write_word(PMBUS_REGS['VOUT_COMMAND'], initial)
    
    prog.disconnect()
    print("\nDone.")


if __name__ == "__main__":
    test_write()
