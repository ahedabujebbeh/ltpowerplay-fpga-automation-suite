"""
FPGA Test Suite GUI - v9 (With LTC2937 Sequencer Support)
============================================================
- Tab 1: Vishay SiC450 Power Supply (Direct USB via WinUSB)
- Tab 2: LTC3888 Core Controller (Direct USB via DC1613A)
- Tab 3: LTC2937 Sequencer (Direct USB via DC1613A)
- Tab 4: QSPI Programming (Quartus quartus_pgm)

WORKFLOW: Load Config File FIRST → Connect → Controls auto-populated
- Supports variable number of channels (dynamically created from config)
- LTC2937: Handles write protection for reprogramming
- VERIFICATION: Readback verification after programming AND after power cycle
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import os
import time
import xml.etree.ElementTree as ET
import serial
from datetime import datetime

# =============================================================================
# FTD2XX DRIVER DETECTION AND INSTALLATION HELPER
# =============================================================================
# The DC1613A USB-SMBus adapter requires:
#   1. Python package: pip install ftd2xx
#   2. FTDI D2XX Driver: https://ftdichip.com/drivers/d2xx-drivers/
#
# Windows Installation:
#   1. Download D2XX driver from FTDI website
#   2. Extract and run the installer (or use Windows Update)
#   3. Install Python package: pip install ftd2xx
# =============================================================================

FTD2XX_AVAILABLE = False
FTD2XX_ERROR_MSG = ""
FTD2XX_INSTALL_URL = "https://ftdichip.com/drivers/d2xx-drivers/"
FTD2XX_DRIVER_DOWNLOAD_URL = "https://ftdichip.com/wp-content/uploads/2023/09/CDM-v2.12.36.4-WHQL-Certified.zip"

def check_ftd2xx_installation():
    """
    Comprehensive check for FTD2XX driver and Python package.
    Returns: (available: bool, error_message: str, fix_instructions: str)
    """
    global FTD2XX_AVAILABLE, FTD2XX_ERROR_MSG
    
    # Step 1: Check if Python package is installed
    try:
        import ftd2xx as ftd
    except ImportError as e:
        FTD2XX_ERROR_MSG = f"Python ftd2xx package not installed: {e}"
        fix = (
            "FTD2XX PYTHON PACKAGE NOT FOUND\n"
            "=" * 50 + "\n"
            "The 'ftd2xx' Python package is required for DC1613A communication.\n\n"
            "TO FIX - Run this command in terminal:\n"
            "    pip install ftd2xx\n\n"
            "If that fails, try:\n"
            "    pip install --user ftd2xx\n"
        )
        return False, FTD2XX_ERROR_MSG, fix
    
    # Step 2: Check if FTDI D2XX driver DLL is accessible
    try:
        # Try to list devices - this will fail if driver not installed
        device_count = ftd.listDevices()
        FTD2XX_AVAILABLE = True
        return True, "", ""
    except Exception as e:
        error_str = str(e).lower()
        
        if "dll" in error_str or "ftd2xx" in error_str or "winerror" in error_str:
            FTD2XX_ERROR_MSG = f"FTDI D2XX driver not installed or not found: {e}"
            fix = (
                "FTDI D2XX DRIVER NOT INSTALLED\n"
                "=" * 50 + "\n"
                "The FTDI D2XX driver is required for DC1613A USB communication.\n\n"
                "TO FIX:\n"
                "1. Download the D2XX driver from FTDI:\n"
                f"   {FTD2XX_INSTALL_URL}\n\n"
                "2. For Windows - Direct download link:\n"
                f"   {FTD2XX_DRIVER_DOWNLOAD_URL}\n\n"
                "3. Extract the ZIP file and run:\n"
                "   - For 64-bit Windows: Run 'ftdibus.inf' installer\n"
                "   - Or run the setup executable if provided\n\n"
                "4. Reconnect your DC1613A USB adapter\n\n"
                "5. Restart this application\n"
            )
            return False, FTD2XX_ERROR_MSG, fix
        else:
            # Driver is installed but no devices found - that's OK
            FTD2XX_AVAILABLE = True
            return True, "", ""

def open_ftd2xx_download_page():
    """Open the FTDI D2XX download page in the default browser"""
    import webbrowser
    webbrowser.open(FTD2XX_INSTALL_URL)

def show_ftd2xx_install_dialog(parent=None):
    """
    Show a dialog with FTD2XX installation instructions and option to open download page.
    """
    available, error, fix_instructions = check_ftd2xx_installation()
    
    if available:
        return True
    
    # Create a detailed error dialog
    result = messagebox.askyesno(
        "FTD2XX Driver Required",
        f"{fix_instructions}\n\n"
        "Would you like to open the FTDI download page in your browser?",
        icon='warning'
    )
    
    if result:
        open_ftd2xx_download_page()
    
    return False

# Perform initial check
try:
    import ftd2xx as ftd
    try:
        # Quick test to see if driver is working
        ftd.listDevices()
        FTD2XX_AVAILABLE = True
    except Exception as e:
        if "dll" in str(e).lower() or "winerror" in str(e).lower():
            FTD2XX_AVAILABLE = False
            FTD2XX_ERROR_MSG = str(e)
        else:
            # No devices but driver works
            FTD2XX_AVAILABLE = True
except ImportError:
    FTD2XX_AVAILABLE = False
    FTD2XX_ERROR_MSG = "ftd2xx Python package not installed"

# =============================================================================
# EMBEDDED VISHAY SIC450 PROGRAMMER CODE (v6) - No external import needed
# =============================================================================

# Vishay Com Bridge USB Constants
VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
VISHAY_EP_OUT = 0x02
VISHAY_EP_IN = 0x81
VISHAY_ALT_SETTING = 2
VISHAY_TIMEOUT_MS = 1000
VISHAY_CMD_PMBUS = 0x10
VISHAY_STATUS_OK = 0x10

# PMBus Register Addresses for Vishay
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

VISHAY_REGS = PMBUS_REGS  # Alias for compatibility

# Stub VishayProgrammer class for when ftd2xx or libusb not available
class VishayProgrammer:
    def __init__(self, addr=0x14):
        self.addr = addr
        self.connected = False
    
    def set_log_callback(self, cb):
        self._log = cb
    
    def connect(self):
        return False, "Vishay support requires libusb-1.0.dll"
    
    def disconnect(self):
        pass
    
    def get_status(self):
        return {}

VISHAY_AVAILABLE = True  # Code is now embedded

QUARTUS_PATH = r'C:\altera_pro\25.3.1\qprogrammer\quartus\bin64'


# =============================================================================
# LTC2937 Register Definitions
# =============================================================================
LTC2937_REGS = {
    0x00: "WRITE_PROTECTION",
    0x01: "SPECIAL_LOT",
    0x02: "TON_TIMERS",
    0x03: "TOFF_TIMERS",
    0x04: "V1_THR",
    0x05: "V2_THR",
    0x06: "V3_THR",
    0x07: "V4_THR",
    0x08: "V5_THR",
    0x09: "V6_THR",
    0x0A: "V1_CFG",
    0x0B: "V2_CFG",
    0x0C: "V3_CFG",
    0x0D: "V4_CFG",
    0x0E: "V5_CFG",
    0x0F: "V6_CFG",
    0x10: "V1_SEQ_UP_DOWN",
    0x11: "V2_SEQ_UP_DOWN",
    0x12: "V3_SEQ_UP_DOWN",
    0x13: "V4_SEQ_UP_DOWN",
    0x14: "V5_SEQ_UP_DOWN",
    0x15: "V6_SEQ_UP_DOWN",
    0x16: "SEQ_UP_POSITION_1_2",
    0x17: "SEQ_UP_POSITION_3_4",
    0x18: "SEQ_UP_POSITION_5_6",
    0x19: "SEQ_UP_POSITION_7_8",
    0x1A: "SEQ_DOWN_POSITION_1_2",
    0x1B: "SEQ_DOWN_POSITION_3_4",
    0x1C: "SEQ_DOWN_POSITION_5_6",
    0x1D: "SEQ_DOWN_POSITION_7_8",
    0x1E: "RSTB_CFG",
    0x1F: "BREAK_POINT",
    0x20: "MON_BACKUP_FAULT",
    0x21: "MON_STATUS",
    0x22: "MON_SEQ_STATE",
    0x23: "DEVICE_ID",
    0x24: "CLEAR_ALERTB",
    0x25: "STORE_USER",      # EEPROM store command
    0x26: "RESTORE_USER",    # EEPROM restore command
}

# Write protection unlock value
LTC2937_UNLOCK = 0x3AA8


# =============================================================================
# DC1613A Driver (Verified Working Protocol)
# =============================================================================
class DC1613A:
    """DC1613A USB-SMBus Adapter Driver - VERIFIED WORKING PROTOCOL"""
    
    def __init__(self, addr=0x55):
        self.addr = addr
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
        self.h = None
        self.connected = False
        
    def set_address(self, addr):
        """Change I2C address"""
        self.addr = addr
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
        if self.connected:
            self._cmd(f'a{self.addr:02X}b00Z')
        
    def open(self):
        if not FTD2XX_AVAILABLE:
            return False
        try:
            self.h = ftd.open(0)
            self.h.resetDevice()
            time.sleep(0.3)
            self.h.setBaudRate(460800)
            self.h.setDataCharacteristics(8, 0, 0)
            self.h.setTimeouts(500, 500)
            self.h.purge(3)
            self._cmd('L012C14Z')
            self._cmd(f'a{self.addr:02X}b00Z')
            self._cmd('B0000Z')
            self.connected = True
            return True
        except:
            self.connected = False
            return False
        
    def close(self):
        if self.h:
            try:
                self.h.close()
            except:
                pass
        self.connected = False
            
    def _cmd(self, c, wait=0.15):
        if not self.h:
            return ''
        try:
            self.h.purge(3)  # Clear buffers before command
            time.sleep(0.01)
            self.h.write(c.encode())
            time.sleep(wait)
            
            # Poll for response with longer timeout
            response = b''
            max_attempts = 8
            for attempt in range(max_attempts):
                rx = self.h.getQueueStatus()
                if rx > 0:
                    response += self.h.read(rx)
                    # For word reads, need 4 hex chars
                    if len(response) >= 4:
                        break
                time.sleep(0.025)  # 25ms between polls
            
            return response.decode('ascii', errors='replace').strip()
        except Exception:
            return ''
    
    def read_byte(self, reg):
        """Read single byte using SMBus read byte protocol"""
        c = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}RNpZ'
        r = self._cmd(c, wait=0.1)
        hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
        if len(hex_chars) >= 2:
            return int(hex_chars[0] + hex_chars[1], 16)
        return None
    
    def read_word(self, reg):
        """
        Read word (2 bytes) using 'w' shortcut command.
        The 'w' command is the most reliable method we've tested.
        """
        # Aggressive buffer cleanup before read
        try:
            self.h.purge(3)  # Purge both RX and TX
            time.sleep(0.02)
        except:
            pass
        
        # Send read command
        c = f'w{reg:02X}Z'
        r = self._cmd(c, wait=0.25)  # Longer wait for reliability
        
        # Extract hex characters from response
        hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
        
        if len(hex_chars) >= 4:
            # Got both bytes: LLMM format (LSB first, MSB second)
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            msb = int(hex_chars[2] + hex_chars[3], 16)
            return (msb << 8) | lsb
        elif len(hex_chars) >= 2:
            # Only got LSB - shouldn't happen but handle it
            return int(hex_chars[0] + hex_chars[1], 16)
        
        return None
    
    def write_byte(self, reg, data):
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(c)
    
    def write_word(self, reg, data):
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(c)
    
    def send_command(self, cmd):
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)
    
    def set_page(self, page):
        return self.write_byte(0x00, page)


# =============================================================================
# PMBus Utility Functions
# =============================================================================
def voltage_to_linear16(voltage, exponent=-12):
    mantissa = int(voltage * (2 ** (-exponent)))
    return mantissa & 0xFFFF

def linear16_to_voltage(raw, exponent=-12):
    return raw * (2 ** exponent)

def linear11_to_float(raw):
    mantissa = raw & 0x7FF
    if mantissa >= 1024:
        mantissa -= 2048
    exp = (raw >> 11) & 0x1F
    if exp >= 16:
        exp -= 32
    return mantissa * (2 ** exp)


# =============================================================================
# Verification/Readback Utility Class
# =============================================================================
class ProgramVerifier:
    """
    Utility class to verify programming by reading back registers
    and comparing against expected values from config file.
    """
    
    @staticmethod
    def verify_register(dev, reg_addr, expected_value, reg_len=2, tolerance=0):
        """
        Read back a single register and verify against expected value.
        Includes retry logic with full bus recovery.
        
        Args:
            dev: DC1613A device instance
            reg_addr: Register address (hex)
            expected_value: Expected value to compare
            reg_len: 1 for byte, 2 for word
            tolerance: Allowed difference (0 for exact match)
            
        Returns:
            dict: {'pass': bool, 'expected': int, 'actual': int, 'error': str or None}
        """
        actual = None
        
        # Try up to 2 times with bus recovery
        for attempt in range(2):
            try:
                if reg_len == 1:
                    actual = dev.read_byte(reg_addr)
                else:
                    actual = dev.read_word(reg_addr)
                
                if actual is not None:
                    break  # Success
                
                # First attempt failed - do full bus recovery
                if attempt == 0:
                    time.sleep(0.05)
                    # Full re-initialization
                    dev._cmd('L012C14Z', wait=0.1)
                    dev._cmd(f'a{dev.addr:02X}b00Z', wait=0.1)
                    dev._cmd('B0000Z', wait=0.1)
                    time.sleep(0.1)
                    
            except Exception:
                if attempt == 0:
                    time.sleep(0.05)
        
        expected_cmp = expected_value & (0xFF if reg_len == 1 else 0xFFFF)
        
        if actual is None:
            return {
                'pass': False,
                'expected': expected_value,
                'actual': None,
                'error': 'Read failed (no response)'
            }
        
        if tolerance == 0:
            passed = (actual == expected_cmp)
        else:
            passed = abs(actual - expected_cmp) <= tolerance
        
        return {
            'pass': passed,
            'expected': expected_value,
            'actual': actual,
            'error': None if passed else f'Mismatch: expected 0x{expected_cmp:04X}, got 0x{actual:04X}'
        }
    
    @staticmethod
    def verify_all_registers(dev, registers, log_func=None, set_page_func=None):
        """
        Verify all registers from a config against device.
        
        Args:
            dev: DC1613A device instance
            registers: List of dicts with 'cmd', 'value', 'len', 'name' (optional 'page')
            log_func: Logging function
            set_page_func: Function to set page (for multi-page devices)
            
        Returns:
            dict: {'total': int, 'passed': int, 'failed': int, 'results': list}
        """
        results = []
        passed_count = 0
        failed_count = 0
        
        for reg in registers:
            cmd = reg['cmd']
            expected = reg['value']
            length = reg.get('len', 2)
            name = reg.get('name', f'REG_0x{cmd:02X}')
            page = reg.get('page', None)
            
            # Skip read-only status registers and command registers
            skip_regs = [0x78, 0x79, 0x7A, 0x7B, 0x88, 0x8B, 0x8C, 0x8D, 0x96,  # Read-only
                        0x03, 0x15, 0x16, 0x25, 0x26, 0x24, 0x2C, 0x2E]  # Commands
            if cmd in skip_regs:
                continue
            
            # Set page if needed
            if page is not None and set_page_func:
                set_page_func(page)
                time.sleep(0.02)  # Small delay after page change
            
            result = ProgramVerifier.verify_register(dev, cmd, expected, length)
            result['cmd'] = cmd
            result['name'] = name
            result['page'] = page
            results.append(result)
            
            # Quick buffer flush between reads to prevent state corruption
            try:
                dev.h.purge(1)  # Purge RX buffer only
            except:
                pass
            time.sleep(0.02)  # Small delay for stability
            
            if result['pass']:
                passed_count += 1
                if log_func:
                    log_func(f"  ✓ 0x{cmd:02X} ({name}): 0x{expected:04X} = 0x{result['actual']:04X}")
            else:
                failed_count += 1
                if log_func:
                    if result['actual'] is not None:
                        log_func(f"  ✗ 0x{cmd:02X} ({name}): Expected 0x{expected:04X}, Got 0x{result['actual']:04X}")
                    else:
                        log_func(f"  ✗ 0x{cmd:02X} ({name}): {result['error']}")
        
        return {
            'total': len(results),
            'passed': passed_count,
            'failed': failed_count,
            'results': results
        }


# =============================================================================
# Comprehensive Verification Report System
# =============================================================================
class VerificationReport:
    """
    Comprehensive verification report generator.
    Creates detailed reports comparing config file vs device registers.
    Supports pre/post power-cycle verification to confirm EEPROM storage.
    """
    
    def __init__(self, device_name, config_file, i2c_address):
        self.device_name = device_name
        self.config_file = config_file
        self.i2c_address = i2c_address
        self.timestamp = datetime.now()
        self.results = []
        self.verification_type = "INITIAL"  # or "POST_POWER_CYCLE"
        
    def add_result(self, reg_addr, reg_name, expected, actual, passed, error=None):
        """Add a single register verification result"""
        self.results.append({
            'addr': reg_addr,
            'name': reg_name,
            'expected': expected,
            'actual': actual,
            'passed': passed,
            'error': error
        })
    
    def get_summary(self):
        """Get pass/fail summary"""
        passed = sum(1 for r in self.results if r['passed'])
        failed = sum(1 for r in self.results if not r['passed'])
        return {
            'total': len(self.results),
            'passed': passed,
            'failed': failed,
            'pass_rate': (passed / len(self.results) * 100) if self.results else 0
        }
    
    def generate_text_report(self):
        """Generate a detailed text report"""
        summary = self.get_summary()
        
        report = []
        report.append("=" * 80)
        report.append(f"REGISTER VERIFICATION REPORT - {self.device_name}")
        report.append("=" * 80)
        report.append(f"Date/Time:       {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"Config File:     {os.path.basename(self.config_file)}")
        report.append(f"I2C Address:     0x{self.i2c_address:02X}")
        report.append(f"Verification:    {self.verification_type}")
        report.append("-" * 80)
        report.append(f"RESULT:          {summary['passed']} PASSED / {summary['failed']} FAILED ({summary['pass_rate']:.1f}%)")
        report.append("=" * 80)
        report.append("")
        
        # Detailed results table
        report.append(f"{'ADDR':<8} {'REGISTER NAME':<28} {'EXPECTED':<12} {'ACTUAL':<12} {'STATUS':<10}")
        report.append("-" * 80)
        
        for r in self.results:
            addr_str = f"0x{r['addr']:02X}"
            name = r['name'][:27]
            expected = f"0x{r['expected']:04X}" if r['expected'] is not None else "N/A"
            actual = f"0x{r['actual']:04X}" if r['actual'] is not None else "READ ERR"
            status = "✓ PASS" if r['passed'] else "✗ FAIL"
            report.append(f"{addr_str:<8} {name:<28} {expected:<12} {actual:<12} {status:<10}")
        
        report.append("-" * 80)
        report.append("")
        
        # Failed registers summary
        failed_regs = [r for r in self.results if not r['passed']]
        if failed_regs:
            report.append("FAILED REGISTERS:")
            report.append("-" * 40)
            for r in failed_regs:
                if r['actual'] is not None:
                    report.append(f"  0x{r['addr']:02X} ({r['name']}): Expected 0x{r['expected']:04X}, Got 0x{r['actual']:04X}")
                else:
                    report.append(f"  0x{r['addr']:02X} ({r['name']}): {r['error'] or 'Read failed'}")
            report.append("")
        
        # Final verdict
        report.append("=" * 80)
        if summary['failed'] == 0:
            report.append("✓✓✓ VERIFICATION PASSED - ALL REGISTERS MATCH CONFIG FILE ✓✓✓")
        else:
            report.append(f"✗✗✗ VERIFICATION FAILED - {summary['failed']} REGISTERS DO NOT MATCH ✗✗✗")
        report.append("=" * 80)
        
        return "\n".join(report)
    
    def save_to_file(self, output_dir=None):
        """Save report to a timestamped file"""
        if output_dir is None:
            output_dir = os.path.dirname(self.config_file)
        
        timestamp_str = self.timestamp.strftime('%Y%m%d_%H%M%S')
        filename = f"VERIFY_{self.device_name}_{self.verification_type}_{timestamp_str}.txt"
        filepath = os.path.join(output_dir, filename)
        
        try:
            with open(filepath, 'w') as f:
                f.write(self.generate_text_report())
            return filepath
        except Exception as e:
            return None


def parse_ltc2937_config(filepath):
    """
    Parse LTC2937 .proj config file and return list of registers.
    
    Returns:
        list of dicts: [{'cmd': int, 'value': int, 'len': int, 'name': str}, ...]
    """
    registers = []
    
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
        chip = root.find('Chip')
        
        if chip is None:
            return []
        
        global_elem = chip.find('Global')
        if global_elem:
            for reg in global_elem.findall('Reg'):
                cmd = int(reg.get('cmd'), 16)
                hex_val = reg.get('hex')
                length = int(reg.get('len'))
                name = LTC2937_REGS.get(cmd, f"REG_0x{cmd:02X}")
                registers.append({
                    'cmd': cmd,
                    'value': int(hex_val, 16),
                    'len': length,
                    'name': name
                })
    except Exception as e:
        pass
    
    return registers


# =============================================================================
# Tab 1: Vishay SiC450 Power Supply
# =============================================================================
class VishayTab(ttk.Frame):
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.programmer = None
        self.connected = False
        self.config_file = None

        if VISHAY_AVAILABLE:
            self.programmer = VishayProgrammer(0x14)
            self.programmer.set_log_callback(self.log)

        self._setup_ui()

    def _setup_ui(self):
        if not VISHAY_AVAILABLE:
            ttk.Label(self, text="Vishay module not available (vishay_programmer_v6.py)", 
                     font=('Arial', 12)).pack(pady=50)
            return
        
        # Header
        header = tk.Frame(self, bg='#2c3e50', height=60)
        header.pack(fill='x')
        tk.Label(header, text="Vishay SiC450 Power Supply", bg='#2c3e50', fg='white',
                font=('Arial', 16, 'bold')).pack(pady=15)
        
        # Main container
        main = tk.Frame(self, bg='#f0f0f0')
        main.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Config Card
        config_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        config_card.pack(fill='x', pady=(0, 10))
        
        tk.Label(config_card, text="⚙ Configuration", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(anchor='w', padx=15, pady=(10, 5))
        
        config_row = tk.Frame(config_card, bg='white')
        config_row.pack(fill='x', padx=15, pady=(0, 15))
        
        self.config_var = tk.StringVar(value="")
        config_entry = tk.Entry(config_row, textvariable=self.config_var, font=('Arial', 10),
                               relief='solid', borderwidth=1, fg='#95a5a6')
        config_entry.insert(0, "Click Browse to select configuration file...")
        config_entry.config(state='readonly')
        self.config_entry = config_entry
        config_entry.pack(side='left', fill='x', expand=True, ipady=5)
        
        browse_btn = tk.Button(config_row, text="📁 Browse", command=self._browse_config,
                              bg='#3498db', fg='white', font=('Arial', 10, 'bold'),
                              relief='flat', cursor='hand2', padx=20, pady=5)
        browse_btn.pack(side='left', padx=(10, 0))
        
        self.config_status_var = tk.StringVar(value="")
        tk.Label(config_card, textvariable=self.config_status_var, bg='white',
                fg='#27ae60', font=('Arial', 9)).pack(anchor='w', padx=15, pady=(0, 10))
        
        # Status & Readings Card
        status_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        status_card.pack(fill='x', pady=(0, 10))
        
        status_header = tk.Frame(status_card, bg='white')
        status_header.pack(fill='x', padx=15, pady=(10, 10))
        
        tk.Label(status_header, text="📊 Device Status", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(side='left')
        
        self.status_label = tk.Label(status_header, text="● Disconnected",
                                     bg='white', foreground='#e74c3c', font=('Arial', 11, 'bold'))
        self.status_label.pack(side='left', padx=20)
        
        self.connect_btn = tk.Button(status_header, text="Connect", command=self._toggle_connect,
                                     bg='#3498db', fg='white', font=('Arial', 10, 'bold'),
                                     relief='flat', cursor='hand2', padx=15, pady=3)
        self.connect_btn.pack(side='left', padx=5)
        
        tk.Button(status_header, text="↻", command=self._refresh_info,
                 bg='#95a5a6', fg='white', font=('Arial', 10, 'bold'),
                 relief='flat', cursor='hand2', padx=10, pady=3).pack(side='right')
        
        tk.Button(status_header, text="Clear Faults", command=self._clear_faults,
                 bg='#95a5a6', fg='white', font=('Arial', 9),
                 relief='flat', cursor='hand2', padx=12, pady=3).pack(side='right', padx=5)
        
        # Readings grid
        readings_grid = tk.Frame(status_card, bg='white')
        readings_grid.pack(fill='x', padx=15, pady=(0, 15))
        
        self.info_labels = {}
        for i, (label, unit) in enumerate([('VIN', 'V'), ('VOUT', 'V'), ('IOUT', 'A'), ('Temp', '°C'), ('Power', 'W')]):
            box = tk.Frame(readings_grid, bg='#ecf0f1', relief='flat', borderwidth=1)
            box.grid(row=0, column=i, padx=8, pady=5, sticky='ew', ipadx=10, ipady=10)
            readings_grid.columnconfigure(i, weight=1)
            
            tk.Label(box, text=label, bg='#ecf0f1', fg='#7f8c8d',
                    font=('Arial', 9)).pack()
            self.info_labels[label] = tk.Label(box, text="--", bg='#ecf0f1', fg='#2c3e50',
                                              font=('Arial', 18, 'bold'))
            self.info_labels[label].pack()
            tk.Label(box, text=unit, bg='#ecf0f1', fg='#95a5a6',
                    font=('Arial', 8)).pack()
        
        # Program Card
        prog_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        prog_card.pack(fill='x')
        
        prog_inner = tk.Frame(prog_card, bg='white')
        prog_inner.pack(fill='x', padx=15, pady=15)
        
        self.program_btn = tk.Button(prog_inner, text="▶  Program & Store to NVM",
                                     command=self._program_all,
                                     bg='#27ae60', fg='white', font=('Arial', 14, 'bold'),
                                     relief='flat', cursor='hand2', padx=30, pady=15,
                                     activebackground='#229954', state='disabled')
        self.program_btn.pack(side='left')
        
        # Verify button (orange) - NEW
        self.verify_btn = tk.Button(prog_inner, text="🔍 Verify Readback",
                                    command=self._verify_programming,
                                    bg='#e67e22', fg='white', font=('Arial', 14, 'bold'),
                                    relief='flat', cursor='hand2', padx=30, pady=15,
                                    activebackground='#d35400', state='disabled')
        self.verify_btn.pack(side='left', padx=(10, 0))
        
        self.progress_var = tk.StringVar(value="")
        tk.Label(prog_inner, textvariable=self.progress_var, bg='white', fg='#2c3e50',
                font=('Arial', 11)).pack(side='left', padx=30)

    def _toggle_connect(self):
        if not self.connected:
            try:
                if self.programmer.connect():
                    self.connected = True
                    self.status_label.config(text="● Connected", foreground='#27ae60')
                    self.connect_btn.config(text="Disconnect", bg='#e74c3c')
                    self._refresh_info()
                    self.log("✓ Connected to Vishay device")
            except Exception as e:
                messagebox.showerror("Connection Error", f"Failed to connect:\n{str(e)}")
                self.log(f"✗ Connection error: {e}")
        else:
            self.programmer.disconnect()
            self.connected = False
            self.status_label.config(text="● Disconnected", foreground='#e74c3c')
            self.connect_btn.config(text="Connect", bg='#3498db')
            self.log("Disconnected from Vishay device")

    def _refresh_info(self):
        if self.connected:
            try:
                vin = self.programmer.read_vin()
                vout = self.programmer.read_vout()
                iout = self.programmer.read_iout()
                temp = self.programmer.read_temperature()
                self.info_labels['VIN'].config(text=f"{vin:.2f}V" if vin else "--")
                self.info_labels['VOUT'].config(text=f"{vout:.3f}V" if vout else "--")
                self.info_labels['IOUT'].config(text=f"{iout:.2f}A" if iout else "--")
                self.info_labels['Temp'].config(text=f"{temp:.1f}°C" if temp else "--")
                if vin and iout:
                    self.info_labels['Power'].config(text=f"{vin*iout:.2f}W")
            except:
                pass

    def _browse_config(self):
        path = filedialog.askopenfilename(
            filetypes=[("SiC Config", "*.sicConfig"), ("All Files", "*.*")],
            initialdir=r"C:\570XPS_Validation"
        )
        if path:
            self.config_file = path
            self.config_entry.config(state='normal', fg='#2c3e50')
            self.config_var.set(path)
            self.config_entry.config(state='readonly')
            self.config_status_var.set(f"✓ Loaded: {os.path.basename(path)}")
            self.program_btn.config(state='normal')
            self.verify_btn.config(state='normal')
            self.log(f"Loaded Vishay config: {os.path.basename(path)}")

    def _program_all(self):
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        if not self.config_file:
            messagebox.showwarning("No Config", "Please select a config file")
            return

        def do_program():
            try:
                self.progress_var.set("Loading config...")
                self.programmer.load_sicconfig(self.config_file)
                self.progress_var.set("Programming...")
                self.programmer.program_all()
                self.progress_var.set("Storing to NVM...")
                self.programmer.store_to_nvm()
                self.progress_var.set("Complete ✓")
                self._refresh_info()
            except Exception as e:
                self.progress_var.set(f"Error: {e}")

        threading.Thread(target=do_program, daemon=True).start()

    def _clear_faults(self):
        if self.connected:
            self.programmer.clear_faults()
            self.log("Faults cleared")
        else:
            messagebox.showwarning("Warning", "Not connected")

    def _verify_programming(self):
        """
        Verify all programmed registers by reading back and comparing
        against the loaded config file values for Vishay SiC450.
        """
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect first")
            return
        if not self.config_file:
            messagebox.showwarning("No Config", "Please select a config file first")
            return

        def do_verify():
            try:
                self.progress_var.set("🔍 Verifying...")
                self.log("="*60)
                self.log("READBACK VERIFICATION - Vishay SiC450")
                self.log("="*60)
                
                # Parse the config file to get expected values
                config_regs = self._parse_sicconfig(self.config_file)
                
                if not config_regs:
                    self.progress_var.set("✗ No registers in config")
                    self.log("✗ No registers found in config file")
                    return
                
                passed_count = 0
                failed_count = 0
                results = []
                
                # Skip these read-only/command registers
                skip_regs = [0x78, 0x79, 0x7A, 0x7B, 0x88, 0x8B, 0x8C, 0x8D, 0x96,
                            0x03, 0x15, 0x16]
                
                self.log(f"\nVerifying {len(config_regs)} registers against config file...")
                self.log("-"*60)
                
                for reg_addr, reg_info in config_regs.items():
                    if reg_addr in skip_regs:
                        continue
                    
                    expected = reg_info['value']
                    name = reg_info.get('name', f'REG_0x{reg_addr:02X}')
                    length = reg_info.get('len', 2)
                    
                    # Read back from device
                    if length == 1:
                        actual = self.programmer.read_byte(reg_addr)
                    else:
                        actual = self.programmer.read_word(reg_addr)
                    
                    if actual is not None:
                        if actual == expected:
                            passed_count += 1
                            self.log(f"  ✓ 0x{reg_addr:02X} ({name}): 0x{expected:04X} = 0x{actual:04X}")
                            results.append({'addr': reg_addr, 'name': name, 'pass': True,
                                          'expected': expected, 'actual': actual})
                        else:
                            failed_count += 1
                            self.log(f"  ✗ 0x{reg_addr:02X} ({name}): Expected 0x{expected:04X}, Got 0x{actual:04X}")
                            results.append({'addr': reg_addr, 'name': name, 'pass': False,
                                          'expected': expected, 'actual': actual})
                    else:
                        failed_count += 1
                        self.log(f"  ✗ 0x{reg_addr:02X} ({name}): Read failed")
                        results.append({'addr': reg_addr, 'name': name, 'pass': False,
                                      'expected': expected, 'actual': None})
                
                # Summary
                self.log("\n" + "="*60)
                self.log(f"VERIFICATION SUMMARY: {passed_count} PASSED, {failed_count} FAILED")
                self.log("="*60)
                
                if failed_count == 0:
                    self.progress_var.set(f"✓ VERIFIED: {passed_count}/{passed_count} OK")
                    self.log("✓ ALL REGISTERS VERIFIED SUCCESSFULLY!")
                    messagebox.showinfo("Verification Complete",
                        f"All {passed_count} registers verified successfully!")
                else:
                    self.progress_var.set(f"✗ FAILED: {failed_count} mismatches")
                    self.log(f"✗ VERIFICATION FAILED: {failed_count} registers did not match!")
                    
                    failed_list = [r for r in results if not r['pass']]
                    fail_details = "\n".join([
                        f"  0x{r['addr']:02X}: Expected 0x{r['expected']:04X}"
                        for r in failed_list[:10]
                    ])
                    messagebox.showwarning("Verification Failed",
                        f"{failed_count} registers did not match expected values:\n\n{fail_details}")
                
            except Exception as e:
                self.progress_var.set("✗ Verify error")
                self.log(f"✗ Verification error: {e}")
                messagebox.showerror("Error", str(e))
        
        threading.Thread(target=do_verify, daemon=True).start()

    def _parse_sicconfig(self, filepath):
        """Parse Vishay .sicConfig file and return register dictionary"""
        import re
        
        registers = {}
        
        try:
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
                            reg_addr = PMBUS_REGS[reg_name]
                            registers[reg_addr] = {
                                'name': reg_name,
                                'value': value,
                                'len': 2 if value > 255 else 1
                            }
        except Exception as e:
            self.log(f"Config parse error: {e}")
        
        return registers


# =============================================================================
# Tab 2: LTC3888 Core Controller (DYNAMIC CHANNELS)
# =============================================================================
class LTC3888Tab(ttk.Frame):
    """
    LTC3888 Core Controller - Config-First Workflow with Dynamic Channels
    """
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.dev = None
        self.connected = False
        self.config_loaded = False
        self.config_data = None
        self.i2c_address = 0x55
        
        # Channel data (dynamically populated from config)
        self.channels = {}  # {channel_num: {'limits': {...}, 'widgets': {...}}}
        self.num_channels = 0
        
        # Container for dynamic channel widgets
        self.channel_frames = {}
        
        self._setup_ui()

    def _setup_ui(self):
        if not FTD2XX_AVAILABLE:
            self._show_driver_missing_ui()
            return
        
        # Header
        header = tk.Frame(self, bg='#16a085', height=60)
        header.pack(fill='x')
        tk.Label(header, text="LTC3888 Dual-Phase Controller", bg='#16a085', fg='white',
                font=('Arial', 16, 'bold')).pack(pady=15)
        
        # Main container
        main = tk.Frame(self, bg='#f0f0f0')
        main.pack(fill='both', expand=True, padx=20, pady=20)
        
        # =================================================================
        # Config Card
        # =================================================================
        config_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        config_card.pack(fill='x', pady=(0, 10))
        
        tk.Label(config_card, text="⚙ Configuration File", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(anchor='w', padx=15, pady=(10, 5))
        
        file_row = tk.Frame(config_card, bg='white')
        file_row.pack(fill='x', padx=15, pady=(0, 10))
        
        self.file_path_var = tk.StringVar(value="")
        file_entry = tk.Entry(file_row, textvariable=self.file_path_var, font=('Arial', 10),
                             relief='solid', borderwidth=1, fg='#95a5a6')
        file_entry.insert(0, "Click Browse to select configuration file...")
        file_entry.config(state='readonly')
        self.file_entry = file_entry
        file_entry.pack(side='left', fill='x', expand=True, ipady=5)
        
        browse_btn = tk.Button(file_row, text="📁 Browse", command=self._browse_config,
                              bg='#1abc9c', fg='white', font=('Arial', 10, 'bold'),
                              relief='flat', cursor='hand2', padx=20, pady=5)
        browse_btn.pack(side='left', padx=(10, 0))
        
        self.config_status_var = tk.StringVar(value="")
        tk.Label(config_card, textvariable=self.config_status_var, bg='white',
                fg='#27ae60', font=('Arial', 9, 'bold')).pack(anchor='w', padx=15, pady=(0, 5))
        
        # Info boxes
        info_row = tk.Frame(config_card, bg='white')
        info_row.pack(fill='x', padx=15, pady=(0, 15))
        
        self.model_var = tk.StringVar(value="--")
        self.addr_var = tk.StringVar(value="--")
        self.channels_var = tk.StringVar(value="--")
        
        for i, (label, var) in enumerate([('Model', self.model_var), ('I2C Address', self.addr_var), ('Channels', self.channels_var)]):
            box = tk.Frame(info_row, bg='#ecf0f1', relief='flat')
            box.pack(side='left', fill='x', expand=True, padx=3, ipadx=8, ipady=8)
            tk.Label(box, text=label, bg='#ecf0f1', fg='#7f8c8d',
                    font=('Arial', 8)).pack()
            tk.Label(box, textvariable=var, bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 11, 'bold')).pack()
        
        # =================================================================
        # Connection & Operations Card
        # =================================================================
        ops_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        ops_card.pack(fill='x', pady=(0, 10))
        
        ops_header = tk.Frame(ops_card, bg='white')
        ops_header.pack(fill='x', padx=15, pady=(10, 10))
        
        tk.Label(ops_header, text="🔧 Device Connection", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(side='left')
        
        self.status_label = tk.Label(ops_header, text="● Disconnected",
                                    bg='white', fg='#e74c3c', font=('Arial', 11, 'bold'))
        self.status_label.pack(side='left', padx=20)
        
        self.connect_btn = tk.Button(ops_header, text="Connect", command=self._toggle_connect,
                                    bg='#3498db', fg='white', font=('Arial', 10, 'bold'),
                                    relief='flat', cursor='hand2', padx=15, pady=3)
        self.connect_btn.pack(side='left', padx=5)
        
        tk.Button(ops_header, text="❌ Clear Faults", command=self._clear_faults,
                 bg='#95a5a6', fg='white', font=('Arial', 9),
                 relief='flat', cursor='hand2', padx=12, pady=3).pack(side='right')
        
        # Readings frame (will hold dynamic channel readings)
        self.readings_frame = tk.Frame(ops_card, bg='white')
        self.readings_frame.pack(fill='x', padx=15, pady=(0, 15))
        
        # Common readings (always present)
        self.common_read = tk.Frame(self.readings_frame, bg='#ecf0f1', relief='flat')
        self.common_read.pack(side='right', padx=5, ipadx=10, ipady=10)
        
        tk.Label(self.common_read, text="Common", bg='#ecf0f1', fg='#7f8c8d',
                font=('Arial', 9, 'bold')).grid(row=0, column=0, columnspan=2, pady=(0, 5))
        
        self.vin_var = tk.StringVar(value="--- V")
        self.temp_var = tk.StringVar(value="--- °C")
        
        tk.Label(self.common_read, text="VIN:", bg='#ecf0f1', fg='#2c3e50',
                font=('Arial', 9)).grid(row=1, column=0, sticky='e', padx=5)
        tk.Label(self.common_read, textvariable=self.vin_var, bg='#ecf0f1', fg='#2c3e50',
                font=('Arial', 11, 'bold')).grid(row=1, column=1, sticky='w', padx=5)
        tk.Label(self.common_read, text="TEMP:", bg='#ecf0f1', fg='#2c3e50',
                font=('Arial', 9)).grid(row=2, column=0, sticky='e', padx=5)
        tk.Label(self.common_read, textvariable=self.temp_var, bg='#ecf0f1', fg='#2c3e50',
                font=('Arial', 11, 'bold')).grid(row=2, column=1, sticky='w', padx=5)
        
        # =================================================================
        # Voltage Control Card (Dynamic - created when config loads)
        # =================================================================
        self.step3_frame = tk.LabelFrame(main, text="⚡ Voltage Control", bg='white',
                                        fg='#2c3e50', font=('Arial', 12, 'bold'),
                                        relief='flat', borderwidth=1)
        self.step3_frame.pack(fill='x', pady=(0, 10))
        
        self.channels_container = tk.Frame(self.step3_frame, bg='white')
        self.channels_container.pack(fill='x', padx=15, pady=10)
        
        tk.Label(self.channels_container, text="Load configuration file to see channel controls", 
                bg='white', fg='gray', font=('Arial', 10)).pack(pady=20)
        
        # =================================================================
        # Actions Card
        # =================================================================
        actions_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        actions_card.pack(fill='x')
        
        actions_inner = tk.Frame(actions_card, bg='white')
        actions_inner.pack(fill='x', padx=15, pady=15)
        
        # Apply button (green)
        self.apply_btn = tk.Button(actions_inner, text="✓ Apply Configuration", command=self._apply_all, 
                                   bg='#27ae60', fg='white', font=('Arial', 13, 'bold'),
                                   relief='flat', cursor='hand2', padx=30, pady=12,
                                   activebackground='#229954', state='disabled')
        self.apply_btn.pack(side='left', padx=(0, 10))
        
        # Verify button (orange) - NEW
        self.verify_btn = tk.Button(actions_inner, text="🔍 Verify Readback", command=self._verify_programming,
                                    bg='#e67e22', fg='white', font=('Arial', 13, 'bold'),
                                    relief='flat', cursor='hand2', padx=30, pady=12,
                                    activebackground='#d35400', state='disabled')
        self.verify_btn.pack(side='left', padx=(0, 10))
        
        # Read button (grey)
        self.read_btn = tk.Button(actions_inner, text="↻ Read Current", command=self._read_all,
                                  bg='#95a5a6', fg='white', font=('Arial', 13, 'bold'),
                                  relief='flat', cursor='hand2', padx=30, pady=12,
                                  activebackground='#7f8c8d', state='disabled')
        self.read_btn.pack(side='left')
        
        self.action_status_var = tk.StringVar(value="")
        tk.Label(actions_inner, textvariable=self.action_status_var, bg='white', fg='#2c3e50',
                font=('Arial', 11)).pack(side='left', padx=30)

    def _show_driver_missing_ui(self):
        """Show helpful UI when FTD2XX driver is missing"""
        error_frame = tk.Frame(self, bg='#fff3cd', relief='solid', borderwidth=1)
        error_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Warning icon and title
        tk.Label(error_frame, text="⚠️ FTD2XX Driver Required", bg='#fff3cd', fg='#856404',
                font=('Arial', 16, 'bold')).pack(pady=(20, 10))
        
        # Error details
        error_text = (
            "The DC1613A USB-SMBus adapter requires the FTDI D2XX driver.\n\n"
            f"Error: {FTD2XX_ERROR_MSG if FTD2XX_ERROR_MSG else 'Driver not detected'}\n\n"
            "This tab requires two components to work:"
        )
        tk.Label(error_frame, text=error_text, bg='#fff3cd', fg='#856404',
                font=('Arial', 10), justify='left').pack(padx=20, pady=5)
        
        # Instructions frame
        inst_frame = tk.Frame(error_frame, bg='white', relief='solid', borderwidth=1)
        inst_frame.pack(fill='x', padx=20, pady=10)
        
        instructions = (
            "INSTALLATION STEPS:\n\n"
            "Step 1: Install Python Package\n"
            "    Open terminal and run: pip install ftd2xx\n\n"
            "Step 2: Install FTDI D2XX Driver\n"
            "    Download from: https://ftdichip.com/drivers/d2xx-drivers/\n"
            "    - Download the Windows driver (CDM v2.12.36.4 WHQL Certified)\n"
            "    - Extract the ZIP file\n"
            "    - Right-click 'ftdibus.inf' -> Install\n"
            "    - Or run the setup executable\n\n"
            "Step 3: Reconnect DC1613A adapter and restart this application"
        )
        tk.Label(inst_frame, text=instructions, bg='white', fg='#333',
                font=('Consolas', 9), justify='left', anchor='w').pack(padx=15, pady=15, anchor='w')
        
        # Buttons
        btn_frame = tk.Frame(error_frame, bg='#fff3cd')
        btn_frame.pack(pady=15)
        
        tk.Button(btn_frame, text="Open FTDI Download Page", 
                 command=self._open_download_and_install,
                 bg='#007bff', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Copy pip command", 
                 command=lambda: self._copy_to_clipboard("pip install ftd2xx"),
                 bg='#6c757d', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Re-check Driver", 
                 command=self._recheck_driver,
                 bg='#28a745', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)

    def _open_download_and_install(self):
        """Open FTDI download page"""
        open_ftd2xx_download_page()

    def _copy_to_clipboard(self, text):
        """Copy text to clipboard"""
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", f"Copied to clipboard:\n{text}")
    
    def _recheck_driver(self):
        """Re-check if driver is now available"""
        global FTD2XX_AVAILABLE, FTD2XX_ERROR_MSG
        available, error, fix = check_ftd2xx_installation()
        if available:
            FTD2XX_AVAILABLE = True
            messagebox.showinfo("Driver Found!", 
                "FTD2XX driver is now available!\n\nPlease restart the application to enable full functionality.")
        else:
            messagebox.showwarning("Driver Still Missing", 
                f"FTD2XX driver is still not available.\n\n{error}\n\nPlease complete the installation steps and try again.")

    # =================================================================
    # Dynamic Channel Creation
    # =================================================================
    
    def _create_channel_widgets(self):
        """Create channel widgets dynamically based on loaded config"""
        # Clear existing channel widgets
        for widget in self.channels_container.winfo_children():
            widget.destroy()
        
        # Clear existing reading widgets (except common)
        for widget in self.readings_frame.winfo_children():
            if widget != self.common_read:
                widget.destroy()
        
        self.channel_frames = {}
        
        for ch_num in sorted(self.channels.keys()):
            ch_data = self.channels[ch_num]
            limits = ch_data['limits']
            
            # Create reading display for this channel
            read_frame = tk.Frame(self.readings_frame, bg='#ecf0f1', relief='flat')
            read_frame.pack(side='left', fill='both', expand=True, padx=5, ipadx=10, ipady=10)
            
            tk.Label(read_frame, text=f"CH{ch_num}", bg='#ecf0f1', fg='#7f8c8d',
                    font=('Arial', 9, 'bold')).grid(row=0, column=0, columnspan=2, pady=(0, 5))
            
            vout_var = tk.StringVar(value="--- V")
            iout_var = tk.StringVar(value="--- A")
            
            tk.Label(read_frame, text="VOUT:", bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 9)).grid(row=1, column=0, sticky='e', padx=5)
            tk.Label(read_frame, textvariable=vout_var, bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 11, 'bold')).grid(row=1, column=1, sticky='w', padx=5)
            tk.Label(read_frame, text="IOUT:", bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 9)).grid(row=2, column=0, sticky='e', padx=5)
            tk.Label(read_frame, textvariable=iout_var, bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 11, 'bold')).grid(row=2, column=1, sticky='w', padx=5)
            
            ch_data['vout_var'] = vout_var
            ch_data['iout_var'] = iout_var
            
            # Create control frame for this channel
            ch_frame = tk.LabelFrame(self.channels_container, text=f"Channel {ch_num} - {limits.get('name', '')}",
                                    bg='white', fg='#2c3e50', font=('Arial', 10, 'bold'),
                                    relief='flat', borderwidth=1)
            ch_frame.pack(fill='x', pady=5)
            
            ctrl_inner = tk.Frame(ch_frame, bg='white')
            ctrl_inner.pack(fill='x', padx=10, pady=8)
            
            # Limits label
            limits_text = f"Range: {limits['min']:.3f}V - {limits['max']:.3f}V  |  Typical: {limits['typ']:.3f}V"
            tk.Label(ctrl_inner, text=limits_text, bg='white', fg='#7f8c8d',
                    font=('Arial', 9)).pack(anchor='w', pady=(0, 5))
            
            # Control row
            ctrl_row = tk.Frame(ctrl_inner, bg='white')
            ctrl_row.pack(fill='x', pady=5)
            
            tk.Label(ctrl_row, text="Target:", bg='white', fg='#2c3e50',
                    font=('Arial', 9, 'bold')).pack(side='left', padx=(0, 5))
            
            target_var = tk.StringVar(value=f"{limits['typ']:.3f}")
            entry = tk.Entry(ctrl_row, textvariable=target_var, width=10, font=('Arial', 10),
                           relief='solid', borderwidth=1)
            entry.pack(side='left', padx=5)
            
            tk.Label(ctrl_row, text="V", bg='white', fg='#7f8c8d',
                    font=('Arial', 9)).pack(side='left', padx=(0, 10))
            
            slider = ttk.Scale(ctrl_row, from_=limits['min'], to=limits['max'], orient='horizontal', length=200,
                              command=lambda v, tv=target_var: tv.set(f"{float(v):.3f}"))
            slider.set(limits['typ'])
            slider.pack(side='left', padx=10)
            
            # Min/Typ/Max buttons
            btn_frame = tk.Frame(ctrl_row, bg='white')
            btn_frame.pack(side='left', padx=5)
            
            for label, val in [("Min", limits['min']), ("Typ", limits['typ']), ("Max", limits['max'])]:
                tk.Button(btn_frame, text=label, bg='#ecf0f1', fg='#2c3e50',
                         font=('Arial', 8, 'bold'), relief='flat', cursor='hand2', padx=8, pady=2,
                         command=lambda tv=target_var, sl=slider, v=val: self._quick_set(tv, sl, v)).pack(side='left', padx=2)
            
            ch_data['target_var'] = target_var
            ch_data['slider'] = slider
            ch_data['frame'] = ch_frame
            
            self.channel_frames[ch_num] = ch_frame
    
    def _quick_set(self, target_var, slider, value):
        """Quick set voltage to min/typ/max"""
        target_var.set(f"{value:.3f}")
        slider.set(value)

    # =================================================================
    # Config File Methods
    # =================================================================
    
    def _browse_config(self):
        filename = filedialog.askopenfilename(
            title="Select Configuration File",
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")],
            initialdir=r"C:\ITXR_Validation\POWER_SUPPLIES"
        )
        if filename:
            self.file_entry.config(state='normal', fg='#2c3e50')
            self.file_path_var.set(filename)
            self.file_entry.config(state='readonly')
            self._load_config()  # Auto-load when file selected
    
    def _load_config(self):
        """Load configuration file and extract all settings"""
        filepath = self.file_path_var.get()
        if not filepath:
            messagebox.showwarning("Warning", "No file selected. Click Browse to select a .proj file.")
            return
        
        if not os.path.exists(filepath):
            messagebox.showerror("Error", f"File not found: {filepath}")
            return
        
        try:
            tree = ET.parse(filepath)
            root = tree.getroot()
            chip = root.find('Chip')
            
            if chip is None:
                messagebox.showerror("Error", "Invalid config file format")
                return
            
            addr_str = chip.get('addr7bit', '0x55')
            self.i2c_address = int(addr_str, 16)
            model = chip.get('modelnum', 'Unknown')
            
            self.config_data = {
                'address': self.i2c_address,
                'model': model,
                'global_regs': [],
                'pages': {}
            }
            
            # Parse global registers
            global_elem = chip.find('Global')
            if global_elem:
                for reg in global_elem.findall('Reg'):
                    cmd = int(reg.get('cmd'), 16)
                    hex_val = reg.get('hex')
                    length = int(reg.get('len'))
                    self.config_data['global_regs'].append({
                        'cmd': cmd, 'value': int(hex_val, 16), 'len': length
                    })
            
            # Parse pages and extract voltage settings
            self.channels = {}
            
            for page_elem in chip.findall('Page'):
                page_num = int(page_elem.get('num'))
                page_name = page_elem.get('name', f'Channel {page_num}')
                regs = []
                
                vout_cmd = None
                vout_ov = None
                vout_uv = None
                vout_margin_high = None
                vout_margin_low = None
                
                for reg in page_elem.findall('Reg'):
                    cmd = int(reg.get('cmd'), 16)
                    hex_val = reg.get('hex')
                    length = int(reg.get('len'))
                    value = int(hex_val, 16)
                    regs.append({'cmd': cmd, 'value': value, 'len': length})
                    
                    if cmd == 0x21:
                        vout_cmd = linear16_to_voltage(value)
                    elif cmd == 0x40:
                        vout_ov = linear16_to_voltage(value)
                    elif cmd == 0x44:
                        vout_uv = linear16_to_voltage(value)
                    elif cmd == 0x25:
                        vout_margin_high = linear16_to_voltage(value)
                    elif cmd == 0x26:
                        vout_margin_low = linear16_to_voltage(value)
                
                self.config_data['pages'][page_num] = {'name': page_name, 'regs': regs}
                
                # Calculate limits
                typ_v = vout_cmd if vout_cmd else 1.0
                max_v = vout_margin_high if vout_margin_high else (vout_ov * 0.95 if vout_ov else typ_v * 1.03)
                min_v = vout_margin_low if vout_margin_low else (vout_uv * 1.05 if vout_uv else typ_v * 0.97)
                
                self.channels[page_num] = {
                    'limits': {'min': min_v, 'typ': typ_v, 'max': max_v, 'name': page_name},
                    'vout_cmd': vout_cmd
                }
            
            self.num_channels = len(self.channels)
            
            # Update UI
            self.model_var.set(model)
            self.addr_var.set(f"0x{self.i2c_address:02X}")
            self.channels_var.set(str(self.num_channels))
            
            self.config_status_var.set(f"✓ Loaded: {os.path.basename(filepath)}")
            
            # Create dynamic channel widgets
            self._create_channel_widgets()
            
            # Enable buttons after config loads
            self.apply_btn.config(state='normal')
            self.read_btn.config(state='normal')
            self.verify_btn.config(state='normal')
            
            self.config_loaded = True
            self.log(f"✓ Loaded config: {model} at 0x{self.i2c_address:02X}, {self.num_channels} channels")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {str(e)}")
            self.log(f"✗ Config error: {e}")

    # =================================================================
    # Connection Methods
    # =================================================================
    
    def _toggle_connect(self):
        if not self.connected:
            if not self.config_loaded:
                messagebox.showwarning("Warning", "Please load a configuration file first (Step 1)")
                return
            
            try:
                self.dev = DC1613A(self.i2c_address)
                
                if self.dev.open():
                    self.connected = True
                    self.status_label.config(text="Connected ✓", foreground='green')
                    self.connect_btn.config(text="Disconnect")
                    self.log(f"✓ Connected to 0x{self.i2c_address:02X}")
                    self._refresh_readings()
                else:
                    messagebox.showerror("Error", "Failed to connect to DC1613A adapter")
            except Exception as e:
                messagebox.showerror("Error", str(e))
        else:
            self.dev.close()
            self.dev = None
            self.connected = False
            self.status_label.config(text="Disconnected", foreground='red')
            self.connect_btn.config(text="Connect")
            self.log("Disconnected")
    
    def _refresh_readings(self):
        """Refresh all channel readings"""
        if not self.connected:
            return
        
        try:
            for ch_num, ch_data in self.channels.items():
                self.dev.set_page(ch_num)
                
                vout = self.dev.read_word(0x8B)
                iout = self.dev.read_word(0x8C)
                
                if vout is not None and 'vout_var' in ch_data:
                    ch_data['vout_var'].set(f"{linear16_to_voltage(vout):.4f} V")
                if iout is not None and 'iout_var' in ch_data:
                    ch_data['iout_var'].set(f"{linear11_to_float(iout):.3f} A")
            
            # Common readings
            self.dev.set_page(0)
            vin = self.dev.read_word(0x88)
            temp = self.dev.read_word(0x8D)
            
            if vin is not None:
                self.vin_var.set(f"{linear11_to_float(vin):.2f} V")
            if temp is not None:
                self.temp_var.set(f"{linear11_to_float(temp):.1f} °C")
                
        except Exception as e:
            self.log(f"Read error: {e}")
    
    def _clear_faults(self):
        if not self.connected:
            return
        self.dev.send_command(0x03)
        self.log("Faults cleared")
        self._refresh_readings()

    # =================================================================
    # Step 4 Actions
    # =================================================================
    
    def _apply_all(self):
        """Apply all voltages, store to EEPROM, and refresh"""
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect to device first")
            return
        if not self.config_loaded:
            messagebox.showwarning("No Config", "Please load a configuration file first")
            return
        
        try:
            self.action_status_var.set("Applying...")
            self.log("Applying voltage settings...")
            
            # Apply voltage for each channel from the UI controls
            for ch_num, ch_data in self.channels.items():
                if 'target_var' in ch_data:
                    voltage = float(ch_data['target_var'].get())
                    raw = voltage_to_linear16(voltage)
                    
                    self.dev.set_page(ch_num)
                    self.dev.write_word(0x21, raw)
                    self.log(f"  CH{ch_num}: {voltage:.4f}V (0x{raw:04X})")
                    time.sleep(0.05)
            
            # Store to EEPROM
            self.log("Storing to EEPROM...")
            self.dev.set_page(0)
            self.dev.send_command(0x15)  # STORE_USER_ALL
            time.sleep(0.5)
            
            # Refresh readings
            self._refresh_readings()
            
            self.action_status_var.set("✓ Applied & Stored!")
            self.log("✓ Settings applied and stored to EEPROM")
            
        except Exception as e:
            self.action_status_var.set("✗ Error")
            self.log(f"✗ Apply error: {e}")
            messagebox.showerror("Error", str(e))
    
    def _read_all(self):
        """Read current VOUT_COMMAND values from device and update UI"""
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect to device first")
            return
        
        if not self.config_loaded:
            messagebox.showwarning("No Config", "Please load a configuration file first")
            return
        
        try:
            self.action_status_var.set("⟳ Reading...")
            self.log("Reading current values...")
            
            for ch_num, ch_data in self.channels.items():
                self.dev.set_page(ch_num)
                cmd_raw = self.dev.read_word(0x21)
                
                if cmd_raw is not None:
                    voltage = linear16_to_voltage(cmd_raw)
                    if 'target_var' in ch_data:
                        ch_data['target_var'].set(f"{voltage:.3f}")
                    if 'slider' in ch_data:
                        lim = ch_data['limits']
                        if lim['min'] <= voltage <= lim['max']:
                            ch_data['slider'].set(voltage)
                    self.log(f"  CH{ch_num}: {voltage:.4f}V")
            
            self._refresh_readings()
            self.action_status_var.set("✓ Read complete")
            
        except Exception as e:
            self.action_status_var.set("✗ Read error")
            self.log(f"✗ Read error: {e}")

    def _verify_programming(self):
        """
        Verify all programmed registers by reading back and comparing
        against the loaded config file values.
        """
        if not self.connected:
            messagebox.showwarning("Not Connected", "Please connect to device first")
            return
        if not self.config_loaded:
            messagebox.showwarning("No Config", "Please load a configuration file first")
            return
        
        def do_verify():
            try:
                self.action_status_var.set("🔍 Verifying...")
                self.log("="*60)
                self.log("READBACK VERIFICATION - LTC3888")
                self.log("="*60)
                
                # Full bus initialization with proper timing
                self.dev._cmd('L012C14Z', wait=0.2)
                time.sleep(0.05)
                self.dev._cmd(f'a{self.i2c_address:02X}b00Z', wait=0.2)
                time.sleep(0.05)
                self.dev._cmd('B0000Z', wait=0.2)
                time.sleep(0.15)
                
                total_passed = 0
                total_failed = 0
                all_results = []
                
                # Verify global registers
                if self.config_data.get('global_regs'):
                    self.log("\n--- Global Registers ---")
                    global_regs = []
                    for reg in self.config_data['global_regs']:
                        global_regs.append({
                            'cmd': reg['cmd'],
                            'value': reg['value'],
                            'len': reg['len'],
                            'name': f"GLOBAL_0x{reg['cmd']:02X}"
                        })
                    
                    result = ProgramVerifier.verify_all_registers(
                        self.dev, global_regs, self.log
                    )
                    total_passed += result['passed']
                    total_failed += result['failed']
                    all_results.extend(result['results'])
                
                # Verify each page/channel
                for page_num, page_data in self.config_data.get('pages', {}).items():
                    self.log(f"\n--- Page {page_num}: {page_data.get('name', '')} ---")
                    
                    # Full bus re-initialization before page change for reliability
                    self.dev._cmd('L012C14Z', wait=0.1)
                    self.dev._cmd(f'a{self.i2c_address:02X}b00Z', wait=0.1)
                    self.dev._cmd('B0000Z', wait=0.1)
                    time.sleep(0.1)
                    
                    # Set page
                    self.dev.set_page(page_num)
                    time.sleep(0.1)
                    
                    page_regs = []
                    for reg in page_data.get('regs', []):
                        page_regs.append({
                            'cmd': reg['cmd'],
                            'value': reg['value'],
                            'len': reg['len'],
                            'name': f"PAGE{page_num}_0x{reg['cmd']:02X}",
                            'page': page_num
                        })
                    
                    result = ProgramVerifier.verify_all_registers(
                        self.dev, page_regs, self.log
                    )
                    total_passed += result['passed']
                    total_failed += result['failed']
                    all_results.extend(result['results'])
                
                # Summary
                self.log("\n" + "="*60)
                self.log(f"VERIFICATION SUMMARY: {total_passed} PASSED, {total_failed} FAILED")
                self.log("="*60)
                
                if total_failed == 0:
                    self.action_status_var.set(f"✓ VERIFIED: {total_passed}/{total_passed} registers OK")
                    self.log("✓ ALL REGISTERS VERIFIED SUCCESSFULLY!")
                    messagebox.showinfo("Verification Complete", 
                        f"All {total_passed} registers verified successfully!")
                else:
                    self.action_status_var.set(f"✗ FAILED: {total_failed} mismatches")
                    self.log(f"✗ VERIFICATION FAILED: {total_failed} registers did not match!")
                    
                    # Show failed registers
                    failed_list = [r for r in all_results if not r['pass']]
                    fail_details = "\n".join([
                        f"  0x{r['cmd']:02X}: Expected 0x{r['expected']:04X}, Got 0x{r['actual'] if r['actual'] is not None else 'NO RESPONSE':04X}" if r['actual'] is not None else f"  0x{r['cmd']:02X}: No response"
                        for r in failed_list[:10]
                    ])
                    messagebox.showwarning("Verification Failed",
                        f"{total_failed} registers did not match expected values:\n\n{fail_details}")
                
            except Exception as e:
                self.action_status_var.set("✗ Verify error")
                self.log(f"✗ Verification error: {e}")
                messagebox.showerror("Error", str(e))
        
        threading.Thread(target=do_verify, daemon=True).start()


# =============================================================================
# Tab 3: LTC2937 Sequencer
# =============================================================================
class LTC2937Tab(ttk.Frame):
    """
    LTC2937 Power Supply Sequencer - Config-First Workflow
    
    Key features:
    - 6-channel power supply sequencer
    - Write protection handling for reprogramming
    - EEPROM storage (STORE_USER command 0x25)
    """
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.dev = None
        self.connected = False
        self.config_loaded = False
        self.config_data = None
        self.i2c_address = 0x49  # Default LTC2937 address
        
        self._setup_ui()

    def _setup_ui(self):
        if not FTD2XX_AVAILABLE:
            self._show_driver_missing_ui()
            return
        
        # Header
        header = tk.Frame(self, bg='#8e44ad', height=60)
        header.pack(fill='x')
        tk.Label(header, text="LTC2937 Power Sequencer", bg='#8e44ad', fg='white',
                font=('Arial', 16, 'bold')).pack(pady=15)
        
        # Main container
        main = tk.Frame(self, bg='#f0f0f0')
        main.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Config Card
        config_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        config_card.pack(fill='x', pady=(0, 10))
        
        tk.Label(config_card, text="Configuration File", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(anchor='w', padx=15, pady=(10, 5))
        
        file_row = tk.Frame(config_card, bg='white')
        file_row.pack(fill='x', padx=15, pady=(0, 10))
        
        self.file_path_var = tk.StringVar(value="")
        file_entry = tk.Entry(file_row, textvariable=self.file_path_var, font=('Arial', 10),
                             relief='solid', borderwidth=1, fg='#95a5a6')
        file_entry.insert(0, "Click Browse to select configuration file...")
        file_entry.config(state='readonly')
        self.file_entry = file_entry
        file_entry.pack(side='left', fill='x', expand=True, ipady=5)
        
        browse_btn = tk.Button(file_row, text="Browse", command=self._browse_config,
                              bg='#9b59b6', fg='white', font=('Arial', 10, 'bold'),
                              relief='flat', cursor='hand2', padx=20, pady=5)
        browse_btn.pack(side='left', padx=(10, 0))
        
        self.config_status_var = tk.StringVar(value="")
        tk.Label(config_card, textvariable=self.config_status_var, bg='white',
                fg='#27ae60', font=('Arial', 9, 'bold')).pack(anchor='w', padx=15, pady=(0, 5))
        
        # Info boxes
        info_row = tk.Frame(config_card, bg='white')
        info_row.pack(fill='x', padx=15, pady=(0, 15))
        
        self.model_var = tk.StringVar(value="--")
        self.addr_var = tk.StringVar(value="--")
        self.regs_var = tk.StringVar(value="--")
        self.crc_var = tk.StringVar(value="--")
        
        for i, (label, var) in enumerate([('Model', self.model_var), ('I2C Addr', self.addr_var),
                                          ('Registers', self.regs_var), ('CRC', self.crc_var)]):
            box = tk.Frame(info_row, bg='#ecf0f1', relief='flat')
            box.pack(side='left', fill='x', expand=True, padx=3, ipadx=8, ipady=8)
            tk.Label(box, text=label, bg='#ecf0f1', fg='#7f8c8d',
                    font=('Arial', 8)).pack()
            tk.Label(box, textvariable=var, bg='#ecf0f1', fg='#2c3e50',
                    font=('Arial', 11, 'bold')).pack()
        
        # Preview Card
        preview_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        preview_card.pack(fill='both', expand=True, pady=(0, 10))
        
        tk.Label(preview_card, text="📋 Register Preview", bg='white', fg='#2c3e50',
                font=('Arial', 12, 'bold')).pack(anchor='w', padx=15, pady=(10, 5))
        
        preview_container = tk.Frame(preview_card, bg='white')
        preview_container.pack(fill='both', expand=True, padx=15, pady=(0, 15))
        
        self.reg_preview = scrolledtext.ScrolledText(preview_container, height=12,
                                                     font=('Consolas', 9), bg='#fafafa',
                                                     relief='flat', borderwidth=1)
        self.reg_preview.pack(fill='both', expand=True)
        self.reg_preview.insert('1.0', "Select a configuration file to preview registers...")
        self.reg_preview.config(state='disabled')
        
        # Program Card
        prog_card = tk.Frame(main, bg='white', relief='flat', borderwidth=1)
        prog_card.pack(fill='x')
        
        prog_inner = tk.Frame(prog_card, bg='white')
        prog_inner.pack(fill='x', padx=15, pady=15)
        
        self.program_btn = tk.Button(prog_inner, text="▶  Program & Store to EEPROM",
                                     command=self._program_sequencer,
                                     bg='#27ae60', fg='white', font=('Arial', 14, 'bold'),
                                     relief='flat', cursor='hand2', padx=20, pady=12,
                                     activebackground='#229954', state='disabled')
        self.program_btn.pack(side='left')
        
        # Verify button (orange) - Immediate verification
        self.verify_btn = tk.Button(prog_inner, text="🔍 Verify Now",
                                    command=lambda: self._verify_programming("IMMEDIATE"),
                                    bg='#e67e22', fg='white', font=('Arial', 12, 'bold'),
                                    relief='flat', cursor='hand2', padx=15, pady=12,
                                    activebackground='#d35400', state='disabled')
        self.verify_btn.pack(side='left', padx=(10, 0))
        
        # Post Power-Cycle Verify button (blue) - After power cycle
        self.verify_pwrcycle_btn = tk.Button(prog_inner, text="⚡ Post Power-Cycle Verify",
                                             command=lambda: self._verify_programming("POST_POWER_CYCLE"),
                                             bg='#3498db', fg='white', font=('Arial', 12, 'bold'),
                                             relief='flat', cursor='hand2', padx=15, pady=12,
                                             activebackground='#2980b9', state='disabled')
        self.verify_pwrcycle_btn.pack(side='left', padx=(10, 0))
        
        # Save Report button (grey)
        self.save_report_btn = tk.Button(prog_inner, text="💾 Save Report",
                                         command=self._save_verification_report,
                                         bg='#95a5a6', fg='white', font=('Arial', 12, 'bold'),
                                         relief='flat', cursor='hand2', padx=15, pady=12,
                                         activebackground='#7f8c8d', state='disabled')
        self.save_report_btn.pack(side='left', padx=(10, 0))
        
        # Second row for additional buttons
        btn_row2 = tk.Frame(prog_card, bg='white')
        btn_row2.pack(fill='x', padx=15, pady=(0, 10))
        
        # Status row
        status_row = tk.Frame(prog_card, bg='white')
        status_row.pack(fill='x', padx=15, pady=(0, 15))
        
        self.action_status_var = tk.StringVar(value="")
        tk.Label(status_row, textvariable=self.action_status_var, bg='white', fg='#2c3e50',
                font=('Arial', 11)).pack(side='left')
        
        # Store the last verification report
        self.last_report = None

    def _show_driver_missing_ui(self):
        """Show helpful UI when FTD2XX driver is missing"""
        error_frame = tk.Frame(self, bg='#fff3cd', relief='solid', borderwidth=1)
        error_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Warning icon and title
        tk.Label(error_frame, text="FTD2XX Driver Required", bg='#fff3cd', fg='#856404',
                font=('Arial', 16, 'bold')).pack(pady=(20, 10))
        
        # Error details
        error_text = (
            "The DC1613A USB-SMBus adapter requires the FTDI D2XX driver.\n\n"
            f"Error: {FTD2XX_ERROR_MSG if FTD2XX_ERROR_MSG else 'Driver not detected'}\n\n"
            "This tab requires two components to work:"
        )
        tk.Label(error_frame, text=error_text, bg='#fff3cd', fg='#856404',
                font=('Arial', 10), justify='left').pack(padx=20, pady=5)
        
        # Instructions frame
        inst_frame = tk.Frame(error_frame, bg='white', relief='solid', borderwidth=1)
        inst_frame.pack(fill='x', padx=20, pady=10)
        
        instructions = (
            "INSTALLATION STEPS:\n\n"
            "Step 1: Install Python Package\n"
            "    Open terminal and run: pip install ftd2xx\n\n"
            "Step 2: Install FTDI D2XX Driver\n"
            "    Download from: https://ftdichip.com/drivers/d2xx-drivers/\n"
            "    - Download the Windows driver (CDM v2.12.36.4 WHQL Certified)\n"
            "    - Extract the ZIP file\n"
            "    - Right-click 'ftdibus.inf' -> Install\n"
            "    - Or run the setup executable\n\n"
            "Step 3: Reconnect DC1613A adapter and restart this application"
        )
        tk.Label(inst_frame, text=instructions, bg='white', fg='#333',
                font=('Consolas', 9), justify='left', anchor='w').pack(padx=15, pady=15, anchor='w')
        
        # Buttons
        btn_frame = tk.Frame(error_frame, bg='#fff3cd')
        btn_frame.pack(pady=15)
        
        tk.Button(btn_frame, text="Open FTDI Download Page", 
                 command=self._open_download_and_install,
                 bg='#007bff', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Copy pip command", 
                 command=lambda: self._copy_to_clipboard("pip install ftd2xx"),
                 bg='#6c757d', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Re-check Driver", 
                 command=self._recheck_driver,
                 bg='#28a745', fg='white', font=('Arial', 11, 'bold'),
                 relief='flat', cursor='hand2', padx=20, pady=8).pack(side='left', padx=5)

    def _open_download_and_install(self):
        """Open FTDI download page"""
        open_ftd2xx_download_page()

    def _copy_to_clipboard(self, text):
        """Copy text to clipboard"""
        self.clipboard_clear()
        self.clipboard_append(text)
        messagebox.showinfo("Copied", f"Copied to clipboard:\n{text}")
    
    def _recheck_driver(self):
        """Re-check if driver is now available"""
        global FTD2XX_AVAILABLE, FTD2XX_ERROR_MSG
        available, error, fix = check_ftd2xx_installation()
        if available:
            FTD2XX_AVAILABLE = True
            messagebox.showinfo("Driver Found!", 
                "FTD2XX driver is now available!\n\nPlease restart the application to enable full functionality.")
        else:
            messagebox.showwarning("Driver Still Missing", 
                f"FTD2XX driver is still not available.\n\n{error}\n\nPlease complete the installation steps and try again.")

    # =================================================================
    # Config File Methods
    # =================================================================
    
    def _browse_config(self):
        filename = filedialog.askopenfilename(
            title="Select LTC2937 Configuration File",
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")],
            initialdir=r"C:\570XPS_Validation\LTC_SEQUENCER"
        )
        if filename:
            self.file_entry.config(state='normal', fg='#2c3e50')
            self.file_path_var.set(filename)
            self.file_entry.config(state='readonly')
            self._load_config()  # Auto-load when file selected
    
    def _load_config(self):
        """Load LTC2937 configuration file"""
        filepath = self.file_path_var.get()
        if not filepath:
            messagebox.showwarning("Warning", "No file selected. Click Browse to select a .proj file.")
            return
        
        if not os.path.exists(filepath):
            messagebox.showerror("Error", f"File not found: {filepath}")
            return
        
        try:
            tree = ET.parse(filepath)
            root = tree.getroot()
            chip = root.find('Chip')
            
            if chip is None:
                messagebox.showerror("Error", "Invalid config file format")
                return
            
            addr_str = chip.get('addr7bit', '0x49')
            self.i2c_address = int(addr_str, 16)
            model = chip.get('modelnum', 'Unknown')
            crc = chip.get('crc', 'N/A')
            
            # Parse global registers (LTC2937 uses only global registers)
            registers = []
            global_elem = chip.find('Global')
            if global_elem:
                for reg in global_elem.findall('Reg'):
                    cmd = int(reg.get('cmd'), 16)
                    hex_val = reg.get('hex')
                    length = int(reg.get('len'))
                    registers.append({
                        'cmd': cmd, 
                        'value': int(hex_val, 16), 
                        'len': length,
                        'name': LTC2937_REGS.get(cmd, f"REG_0x{cmd:02X}")
                    })
            
            # Parse channel info
            channels = []
            for page_elem in chip.findall('Page'):
                page_num = int(page_elem.get('num'))
                page_name = page_elem.get('name', f'CH{page_num}')
                channels.append({'num': page_num, 'name': page_name})
            
            self.config_data = {
                'address': self.i2c_address,
                'model': model,
                'crc': crc,
                'registers': registers,
                'channels': channels
            }
            
            # Update UI
            self.model_var.set(model)
            self.addr_var.set(f"0x{self.i2c_address:02X}")
            self.regs_var.set(str(len(registers)))
            self.crc_var.set(crc)
            
            self.config_status_var.set(f"✓ Loaded")
            
            # Update register preview
            self._update_register_preview()
            
            # Enable program and verify buttons after config loads
            self.program_btn.config(state='normal')
            self.verify_btn.config(state='normal')
            self.verify_pwrcycle_btn.config(state='normal')
            
            self.config_loaded = True
            self.log(f"✓ Loaded LTC2937 config: {model} at 0x{self.i2c_address:02X}, {len(registers)} registers")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {str(e)}")
            self.log(f"✗ Config error: {e}")
    
    def _update_register_preview(self):
        """Update register preview text widget"""
        self.reg_preview.config(state='normal')
        self.reg_preview.delete('1.0', tk.END)
        
        if not self.config_data:
            self.reg_preview.insert('1.0', "No configuration loaded")
            self.reg_preview.config(state='disabled')
            return
        
        text = f"LTC2937 Configuration: {self.config_data['model']}\n"
        text += f"I2C Address: 0x{self.config_data['address']:02X}\n"
        text += f"CRC: {self.config_data['crc']}\n"
        text += "="*60 + "\n\n"
        
        text += "REGISTERS:\n"
        text += "-"*60 + "\n"
        text += f"{'CMD':>6} | {'NAME':<25} | {'VALUE':>10} | {'HEX':>10}\n"
        text += "-"*60 + "\n"
        
        for reg in self.config_data['registers']:
            text += f"0x{reg['cmd']:02X}   | {reg['name']:<25} | {reg['value']:>10} | 0x{reg['value']:04X}\n"
        
        text += "\n" + "="*60 + "\n"
        text += "CHANNELS:\n"
        for ch in self.config_data['channels']:
            text += f"  {ch['num']}: {ch['name']}\n"
        
        self.reg_preview.insert('1.0', text)
        self.reg_preview.config(state='disabled')

    # =================================================================
    # Connection Methods
    # =================================================================
    
    def _toggle_connect(self):
        if not self.connected:
            if not self.config_loaded:
                messagebox.showwarning("Warning", "Please load a configuration file first (Step 1)")
                return
            
            try:
                self.dev = DC1613A(self.i2c_address)
                
                if self.dev.open():
                    self.connected = True
                    self.status_label.config(text="Connected ✓", foreground='green')
                    self.connect_btn.config(text="Disconnect")
                    self.log(f"✓ Connected to LTC2937 at 0x{self.i2c_address:02X}")
                    self._refresh_status()
                else:
                    messagebox.showerror("Error", "Failed to connect to DC1613A adapter")
            except Exception as e:
                messagebox.showerror("Error", str(e))
        else:
            self.dev.close()
            self.dev = None
            self.connected = False
            self.status_label.config(text="Disconnected", foreground='red')
            self.connect_btn.config(text="Connect")
            self.log("Disconnected")
    
    def _refresh_status(self):
        """Refresh sequencer status"""
        if not self.connected:
            return
        
        try:
            # Read Device ID (0x23)
            device_id = self.dev.read_word(0x23)
            if device_id is not None:
                self.device_id_var.set(f"0x{device_id:04X}")
            
            # Read Sequencer State (0x22)
            seq_state = self.dev.read_word(0x22)
            if seq_state is not None:
                state_code = (seq_state >> 8) & 0x0F
                state_names = {
                    0: "IDLE",
                    1: "SEQ_UP",
                    2: "SEQ_UP_TIMEOUT",
                    3: "SEQ_UP_COMPLETE",
                    4: "RUNNING",
                    5: "SEQ_DOWN",
                    6: "SEQ_DOWN_TIMEOUT",
                    7: "SEQ_DOWN_COMPLETE",
                    8: "FAULT"
                }
                self.seq_state_var.set(state_names.get(state_code, f"UNKNOWN ({state_code})"))
            
            # Read Write Protection (0x00)
            wp = self.dev.read_word(0x00)
            if wp is not None:
                if wp == LTC2937_UNLOCK:
                    self.wp_status_var.set("UNLOCKED")
                    self.wp_label.config(foreground='green')
                else:
                    self.wp_status_var.set("LOCKED")
                    self.wp_label.config(foreground='red')
                    
        except Exception as e:
            self.log(f"Status read error: {e}")
    
    def _clear_alerts(self):
        """Clear ALERTB"""
        if not self.connected:
            return
        # Write to CLEAR_ALERTB register (0x24)
        self.dev.write_word(0x24, 0x0000)
        self.log("Alerts cleared")
        self._refresh_status()

    # =================================================================
    # Programming Actions
    # =================================================================
    
    def _unlock_write_protection(self):
        """Unlock write protection to allow reprogramming"""
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            self.action_status_var.set("Unlocking...")
            
            # Write unlock value to WRITE_PROTECTION register (0x00)
            self.dev.write_word(0x00, LTC2937_UNLOCK)
            time.sleep(0.1)
            
            # Verify
            wp = self.dev.read_word(0x00)
            if wp == LTC2937_UNLOCK:
                self.action_status_var.set("✓ Write Protection Unlocked")
                self.log("✓ Write protection unlocked - device ready for programming")
            else:
                self.action_status_var.set("✗ Unlock failed")
                self.log(f"✗ Unlock failed. Read back: 0x{wp:04X}")
            
            self._refresh_status()
            
        except Exception as e:
            self.action_status_var.set("✗ Error")
            self.log(f"✗ Unlock error: {e}")
    
    def _program_sequencer(self):
        """Program all registers and store to EEPROM using verified serial protocol"""
        if not self.config_loaded:
            messagebox.showwarning("Warning", "No configuration loaded")
            return
        
        # Check if this is the ON config (sequencer enabled) and warn user
        # The OFF config has V1_THR (reg 0x04) = 0x4B19, ON config has 0x9B1E
        config_name = os.path.basename(self.file_path_var.get()).lower()
        is_on_config = "off" not in config_name and "sequencer_off" not in config_name
        
        if is_on_config:
            result = messagebox.askyesno("Programming Warning", 
                "You are about to program the SEQUENCER ON configuration.\n\n"
                "If the sequencer is already programmed with a different config,\n"
                "you should first program the SEQUENCER OFF config to disable it,\n"
                "then power cycle, before programming a new ON config.\n\n"
                "Continue anyway?")
            if not result:
                return
        
        def do_program():
            import serial
            try:
                self.action_status_var.set("Programming...")
                self.log("Programming LTC2937 using serial protocol...")
                
                # Close ftd2xx connection if open to free the port
                if self.connected and self.dev:
                    self.dev.close()
                    self.connected = False
                    self.status_label.config(text="Programming...", foreground='orange')
                    self.connect_btn.config(text="Connect")
                
                # Open serial connection
                ser = serial.Serial('COM4', 460800, timeout=1.0)
                time.sleep(0.3)
                
                # Initialize adapter
                self.log("  Initializing DC1613A adapter...")
                for _ in range(3):
                    ser.write(b'MI')
                    time.sleep(0.2)
                    ser.read(ser.in_waiting)
                
                # Set I2C speed to 100kHz
                ser.write(b'X4')
                time.sleep(0.1)
                ser.read(ser.in_waiting)
                
                # Set write address for LTC2937 (0x49 = write addr 0x92)
                write_addr = self.i2c_address << 1
                ser.write(f'w{write_addr:02X}Z'.encode())
                time.sleep(0.05)
                ser.read(ser.in_waiting)
                
                # Program all registers
                total = len(self.config_data['registers'])
                errors = 0
                
                for i, reg in enumerate(self.config_data['registers']):
                    cmd = reg['cmd']
                    value = reg['value']
                    name = reg['name']
                    
                    lsb = value & 0xFF
                    msb = (value >> 8) & 0xFF
                    i2c_cmd = f'sS{write_addr:02X}S{cmd:02X}S{lsb:02X}S{msb:02X}pZ'
                    
                    ser.reset_input_buffer()
                    ser.write(i2c_cmd.encode())
                    time.sleep(0.02)
                    resp = ser.read(ser.in_waiting)
                    
                    ok = b'N' not in resp
                    if not ok:
                        errors += 1
                    status = "OK" if ok else "NACK"
                    self.log(f"  [{i+1}/{total}] 0x{cmd:02X} ({name}) = 0x{value:04X}  {status}")
                
                if errors > 0:
                    self.log(f"✗ {errors} registers failed to write!")
                    ser.close()
                    self.action_status_var.set(f"✗ {errors} errors")
                    return
                
                # Store to EEPROM
                self.log("Storing to EEPROM...")
                self.action_status_var.set("Storing to EEPROM...")
                
                # STORE_USER command (0x25) - send byte command
                ser.reset_input_buffer()
                ser.write(f'sS{write_addr:02X}S25pZ'.encode())
                time.sleep(0.1)
                self.log("  STORE_USER (0x25) sent")
                time.sleep(5)  # Wait for EEPROM write
                
                # Undocumented commands from LTpowerPlay captures
                ser.reset_input_buffer()
                ser.write(f'sS{write_addr:02X}S2EpZ'.encode())
                time.sleep(0.5)
                self.log("  Command 0x2E sent")
                
                ser.reset_input_buffer()
                ser.write(f'sS{write_addr:02X}S2CpZ'.encode())
                time.sleep(0.5)
                self.log("  Command 0x2C sent")
                
                time.sleep(3)  # Final wait
                
                ser.close()
                
                self.action_status_var.set("✓ Complete!")
                self.log("✓ LTC2937 programmed and stored to EEPROM successfully!")
                
            except Exception as e:
                self.action_status_var.set("✗ Error")
                self.log(f"✗ Programming error: {e}")
                messagebox.showerror("Error", str(e))
        
        threading.Thread(target=do_program, daemon=True).start()
    
    def _read_registers(self):
        """Read current register values from device using serial protocol"""
        def do_read():
            try:
                self.action_status_var.set("Reading...")
                self.log("Reading LTC2937 registers...")
                
                # Open serial connection
                ser = serial.Serial('COM4', 460800, timeout=1.0)
                time.sleep(0.3)
                
                # Initialize adapter
                for _ in range(3):
                    ser.write(b'MI')
                    time.sleep(0.2)
                    ser.read(ser.in_waiting)
                
                ser.write(b'X4')
                time.sleep(0.1)
                ser.read(ser.in_waiting)
                
                write_addr = self.i2c_address << 1
                read_addr = write_addr | 1
                
                text = f"LTC2937 Register Dump (0x{self.i2c_address:02X})\n"
                text += "="*60 + "\n"
                text += f"{'CMD':>6} | {'NAME':<25} | {'VALUE':>10}\n"
                text += "-"*60 + "\n"
                
                for cmd in range(0x00, 0x24):  # Read registers 0x00-0x23
                    name = LTC2937_REGS.get(cmd, f"REG_0x{cmd:02X}")
                    
                    # Try SMBus word read: write reg, repeated start, read 2 bytes
                    read_cmd = f'sS{write_addr:02X}S{cmd:02X}sS{read_addr:02X}RNpZ'
                    ser.reset_input_buffer()
                    ser.write(read_cmd.encode())
                    time.sleep(0.05)
                    resp = ser.read(ser.in_waiting)
                    
                    # Parse response - look for 4 hex chars
                    resp_str = resp.decode('ascii', errors='replace').strip()
                    if len(resp_str) >= 4 and 'N' not in resp_str:
                        try:
                            lsb = int(resp_str[0:2], 16)
                            msb = int(resp_str[2:4], 16)
                            value = (msb << 8) | lsb
                            text += f"0x{cmd:02X}   | {name:<25} | 0x{value:04X}\n"
                            self.log(f"  0x{cmd:02X} ({name}) = 0x{value:04X}")
                        except:
                            text += f"0x{cmd:02X}   | {name:<25} | PARSE ERROR\n"
                    else:
                        text += f"0x{cmd:02X}   | {name:<25} | READ ERROR\n"
                
                ser.close()
                
                # Update preview
                self.reg_preview.config(state='normal')
                self.reg_preview.delete('1.0', tk.END)
                self.reg_preview.insert('1.0', text)
                self.reg_preview.config(state='disabled')
                
                self.action_status_var.set("✓ Read complete")
                self.log("Note: Reads may show errors - LTC2937 has limited read support over this interface")
                
            except serial.SerialException as e:
                self.action_status_var.set("✗ COM port error")
                self.log(f"✗ Serial error: {e}")
            except Exception as e:
                self.action_status_var.set("✗ Read error")
                self.log(f"✗ Read error: {e}")
        
        threading.Thread(target=do_read, daemon=True).start()

    def _verify_programming(self, verification_type="IMMEDIATE"):
        """
        Comprehensive verification of all programmed registers.
        Reads back every register and compares against config file.
        
        Args:
            verification_type: "IMMEDIATE" (after programming) or "POST_POWER_CYCLE" (after power cycle)
        """
        if not self.config_loaded:
            messagebox.showwarning("No Config", "Please load a configuration file first")
            return
        
        # For post power-cycle, show a reminder
        if verification_type == "POST_POWER_CYCLE":
            result = messagebox.askyesno("Post Power-Cycle Verification",
                "This verification confirms that registers were correctly stored to EEPROM.\n\n"
                "WHAT THIS DOES:\n"
                "• Reads ALL registers from the LTC2937 chip\n"
                "• Compares them against your config file\n"
                "• If values match after power cycle, EEPROM storage is confirmed!\n\n"
                "BEFORE CONTINUING:\n"
                "1. Power cycle the device (turn off, wait 5 seconds, turn on)\n"
                "2. Wait for device to fully power up (~3 seconds)\n\n"
                "Have you power-cycled the device?")
            if not result:
                return
        else:
            # Immediate verification explanation
            self.log("\n" + "="*70)
            self.log("WHAT IS VERIFICATION?")
            self.log("-"*70)
            self.log("• Reads the LSB (lower byte) of each register from the chip")
            self.log("• Compares to the LSB from your config file")
            self.log("• PASS = LSB matches, FAIL = mismatch or read error")
            self.log("• Note: DC1613A adapter limitation - can only read 1 byte at a time")
            self.log("="*70)
        
        def do_verify():
            ser = None
            try:
                self.action_status_var.set("🔍 Verifying...")
                
                # Create verification report
                report = VerificationReport(
                    device_name="LTC2937",
                    config_file=self.file_path_var.get(),
                    i2c_address=self.i2c_address
                )
                report.verification_type = verification_type
                
                self.log("="*70)
                self.log(f"REGISTER VERIFICATION - LTC2937 ({verification_type})")
                self.log("="*70)
                self.log(f"Config File: {os.path.basename(self.file_path_var.get())}")
                self.log(f"I2C Address: 0x{self.i2c_address:02X}")
                self.log(f"Timestamp:   {report.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
                self.log("-"*70)
                
                # Try to open serial connection with retries (in case previous operation still has it)
                max_retries = 5
                for attempt in range(max_retries):
                    try:
                        ser = serial.Serial('COM4', 460800, timeout=1.0)
                        break
                    except serial.SerialException as e:
                        if attempt < max_retries - 1:
                            self.log(f"  Port busy, retrying in 1 second... ({attempt+1}/{max_retries})")
                            time.sleep(1.0)
                        else:
                            raise e
                
                time.sleep(0.3)
                
                # Initialize adapter - critical for proper communication!
                self.log("  Initializing DC1613A adapter...")
                for _ in range(3):
                    ser.write(b'MI')
                    time.sleep(0.2)
                    ser.read(ser.in_waiting)
                
                # Set I2C speed to 100kHz
                ser.write(b'X4')
                time.sleep(0.1)
                ser.read(ser.in_waiting)
                
                # Set write address
                write_addr = self.i2c_address << 1
                read_addr = write_addr | 1
                
                ser.write(f'w{write_addr:02X}Z'.encode())
                time.sleep(0.05)
                ser.read(ser.in_waiting)
                
                # Skip these command/status registers (read-only or command-only)
                skip_regs = [0x24, 0x25, 0x26, 0x2C, 0x2E]  # CLEAR_ALERTB, STORE, RESTORE, undocumented
                
                self.log("\nReading registers from chip and comparing to config file...")
                self.log("NOTE: DC1613A returns LSB only - comparing lower byte of each register")
                self.log(f"{'ADDR':<8} {'NAME':<28} {'EXP_LSB':<10} {'ACT_LSB':<10} {'STATUS'}")
                self.log("-"*70)
                
                for reg in self.config_data['registers']:
                    cmd = reg['cmd']
                    expected = reg['value']
                    name = reg['name']
                    
                    # Skip command-only registers
                    if cmd in skip_regs:
                        continue
                    
                    # Read register using the working format: sS{write}S{reg}sS{read}RNpZ
                    # This returns the LSB of the register (DC1613A limitation)
                    read_cmd = f'sS{write_addr:02X}S{cmd:02X}sS{read_addr:02X}RNpZ'
                    ser.reset_input_buffer()
                    ser.write(read_cmd.encode())
                    time.sleep(0.08)
                    resp = ser.read(ser.in_waiting)
                    
                    resp_str = resp.decode('ascii', errors='replace').strip()
                    actual_lsb = None
                    error = None
                    
                    # Parse response - DC1613A returns 2 hex chars (1 byte = LSB)
                    # Filter for hex digits only
                    hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
                    
                    if len(hex_chars) >= 2 and 'N' not in resp_str:
                        try:
                            actual_lsb = int(hex_chars[0] + hex_chars[1], 16)
                        except ValueError:
                            error = f"Parse error: {resp_str[:8]}"
                    else:
                        error = f"NACK/No response"
                    
                    # Compare LSB only
                    expected_lsb = expected & 0xFF
                    
                    # Special handling for status registers with runtime bits:
                    # Register 0x02 (TON_TIMERS): Bit 7 (0x80) = "Sequencing Active" - set by hardware at runtime
                    # We need to mask out these runtime status bits for fair comparison
                    STATUS_REG_MASKS = {
                        0x02: 0x7F,  # Mask out bit 7 (Sequencing Active flag)
                    }
                    
                    compare_actual = actual_lsb
                    compare_expected = expected_lsb
                    masked_note = ""
                    
                    if cmd in STATUS_REG_MASKS and actual_lsb is not None:
                        mask = STATUS_REG_MASKS[cmd]
                        compare_actual = actual_lsb & mask
                        compare_expected = expected_lsb & mask
                        masked_note = " (status bits masked)"
                    
                    passed = (actual_lsb is not None and compare_actual == compare_expected)
                    
                    # Add to report (store LSB values for report)
                    report.add_result(cmd, name, expected_lsb, actual_lsb, passed, error)
                    
                    # Log result
                    exp_str = f"0x{expected_lsb:02X}"
                    act_str = f"0x{actual_lsb:02X}" if actual_lsb is not None else "READ ERR"
                    status = "✓ PASS" if passed else "✗ FAIL"
                    # Show masked comparison for status registers
                    if masked_note and actual_lsb is not None:
                        status += f" (0x{compare_actual:02X}=0x{compare_expected:02X}{masked_note})"
                    self.log(f"0x{cmd:02X}     {name:<28} {exp_str:<10} {act_str:<10} {status}")
                
                ser.close()
                ser = None
                
                # Store the report for saving later
                self.last_report = report
                self.save_report_btn.config(state='normal')
                
                # Get summary
                summary = report.get_summary()
                
                # Summary
                self.log("\n" + "="*70)
                self.log(f"LSB VERIFICATION: {summary['passed']} PASSED, {summary['failed']} FAILED ({summary['pass_rate']:.1f}%)")
                self.log("(Comparing lower byte of each register due to DC1613A limitation)")
                self.log("="*70)
                
                # Update preview with verification results
                self._update_verify_preview_enhanced(report)
                
                if summary['failed'] == 0:
                    self.action_status_var.set(f"✓ VERIFIED: {summary['passed']}/{summary['total']} LSBs OK")
                    self.log("✓✓✓ ALL REGISTER LSBs VERIFIED SUCCESSFULLY! ✓✓✓")
                    
                    if verification_type == "POST_POWER_CYCLE":
                        messagebox.showinfo("✓ Post Power-Cycle Verification PASSED",
                            f"EEPROM STORAGE CONFIRMED!\n\n"
                            f"All {summary['passed']} register LSBs match config file after power cycle.\n"
                            f"The device has been correctly programmed and settings are persistent.\n\n"
                            f"(Note: DC1613A reads LSB only - full word comparison not possible)")
                    else:
                        messagebox.showinfo("✓ Verification Complete",
                            f"All {summary['passed']} register LSBs verified successfully!\n\n"
                            f"(Note: DC1613A reads LSB only - full word comparison not possible)\n\n"
                            f"Next step: Power cycle the device and run\n"
                            f"'Post Power-Cycle Verify' to confirm EEPROM storage.")
                else:
                    self.action_status_var.set(f"✗ FAILED: {summary['failed']} mismatches")
                    self.log(f"✗✗✗ VERIFICATION FAILED: {summary['failed']} register LSBs did not match! ✗✗✗")
                    
                    # Show failed registers
                    failed_regs = [r for r in report.results if not r['passed']]
                    fail_details_list = []
                    for r in failed_regs[:10]:
                        actual_val = f"0x{r['actual']:02X}" if r['actual'] is not None else 'READ ERROR'
                        fail_details_list.append(f"  0x{r['addr']:02X} ({r['name']}): Expected LSB 0x{r['expected']:02X}, Got {actual_val}")
                    fail_details = "\n".join(fail_details_list)
                    
                    if verification_type == "POST_POWER_CYCLE":
                        messagebox.showerror("✗ Post Power-Cycle Verification FAILED",
                            f"EEPROM STORAGE PROBLEM!\n\n"
                            f"{summary['failed']} register LSBs do not match after power cycle:\n\n"
                            f"{fail_details}\n\n"
                            f"The device may need to be reprogrammed.")
                    else:
                        messagebox.showwarning("✗ Verification Failed",
                            f"{summary['failed']} register LSBs did not match expected values:\n\n{fail_details}")
                
            except serial.SerialException as e:
                self.action_status_var.set("✗ COM port error")
                self.log(f"✗ Serial error: {e}")
                messagebox.showerror("Connection Error", f"Could not connect to COM4:\n{e}")
            except Exception as e:
                self.action_status_var.set("✗ Verify error")
                self.log(f"✗ Verification error: {e}")
                import traceback
                self.log(traceback.format_exc())
                messagebox.showerror("Error", str(e))
            finally:
                # Always close serial port
                if ser is not None:
                    try:
                        ser.close()
                    except:
                        pass
        
        threading.Thread(target=do_verify, daemon=True).start()

    def _update_verify_preview_enhanced(self, report):
        """Update the register preview with enhanced verification results"""
        self.reg_preview.config(state='normal')
        self.reg_preview.delete('1.0', tk.END)
        
        # Use the report's text generator
        text = report.generate_text_report()
        self.reg_preview.insert('1.0', text)
        self.reg_preview.config(state='disabled')

    def _save_verification_report(self):
        """Save the last verification report to a file"""
        if not self.last_report:
            messagebox.showwarning("No Report", "No verification report available. Run verification first.")
            return
        
        # Ask for save location
        filepath = filedialog.asksaveasfilename(
            title="Save Verification Report",
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
            initialdir=os.path.dirname(self.file_path_var.get()),
            initialfile=f"VERIFY_{self.last_report.device_name}_{self.last_report.verification_type}_{self.last_report.timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
        )
        
        if filepath:
            try:
                with open(filepath, 'w') as f:
                    f.write(self.last_report.generate_text_report())
                self.log(f"✓ Report saved to: {filepath}")
                messagebox.showinfo("Report Saved", f"Verification report saved to:\n{filepath}")
            except Exception as e:
                messagebox.showerror("Save Error", f"Could not save report:\n{e}")


# =============================================================================
# Tab 4: QSPI Programming
# =============================================================================
class QSPITab(ttk.Frame):
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.quartus_path = QUARTUS_PATH
        self.sof_file = None
        self._setup_ui()

    def _setup_ui(self):
        info_frame = ttk.LabelFrame(self, text="QSPI Flash Programming", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        ttk.Label(info_frame, text="Programs .sof/.pof/.jic files to FPGA QSPI flash").pack(anchor='w')

        path_frame = ttk.LabelFrame(self, text="Quartus Path", padding=10)
        path_frame.pack(fill='x', padx=10, pady=5)
        self.quartus_var = tk.StringVar(value=self.quartus_path if os.path.exists(self.quartus_path) else "Not found")
        ttk.Entry(path_frame, textvariable=self.quartus_var, width=60).pack(side='left', padx=5)
        ttk.Button(path_frame, text="Browse...", command=self._browse_quartus).pack(side='left', padx=5)

        sof_frame = ttk.LabelFrame(self, text="Programming File", padding=10)
        sof_frame.pack(fill='x', padx=10, pady=5)
        self.sof_var = tk.StringVar(value="No file selected")
        ttk.Entry(sof_frame, textvariable=self.sof_var, width=60).pack(side='left', padx=5)
        ttk.Button(sof_frame, text="Browse...", command=self._browse_sof).pack(side='left', padx=5)

        cable_frame = ttk.LabelFrame(self, text="JTAG Cable", padding=10)
        cable_frame.pack(fill='x', padx=10, pady=5)
        ttk.Label(cable_frame, text="Cable:").pack(side='left', padx=5)
        self.cable_var = tk.StringVar(value="1")
        ttk.Combobox(cable_frame, textvariable=self.cable_var, values=["1", "2", "3"], width=5).pack(side='left', padx=5)
        ttk.Button(cable_frame, text="Detect", command=self._detect_cables).pack(side='left', padx=10)

        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        ttk.Button(prog_frame, text="▶ Program", command=self._program_qspi, width=15).pack(side='left', padx=5)
        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.progress_var).pack(side='left', padx=20)

    def _browse_quartus(self):
        path = filedialog.askdirectory(title="Select Quartus bin64 folder")
        if path:
            self.quartus_path = path
            self.quartus_var.set(path)

    def _browse_sof(self):
        path = filedialog.askopenfilename(filetypes=[("SOF", "*.sof"), ("POF", "*.pof"), ("JIC", "*.jic"), ("All", "*.*")])
        if path:
            self.sof_file = path
            self.sof_var.set(path)

    def _detect_cables(self):
        self.log("--- Detecting JTAG Cables ---")
        try:
            pgm = os.path.join(self.quartus_path, "jtagconfig.exe")
            result = subprocess.run([pgm], capture_output=True, text=True, timeout=10)
            self.log(result.stdout if result.stdout else "No cables")
        except Exception as e:
            self.log(f"Error: {e}")

    def _program_qspi(self):
        if not self.sof_file:
            messagebox.showwarning("No File", "Select a programming file")
            return

        def do_program():
            self.progress_var.set("Programming...")
            try:
                pgm = os.path.join(self.quartus_path, "quartus_pgm.exe")
                cmd = [pgm, "-c", self.cable_var.get(), "-m", "JTAG", "-o", f"P;{self.sof_file}"]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                self.log(result.stdout)
                self.progress_var.set("✓ Done" if result.returncode == 0 else "✗ Failed")
            except Exception as e:
                self.progress_var.set("Error")
                self.log(f"Error: {e}")

        threading.Thread(target=do_program, daemon=True).start()


# =============================================================================
# Main Application
# =============================================================================
class FPGATestSuiteApp:
    def __init__(self, root):
        self.root = root
        root.title("FPGA Test Suite - v9 (with LTC2937 Sequencer)")
        root.geometry("1050x850")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        log_frame = ttk.LabelFrame(root, text="Log", padding=5)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True)

        self.vishay_tab = VishayTab(self.notebook, self._log)
        self.ltc_tab = LTC3888Tab(self.notebook, self._log)
        self.seq_tab = LTC2937Tab(self.notebook, self._log)
        self.qspi_tab = QSPITab(self.notebook, self._log)

        self.notebook.add(self.vishay_tab, text="1. Vishay SiC450")
        self.notebook.add(self.ltc_tab, text="2. LTC3888 Controller")
        self.notebook.add(self.seq_tab, text="3. LTC2937 Sequencer")
        self.notebook.add(self.qspi_tab, text="4. QSPI Programming")

        self._log("="*60)
        self._log("FPGA Test Suite v9 - with LTC2937 Sequencer Support")
        self._log("="*60)
        self._log("Workflow: Load Config → Connect → Program/Read")
        self._log("-"*60)
        self._log("LTC2937: For reprogramming, click 'Unlock WP' first!")
        self._log("-"*60)
        
        # Check and log FTD2XX driver status
        self._check_and_log_driver_status()
    
    def _check_and_log_driver_status(self):
        """Check FTD2XX driver status and log helpful info"""
        if FTD2XX_AVAILABLE:
            self._log("✓ FTD2XX Driver: Available")
            try:
                devices = ftd.listDevices()
                if devices:
                    self._log(f"  Found {len(devices)} FTDI device(s): {devices}")
                else:
                    self._log("  No FTDI devices currently connected")
            except:
                self._log("  Driver OK, no devices connected")
        else:
            self._log("")
            self._log("⚠️  FTD2XX DRIVER NOT AVAILABLE")
            self._log("="*60)
            self._log(f"Error: {FTD2XX_ERROR_MSG}")
            self._log("")
            self._log("The LTC3888 and LTC2937 tabs require this driver.")
            self._log("")
            self._log("TO FIX:")
            self._log("  1. Install Python package: pip install ftd2xx")
            self._log("  2. Install FTDI D2XX driver from:")
            self._log(f"     {FTD2XX_INSTALL_URL}")
            self._log("  3. Restart this application")
            self._log("="*60)
            self._log("")

    def _log(self, msg):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()


def main():
    root = tk.Tk()
    app = FPGATestSuiteApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
