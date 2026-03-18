"""
FPGA Test Suite GUI - v6 (Combined)
=====================================
- Tab 1: Vishay SiC450 Power Supply (Direct USB via WinUSB)
- Tab 2: LTC3888 Core Controller (Direct USB via DC1613A - WORKING PROTOCOL)
- Tab 3: QSPI Programming (Quartus quartus_pgm)

This version uses the VERIFIED WORKING DC1613A protocol:
- Byte read: sS{wa}S{reg}sS{ra}QZ  (Q command)
- Word read: w{reg}Z               (built-in PMBus word read)
- Write: sS{wa}S{reg}S{data}pZ
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import subprocess
import os
import time
import xml.etree.ElementTree as ET

# Try to import ftd2xx for DC1613A
try:
    import ftd2xx as ftd
    FTD2XX_AVAILABLE = True
except ImportError:
    FTD2XX_AVAILABLE = False

# Try to import Vishay programmer
try:
    from vishay_programmer_v6 import VishayProgrammer, PMBUS_REGS as VISHAY_REGS
    VISHAY_AVAILABLE = True
except ImportError:
    VISHAY_AVAILABLE = False
    VISHAY_REGS = {}

QUARTUS_PATH = r'C:\altera_pro\25.3.1\qprogrammer\quartus\bin64'


# =============================================================================
# DC1613A Driver (Verified Working Protocol)
# =============================================================================
class DC1613A:
    """DC1613A USB-SMBus Adapter Driver - VERIFIED WORKING PROTOCOL"""
    
    def __init__(self, addr=0x55):
        self.addr = addr
        self.wa = addr << 1        # Write address
        self.ra = (addr << 1) | 1  # Read address
        self.h = None
        self.connected = False
        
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
            
            # Initialize DC1613A
            self._cmd('L012C14Z')  # 100kHz I2C
            self._cmd(f'a{self.addr:02X}b00Z')  # Set address
            self._cmd('B0000Z')    # Bus config
            self.connected = True
            return True
        except Exception as e:
            self.connected = False
            return False
        
    def close(self):
        if self.h:
            try:
                self.h.close()
            except:
                pass
        self.connected = False
        
    def set_address(self, addr):
        """Change target I2C address"""
        self.addr = addr
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
        if self.connected:
            self._cmd(f'a{self.addr:02X}b00Z')
            
    def _cmd(self, c, wait=0.15):
        if not self.h:
            return ''
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_byte(self, reg):
        """Read single byte using Q command"""
        c = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}QZ'
        r = self._cmd(c)
        if len(r) == 2:
            return int(r, 16)
        return None
    
    def read_word(self, reg):
        """Read word using w command (PMBus word read)"""
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_byte(self, reg, data):
        """Write single byte"""
        c = f'sS{self.wa:02X}S{reg:02X}S{data:02X}pZ'
        return self._cmd(c)
    
    def write_word(self, reg, data):
        """Write word (LSB first per PMBus)"""
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(c)
    
    def send_command(self, cmd):
        """Send command byte only (no data)"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)
    
    def set_page(self, page):
        """Set PAGE register"""
        return self.write_byte(0x00, page)


# =============================================================================
# PMBus Utility Functions
# =============================================================================
def voltage_to_linear16(voltage, exponent=-12):
    """Convert voltage to LINEAR16 format"""
    mantissa = int(voltage * (2 ** (-exponent)))
    return mantissa & 0xFFFF


def linear16_to_voltage(raw, exponent=-12):
    """Convert LINEAR16 to voltage"""
    return raw * (2 ** exponent)


def linear11_to_float(raw):
    """Convert LINEAR11 to float"""
    mantissa = raw & 0x7FF
    if mantissa >= 1024:
        mantissa -= 2048
    exp = (raw >> 11) & 0x1F
    if exp >= 16:
        exp -= 32
    return mantissa * (2 ** exp)


# PMBus register names
PMBUS_REGS = {
    0x00: 'PAGE',
    0x01: 'OPERATION',
    0x02: 'ON_OFF_CONFIG',
    0x03: 'CLEAR_FAULTS',
    0x10: 'WRITE_PROTECT',
    0x15: 'STORE_USER_ALL',
    0x16: 'RESTORE_USER_ALL',
    0x20: 'VOUT_MODE',
    0x21: 'VOUT_COMMAND',
    0x24: 'VOUT_MAX',
    0x25: 'VOUT_MARGIN_HIGH',
    0x26: 'VOUT_MARGIN_LOW',
    0x40: 'VOUT_OV_FAULT_LIMIT',
    0x44: 'VOUT_UV_FAULT_LIMIT',
    0x79: 'STATUS_WORD',
    0x88: 'READ_VIN',
    0x8B: 'READ_VOUT',
    0x8C: 'READ_IOUT',
    0x8D: 'READ_TEMPERATURE_1',
    0x98: 'PMBUS_REVISION',
    0xAD: 'MFR_SPECIAL_ID',
}


# =============================================================================
# Tab 1: Vishay SiC450 Power Supply
# =============================================================================
class VishayTab(ttk.Frame):
    """Tab for Vishay SiC450 Power Supply Programming"""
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
            ttk.Label(self, text="This module requires WinUSB driver for USB-to-I2C adapter",
                     font=('Arial', 10)).pack()
            return

        # Status frame
        status_frame = ttk.LabelFrame(self, text="Connection Status", padding=10)
        status_frame.pack(fill='x', padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Disconnected", 
                                      foreground='red', font=('Arial', 12, 'bold'))
        self.status_label.pack(side='left')
        
        self.connect_btn = ttk.Button(status_frame, text="Connect", command=self._toggle_connect)
        self.connect_btn.pack(side='right', padx=5)
        
        # Device info
        info_frame = ttk.LabelFrame(self, text="Live Readings", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        self.info_labels = {}
        for i, label in enumerate(['VIN', 'VOUT', 'IOUT', 'Temp', 'Power']):
            ttk.Label(info_frame, text=f"{label}:", font=('Arial', 10)).grid(row=0, column=i*2, padx=5)
            self.info_labels[label] = ttk.Label(info_frame, text="--", font=('Arial', 12, 'bold'))
            self.info_labels[label].grid(row=0, column=i*2+1, padx=5)
        
        ttk.Button(info_frame, text="↻ Refresh", command=self._refresh_info).grid(row=0, column=10, padx=10)

        # Config file selection
        config_frame = ttk.LabelFrame(self, text="Configuration File", padding=10)
        config_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(config_frame, text="Config File:").pack(side='left')
        self.config_var = tk.StringVar(value="No file selected")
        ttk.Label(config_frame, textvariable=self.config_var, width=50).pack(side='left', padx=10)
        ttk.Button(config_frame, text="Browse...", command=self._browse_config).pack(side='left', padx=5)

        # Programming controls
        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        
        btn_frame = ttk.Frame(prog_frame)
        btn_frame.pack(fill='x')

        ttk.Button(btn_frame, text="▶ Program All", command=self._program_all, width=20).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Clear Faults", command=self._clear_faults, width=15).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Store NVM", command=self._store_nvm, width=15).pack(side='left', padx=5)
        
        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.progress_var).pack(pady=5)

    def _toggle_connect(self):
        if not self.connected:
            try:
                if self.programmer.connect():
                    self.connected = True
                    self.status_label.config(text="Connected ✓", foreground='green')
                    self.connect_btn.config(text="Disconnect")
                    self._refresh_info()
            except Exception as e:
                self.log(f"Connection error: {e}")
        else:
            self.programmer.disconnect()
            self.connected = False
            self.status_label.config(text="Disconnected", foreground='red')
            self.connect_btn.config(text="Connect")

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
            title="Select Vishay Config File",
            filetypes=[("SiC Config", "*.sicConfig"), ("All Files", "*.*")]
        )
        if path:
            self.config_file = path
            self.config_var.set(os.path.basename(path))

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

    def _store_nvm(self):
        if self.connected:
            self.programmer.store_to_nvm()
            self.log("Stored to NVM")


# =============================================================================
# Tab 2: LTC3888 Core Controller (WORKING PROTOCOL)
# =============================================================================
class LTC3888Tab(ttk.Frame):
    """Tab for LTC3888 Core Controller - Uses verified working DC1613A protocol"""
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.dev = None
        self.connected = False
        self.config_data = None
        
        # Voltage limits (can be updated from config file)
        self.limits = {
            0: {'min': 0.825, 'typ': 0.850, 'max': 0.876, 'name': 'VCORE'},
            1: {'min': 1.164, 'typ': 1.200, 'max': 1.236, 'name': 'VMEM'}
        }
        
        self._setup_ui()

    def _setup_ui(self):
        if not FTD2XX_AVAILABLE:
            ttk.Label(self, text="ftd2xx module not available", 
                     font=('Arial', 12)).pack(pady=50)
            ttk.Label(self, text="Install with: pip install ftd2xx",
                     font=('Arial', 10)).pack()
            return

        # Create notebook for sub-tabs
        sub_notebook = ttk.Notebook(self)
        sub_notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Sub-tab 1: Connection & Status
        status_tab = ttk.Frame(sub_notebook)
        sub_notebook.add(status_tab, text='Connection & Status')
        self._setup_status_tab(status_tab)
        
        # Sub-tab 2: Voltage Control
        voltage_tab = ttk.Frame(sub_notebook)
        sub_notebook.add(voltage_tab, text='Voltage Control')
        self._setup_voltage_tab(voltage_tab)
        
        # Sub-tab 3: Config File
        config_tab = ttk.Frame(sub_notebook)
        sub_notebook.add(config_tab, text='Config File')
        self._setup_config_tab(config_tab)
        
        # Sub-tab 4: Raw Registers
        reg_tab = ttk.Frame(sub_notebook)
        sub_notebook.add(reg_tab, text='Raw Registers')
        self._setup_register_tab(reg_tab)

    def _setup_status_tab(self, parent):
        # Connection frame
        conn_frame = ttk.LabelFrame(parent, text="Connection", padding=10)
        conn_frame.pack(fill='x', padx=10, pady=5)
        
        conn_row = ttk.Frame(conn_frame)
        conn_row.pack(fill='x')
        
        ttk.Label(conn_row, text="I2C Address (hex):").pack(side='left', padx=5)
        self.addr_var = tk.StringVar(value="55")
        ttk.Entry(conn_row, textvariable=self.addr_var, width=6).pack(side='left', padx=5)
        
        self.status_label = ttk.Label(conn_row, text="Disconnected", 
                                      foreground='red', font=('Arial', 12, 'bold'))
        self.status_label.pack(side='left', padx=20)
        
        self.connect_btn = ttk.Button(conn_row, text="Connect", command=self._toggle_connect, width=12)
        self.connect_btn.pack(side='right', padx=5)
        
        # Device info
        info_frame = ttk.LabelFrame(parent, text="Device Info", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        self.info_text = tk.Text(info_frame, height=4, width=70)
        self.info_text.pack(padx=5, pady=5)
        
        # Live readings
        readings_frame = ttk.LabelFrame(parent, text="Live Readings", padding=10)
        readings_frame.pack(fill='x', padx=10, pady=5)
        
        # Channel 0
        ch0_frame = ttk.LabelFrame(readings_frame, text="Channel 0 (VCORE)")
        ch0_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.ch0_vout_var = tk.StringVar(value="--- V")
        self.ch0_iout_var = tk.StringVar(value="--- A")
        self.ch0_cmd_var = tk.StringVar(value="--- V")
        
        ttk.Label(ch0_frame, text="READ_VOUT:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_vout_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(ch0_frame, text="READ_IOUT:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_iout_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, padx=5)
        ttk.Label(ch0_frame, text="VOUT_CMD:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_cmd_var, font=('Arial', 14, 'bold')).grid(row=2, column=1, padx=5)
        
        # Channel 1
        ch1_frame = ttk.LabelFrame(readings_frame, text="Channel 1 (VMEM)")
        ch1_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.ch1_vout_var = tk.StringVar(value="--- V")
        self.ch1_iout_var = tk.StringVar(value="--- A")
        self.ch1_cmd_var = tk.StringVar(value="--- V")
        
        ttk.Label(ch1_frame, text="READ_VOUT:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_vout_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(ch1_frame, text="READ_IOUT:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_iout_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, padx=5)
        ttk.Label(ch1_frame, text="VOUT_CMD:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_cmd_var, font=('Arial', 14, 'bold')).grid(row=2, column=1, padx=5)
        
        # Common
        common_frame = ttk.LabelFrame(readings_frame, text="Common")
        common_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.vin_var = tk.StringVar(value="--- V")
        self.temp_var = tk.StringVar(value="--- °C")
        self.status_word_var = tk.StringVar(value="0x----")
        
        ttk.Label(common_frame, text="VIN:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.vin_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(common_frame, text="TEMP:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.temp_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, padx=5)
        ttk.Label(common_frame, text="STATUS:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.status_word_var, font=('Arial', 12)).grid(row=2, column=1, padx=5)
        
        # Buttons
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="↻ Refresh Readings", command=self._refresh_readings).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Clear Faults", command=self._clear_faults).pack(side='left', padx=5)

    def _setup_voltage_tab(self, parent):
        # Channel 0 settings
        ch0_frame = ttk.LabelFrame(parent, text="Channel 0 (VCORE)", padding=10)
        ch0_frame.pack(fill='x', padx=10, pady=5)
        
        self.ch0_limits_label = ttk.Label(ch0_frame, 
            text=f"Limits: Min={self.limits[0]['min']:.3f}V | Typ={self.limits[0]['typ']:.3f}V | Max={self.limits[0]['max']:.3f}V")
        self.ch0_limits_label.pack(anchor='w')
        
        ch0_row = ttk.Frame(ch0_frame)
        ch0_row.pack(fill='x', pady=5)
        
        ttk.Label(ch0_row, text="Target Voltage (V):").pack(side='left', padx=5)
        self.ch0_target_var = tk.StringVar(value="0.850")
        ttk.Entry(ch0_row, textvariable=self.ch0_target_var, width=10).pack(side='left', padx=5)
        
        self.ch0_slider = ttk.Scale(ch0_row, from_=self.limits[0]['min'], to=self.limits[0]['max'], 
                                     orient='horizontal', length=250, command=self._ch0_slider_changed)
        self.ch0_slider.set(0.850)
        self.ch0_slider.pack(side='left', padx=10)
        
        ch0_btn_row = ttk.Frame(ch0_frame)
        ch0_btn_row.pack(fill='x', pady=5)
        
        ttk.Button(ch0_btn_row, text="Set Min", command=lambda: self._set_ch0_voltage(self.limits[0]['min'])).pack(side='left', padx=5)
        ttk.Button(ch0_btn_row, text="Set Typ", command=lambda: self._set_ch0_voltage(self.limits[0]['typ'])).pack(side='left', padx=5)
        ttk.Button(ch0_btn_row, text="Set Max", command=lambda: self._set_ch0_voltage(self.limits[0]['max'])).pack(side='left', padx=5)
        ttk.Button(ch0_btn_row, text="Apply CH0", command=self._apply_ch0, width=12).pack(side='right', padx=5)
        
        # Channel 1 settings
        ch1_frame = ttk.LabelFrame(parent, text="Channel 1 (VMEM)", padding=10)
        ch1_frame.pack(fill='x', padx=10, pady=5)
        
        self.ch1_limits_label = ttk.Label(ch1_frame, 
            text=f"Limits: Min={self.limits[1]['min']:.3f}V | Typ={self.limits[1]['typ']:.3f}V | Max={self.limits[1]['max']:.3f}V")
        self.ch1_limits_label.pack(anchor='w')
        
        ch1_row = ttk.Frame(ch1_frame)
        ch1_row.pack(fill='x', pady=5)
        
        ttk.Label(ch1_row, text="Target Voltage (V):").pack(side='left', padx=5)
        self.ch1_target_var = tk.StringVar(value="1.200")
        ttk.Entry(ch1_row, textvariable=self.ch1_target_var, width=10).pack(side='left', padx=5)
        
        self.ch1_slider = ttk.Scale(ch1_row, from_=self.limits[1]['min'], to=self.limits[1]['max'], 
                                     orient='horizontal', length=250, command=self._ch1_slider_changed)
        self.ch1_slider.set(1.200)
        self.ch1_slider.pack(side='left', padx=10)
        
        ch1_btn_row = ttk.Frame(ch1_frame)
        ch1_btn_row.pack(fill='x', pady=5)
        
        ttk.Button(ch1_btn_row, text="Set Min", command=lambda: self._set_ch1_voltage(self.limits[1]['min'])).pack(side='left', padx=5)
        ttk.Button(ch1_btn_row, text="Set Typ", command=lambda: self._set_ch1_voltage(self.limits[1]['typ'])).pack(side='left', padx=5)
        ttk.Button(ch1_btn_row, text="Set Max", command=lambda: self._set_ch1_voltage(self.limits[1]['max'])).pack(side='left', padx=5)
        ttk.Button(ch1_btn_row, text="Apply CH1", command=self._apply_ch1, width=12).pack(side='right', padx=5)
        
        # Actions
        action_frame = ttk.LabelFrame(parent, text="Actions", padding=10)
        action_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(action_frame, text="Apply All Channels", command=self._apply_all, width=18).pack(side='left', padx=10)
        ttk.Button(action_frame, text="Store to EEPROM", command=self._store_eeprom, width=18).pack(side='left', padx=10)
        ttk.Button(action_frame, text="Restore from EEPROM", command=self._restore_eeprom, width=18).pack(side='left', padx=10)
        ttk.Button(action_frame, text="Read Current Values", command=self._read_current_voltages, width=18).pack(side='left', padx=10)

    def _setup_config_tab(self, parent):
        # File selection
        file_frame = ttk.LabelFrame(parent, text="Configuration File (.proj)", padding=10)
        file_frame.pack(fill='x', padx=10, pady=5)
        
        self.file_path_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_path_var, width=60).pack(side='left', padx=5, pady=5)
        ttk.Button(file_frame, text="Browse...", command=self._browse_config).pack(side='left', padx=5)
        ttk.Button(file_frame, text="Load", command=self._load_config).pack(side='left', padx=5)
        
        # Parsed info
        info_frame = ttk.LabelFrame(parent, text="Loaded Configuration", padding=10)
        info_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.config_info_text = tk.Text(info_frame, height=6, width=70)
        self.config_info_text.pack(fill='x', padx=5, pady=5)
        
        # Register tree
        tree_frame = ttk.Frame(info_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        columns = ('Page', 'Register', 'Name', 'Hex Value', 'Decoded')
        self.config_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=10)
        
        for col in columns:
            self.config_tree.heading(col, text=col)
            self.config_tree.column(col, width=100)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.config_tree.yview)
        self.config_tree.configure(yscrollcommand=scrollbar.set)
        
        self.config_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Apply buttons
        apply_frame = ttk.Frame(parent)
        apply_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(apply_frame, text="Apply Config to Device", command=self._apply_config, width=20).pack(side='left', padx=5)
        ttk.Button(apply_frame, text="Apply & Store to EEPROM", command=self._apply_and_store, width=22).pack(side='left', padx=5)

    def _setup_register_tab(self, parent):
        # Read frame
        read_frame = ttk.LabelFrame(parent, text="Read Register", padding=10)
        read_frame.pack(fill='x', padx=10, pady=5)
        
        read_row = ttk.Frame(read_frame)
        read_row.pack(fill='x')
        
        ttk.Label(read_row, text="Page:").pack(side='left', padx=5)
        self.read_page_var = tk.StringVar(value="0")
        ttk.Entry(read_row, textvariable=self.read_page_var, width=5).pack(side='left', padx=5)
        
        ttk.Label(read_row, text="Register (hex):").pack(side='left', padx=5)
        self.read_reg_var = tk.StringVar(value="21")
        ttk.Entry(read_row, textvariable=self.read_reg_var, width=8).pack(side='left', padx=5)
        
        ttk.Label(read_row, text="Size:").pack(side='left', padx=5)
        self.read_size_var = tk.StringVar(value="word")
        ttk.Combobox(read_row, textvariable=self.read_size_var, values=['byte', 'word'], width=6).pack(side='left', padx=5)
        
        ttk.Button(read_row, text="Read", command=self._read_register, width=8).pack(side='left', padx=10)
        
        self.read_result_var = tk.StringVar(value="")
        ttk.Label(read_row, textvariable=self.read_result_var, font=('Courier', 12, 'bold')).pack(side='left', padx=10)
        
        # Write frame
        write_frame = ttk.LabelFrame(parent, text="Write Register", padding=10)
        write_frame.pack(fill='x', padx=10, pady=5)
        
        write_row = ttk.Frame(write_frame)
        write_row.pack(fill='x')
        
        ttk.Label(write_row, text="Page:").pack(side='left', padx=5)
        self.write_page_var = tk.StringVar(value="0")
        ttk.Entry(write_row, textvariable=self.write_page_var, width=5).pack(side='left', padx=5)
        
        ttk.Label(write_row, text="Register (hex):").pack(side='left', padx=5)
        self.write_reg_var = tk.StringVar(value="21")
        ttk.Entry(write_row, textvariable=self.write_reg_var, width=8).pack(side='left', padx=5)
        
        ttk.Label(write_row, text="Value (hex):").pack(side='left', padx=5)
        self.write_val_var = tk.StringVar(value="0DAE")
        ttk.Entry(write_row, textvariable=self.write_val_var, width=10).pack(side='left', padx=5)
        
        ttk.Label(write_row, text="Size:").pack(side='left', padx=5)
        self.write_size_var = tk.StringVar(value="word")
        ttk.Combobox(write_row, textvariable=self.write_size_var, values=['byte', 'word'], width=6).pack(side='left', padx=5)
        
        ttk.Button(write_row, text="Write", command=self._write_register, width=8).pack(side='left', padx=10)
        
        # Command frame
        cmd_frame = ttk.LabelFrame(parent, text="Send Command (No Data)", padding=10)
        cmd_frame.pack(fill='x', padx=10, pady=5)
        
        cmd_row = ttk.Frame(cmd_frame)
        cmd_row.pack(fill='x')
        
        ttk.Label(cmd_row, text="Command (hex):").pack(side='left', padx=5)
        self.cmd_var = tk.StringVar(value="15")
        ttk.Entry(cmd_row, textvariable=self.cmd_var, width=8).pack(side='left', padx=5)
        
        ttk.Button(cmd_row, text="Send", command=self._send_cmd, width=8).pack(side='left', padx=10)
        
        ttk.Label(cmd_row, text="0x03=CLEAR_FAULTS, 0x15=STORE_USER_ALL, 0x16=RESTORE_USER_ALL", 
                 font=('Arial', 9)).pack(side='left', padx=10)

    # === Connection Methods ===
    
    def _toggle_connect(self):
        if not self.connected:
            try:
                addr = int(self.addr_var.get(), 16)
                self.dev = DC1613A(addr)
                
                if self.dev.open():
                    self.connected = True
                    self.status_label.config(text="Connected ✓", foreground='green')
                    self.connect_btn.config(text="Disconnect")
                    self.log(f"✓ Connected to LTC3888 at 0x{addr:02X}")
                    self._read_device_info()
                    self._refresh_readings()
                else:
                    messagebox.showerror("Error", "Failed to connect to DC1613A adapter")
            except Exception as e:
                messagebox.showerror("Error", str(e))
                self.log(f"✗ Connection error: {e}")
        else:
            self.dev.close()
            self.dev = None
            self.connected = False
            self.status_label.config(text="Disconnected", foreground='red')
            self.connect_btn.config(text="Connect")
            self.log("Disconnected")
    
    def _read_device_info(self):
        if not self.connected:
            return
        
        self.info_text.delete('1.0', 'end')
        
        pmbus_rev = self.dev.read_byte(0x98)
        mfr_id = self.dev.read_word(0xAD)
        
        self.info_text.insert('end', f"PMBus Revision: 0x{pmbus_rev:02X}\n" if pmbus_rev else "PMBus Revision: N/A\n")
        self.info_text.insert('end', f"MFR_SPECIAL_ID: 0x{mfr_id:04X}\n" if mfr_id else "MFR_SPECIAL_ID: N/A\n")
        self.info_text.insert('end', f"I2C Address: 0x{self.dev.addr:02X}\n")
        self.info_text.insert('end', f"Channels: 2\n")
    
    def _refresh_readings(self):
        if not self.connected:
            return
        
        try:
            # Channel 0
            self.dev.set_page(0)
            vout_0 = self.dev.read_word(0x8B)
            iout_0 = self.dev.read_word(0x8C)
            cmd_0 = self.dev.read_word(0x21)
            
            if vout_0 is not None:
                self.ch0_vout_var.set(f"{linear16_to_voltage(vout_0):.4f} V")
            if iout_0 is not None:
                self.ch0_iout_var.set(f"{linear11_to_float(iout_0):.3f} A")
            if cmd_0 is not None:
                self.ch0_cmd_var.set(f"{linear16_to_voltage(cmd_0):.4f} V")
            
            # Channel 1
            self.dev.set_page(1)
            vout_1 = self.dev.read_word(0x8B)
            iout_1 = self.dev.read_word(0x8C)
            cmd_1 = self.dev.read_word(0x21)
            
            if vout_1 is not None:
                self.ch1_vout_var.set(f"{linear16_to_voltage(vout_1):.4f} V")
            if iout_1 is not None:
                self.ch1_iout_var.set(f"{linear11_to_float(iout_1):.3f} A")
            if cmd_1 is not None:
                self.ch1_cmd_var.set(f"{linear16_to_voltage(cmd_1):.4f} V")
            
            # Common
            self.dev.set_page(0)
            vin = self.dev.read_word(0x88)
            temp = self.dev.read_word(0x8D)
            status = self.dev.read_word(0x79)
            
            if vin is not None:
                self.vin_var.set(f"{linear11_to_float(vin):.2f} V")
            if temp is not None:
                self.temp_var.set(f"{linear11_to_float(temp):.1f} °C")
            if status is not None:
                self.status_word_var.set(f"0x{status:04X}")
                
        except Exception as e:
            self.log(f"Read error: {e}")
    
    def _clear_faults(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        self.dev.send_command(0x03)
        self.log("Faults cleared")
        self._refresh_readings()

    # === Voltage Control Methods ===
    
    def _ch0_slider_changed(self, val):
        self.ch0_target_var.set(f"{float(val):.3f}")
    
    def _ch1_slider_changed(self, val):
        self.ch1_target_var.set(f"{float(val):.3f}")
    
    def _set_ch0_voltage(self, voltage):
        self.ch0_target_var.set(f"{voltage:.3f}")
        self.ch0_slider.set(voltage)
    
    def _set_ch1_voltage(self, voltage):
        self.ch1_target_var.set(f"{voltage:.3f}")
        self.ch1_slider.set(voltage)
    
    def _apply_ch0(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        try:
            voltage = float(self.ch0_target_var.get())
            if voltage < self.limits[0]['min'] or voltage > self.limits[0]['max']:
                if not messagebox.askyesno("Warning", f"Voltage {voltage}V is outside limits. Continue?"):
                    return
            
            raw = voltage_to_linear16(voltage)
            self.dev.set_page(0)
            self.dev.write_word(0x21, raw)
            self.log(f"CH0 set to {voltage:.4f}V (0x{raw:04X})")
            self._refresh_readings()
        except ValueError:
            messagebox.showerror("Error", "Invalid voltage value")
    
    def _apply_ch1(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        try:
            voltage = float(self.ch1_target_var.get())
            if voltage < self.limits[1]['min'] or voltage > self.limits[1]['max']:
                if not messagebox.askyesno("Warning", f"Voltage {voltage}V is outside limits. Continue?"):
                    return
            
            raw = voltage_to_linear16(voltage)
            self.dev.set_page(1)
            self.dev.write_word(0x21, raw)
            self.log(f"CH1 set to {voltage:.4f}V (0x{raw:04X})")
            self._refresh_readings()
        except ValueError:
            messagebox.showerror("Error", "Invalid voltage value")
    
    def _apply_all(self):
        self._apply_ch0()
        self._apply_ch1()
    
    def _store_eeprom(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        if messagebox.askyesno("Confirm", "Store current settings to EEPROM?"):
            self.dev.send_command(0x15)  # STORE_USER_ALL
            time.sleep(0.5)
            self.log("✓ Settings stored to EEPROM")
            messagebox.showinfo("Success", "Settings stored to EEPROM")
    
    def _restore_eeprom(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        if messagebox.askyesno("Confirm", "Restore settings from EEPROM?"):
            self.dev.send_command(0x16)  # RESTORE_USER_ALL
            time.sleep(0.3)
            self.log("Settings restored from EEPROM")
            self._refresh_readings()
            self._read_current_voltages()
    
    def _read_current_voltages(self):
        if not self.connected:
            return
        
        self.dev.set_page(0)
        cmd_0 = self.dev.read_word(0x21)
        if cmd_0:
            v0 = linear16_to_voltage(cmd_0)
            self.ch0_target_var.set(f"{v0:.3f}")
            if self.limits[0]['min'] <= v0 <= self.limits[0]['max']:
                self.ch0_slider.set(v0)
        
        self.dev.set_page(1)
        cmd_1 = self.dev.read_word(0x21)
        if cmd_1:
            v1 = linear16_to_voltage(cmd_1)
            self.ch1_target_var.set(f"{v1:.3f}")
            if self.limits[1]['min'] <= v1 <= self.limits[1]['max']:
                self.ch1_slider.set(v1)

    # === Config File Methods ===
    
    def _browse_config(self):
        filename = filedialog.askopenfilename(
            title="Select Configuration File",
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")],
            initialdir=r"C:\ITXR_Validation\POWER_SUPPLIES"
        )
        if filename:
            self.file_path_var.set(filename)
    
    def _load_config(self):
        filepath = self.file_path_var.get()
        if not filepath:
            messagebox.showwarning("Warning", "No file selected")
            return
        
        try:
            tree = ET.parse(filepath)
            root = tree.getroot()
            chip = root.find('Chip')
            
            if chip is None:
                messagebox.showerror("Error", "Invalid config file format")
                return
            
            addr = chip.get('addr7bit', '0x55')
            model = chip.get('modelnum', 'Unknown')
            
            self.config_data = {
                'address': int(addr, 16),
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
            
            # Parse pages
            for page_elem in chip.findall('Page'):
                page_num = int(page_elem.get('num'))
                regs = []
                for reg in page_elem.findall('Reg'):
                    cmd = int(reg.get('cmd'), 16)
                    hex_val = reg.get('hex')
                    length = int(reg.get('len'))
                    regs.append({'cmd': cmd, 'value': int(hex_val, 16), 'len': length})
                self.config_data['pages'][page_num] = {'regs': regs}
            
            # Update UI
            self.config_info_text.delete('1.0', 'end')
            self.config_info_text.insert('end', f"Model: {model}\n")
            self.config_info_text.insert('end', f"Address: {addr}\n")
            self.config_info_text.insert('end', f"Global Registers: {len(self.config_data['global_regs'])}\n")
            self.config_info_text.insert('end', f"Pages: {len(self.config_data['pages'])}\n\n")
            
            # Extract voltage settings
            for page_num, page_data in self.config_data['pages'].items():
                for reg in page_data['regs']:
                    if reg['cmd'] == 0x21:
                        voltage = linear16_to_voltage(reg['value'])
                        self.config_info_text.insert('end', f"Channel {page_num} VOUT_COMMAND: 0x{reg['value']:04X} = {voltage:.4f}V\n")
                        
                        if page_num == 0:
                            self.ch0_target_var.set(f"{voltage:.3f}")
                            if self.limits[0]['min'] <= voltage <= self.limits[0]['max']:
                                self.ch0_slider.set(voltage)
                        elif page_num == 1:
                            self.ch1_target_var.set(f"{voltage:.3f}")
                            if self.limits[1]['min'] <= voltage <= self.limits[1]['max']:
                                self.ch1_slider.set(voltage)
            
            self.addr_var.set(f"{self.config_data['address']:02X}")
            
            # Populate tree
            self.config_tree.delete(*self.config_tree.get_children())
            
            for reg in self.config_data['global_regs']:
                name = PMBUS_REGS.get(reg['cmd'], f"0x{reg['cmd']:02X}")
                hex_str = f"0x{reg['value']:02X}" if reg['len'] == 1 else f"0x{reg['value']:04X}"
                decoded = self._decode_reg(reg['cmd'], reg['value'])
                self.config_tree.insert('', 'end', values=('Global', f"0x{reg['cmd']:02X}", name, hex_str, decoded))
            
            for page_num, page_data in self.config_data['pages'].items():
                for reg in page_data['regs']:
                    name = PMBUS_REGS.get(reg['cmd'], f"0x{reg['cmd']:02X}")
                    hex_str = f"0x{reg['value']:02X}" if reg['len'] == 1 else f"0x{reg['value']:04X}"
                    decoded = self._decode_reg(reg['cmd'], reg['value'])
                    self.config_tree.insert('', 'end', values=(f"Page {page_num}", f"0x{reg['cmd']:02X}", name, hex_str, decoded))
            
            self.log(f"Loaded config: {filepath}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {str(e)}")
    
    def _decode_reg(self, cmd, value):
        if cmd in [0x21, 0x24, 0x25, 0x26, 0x40, 0x42, 0x43, 0x44]:
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd == 0x01:
            return "ON" if value == 0x80 else "OFF" if value == 0x00 else ""
        return ""
    
    def _apply_config(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        if not self.config_data:
            messagebox.showwarning("Warning", "No configuration loaded")
            return
        
        if not messagebox.askyesno("Confirm", "Apply loaded configuration to device?"):
            return
        
        try:
            for reg in self.config_data['global_regs']:
                if reg['len'] == 1:
                    self.dev.write_byte(reg['cmd'], reg['value'])
                else:
                    self.dev.write_word(reg['cmd'], reg['value'])
                time.sleep(0.05)
            
            for page_num, page_data in self.config_data['pages'].items():
                self.dev.set_page(page_num)
                for reg in page_data['regs']:
                    if reg['len'] == 1:
                        self.dev.write_byte(reg['cmd'], reg['value'])
                    else:
                        self.dev.write_word(reg['cmd'], reg['value'])
                    time.sleep(0.05)
            
            self.log("✓ Configuration applied")
            self._refresh_readings()
            messagebox.showinfo("Success", "Configuration applied to device")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply config: {str(e)}")
    
    def _apply_and_store(self):
        self._apply_config()
        time.sleep(0.3)
        self._store_eeprom()

    # === Raw Register Methods ===
    
    def _read_register(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            page = int(self.read_page_var.get())
            reg = int(self.read_reg_var.get(), 16)
            size = self.read_size_var.get()
            
            self.dev.set_page(page)
            
            if size == 'byte':
                val = self.dev.read_byte(reg)
                if val is not None:
                    self.read_result_var.set(f"0x{val:02X}")
                    self.log(f"Read Page {page} Reg 0x{reg:02X}: 0x{val:02X}")
                else:
                    self.read_result_var.set("NACK")
            else:
                val = self.dev.read_word(reg)
                if val is not None:
                    self.read_result_var.set(f"0x{val:04X}")
                    self.log(f"Read Page {page} Reg 0x{reg:02X}: 0x{val:04X}")
                else:
                    self.read_result_var.set("NACK")
                    
        except ValueError:
            messagebox.showerror("Error", "Invalid values")
    
    def _write_register(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            page = int(self.write_page_var.get())
            reg = int(self.write_reg_var.get(), 16)
            val = int(self.write_val_var.get().replace('0x', ''), 16)
            size = self.write_size_var.get()
            
            self.dev.set_page(page)
            
            if size == 'byte':
                self.dev.write_byte(reg, val)
                self.log(f"Write Page {page} Reg 0x{reg:02X}: 0x{val:02X}")
            else:
                self.dev.write_word(reg, val)
                self.log(f"Write Page {page} Reg 0x{reg:02X}: 0x{val:04X}")
                
        except ValueError:
            messagebox.showerror("Error", "Invalid values")
    
    def _send_cmd(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            cmd = int(self.cmd_var.get(), 16)
            self.dev.send_command(cmd)
            self.log(f"Sent command 0x{cmd:02X}")
        except ValueError:
            messagebox.showerror("Error", "Invalid command value")


# =============================================================================
# Tab 3: QSPI Programming via Quartus
# =============================================================================
class QSPITab(ttk.Frame):
    """Tab for QSPI Flash Programming via Quartus"""
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.quartus_path = QUARTUS_PATH
        self.sof_file = None
        self._setup_ui()

    def _setup_ui(self):
        # Info
        info_frame = ttk.LabelFrame(self, text="QSPI Flash Programming", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(info_frame, text="Programs Quartus .sof/.pof/.jic files to FPGA QSPI flash",
                 font=('Arial', 10)).pack(anchor='w')

        # Quartus path
        path_frame = ttk.LabelFrame(self, text="Quartus Programmer Path", padding=10)
        path_frame.pack(fill='x', padx=10, pady=5)

        self.quartus_var = tk.StringVar(value=self.quartus_path if os.path.exists(self.quartus_path) else "Not found")
        ttk.Entry(path_frame, textvariable=self.quartus_var, width=60).pack(side='left', padx=5)
        ttk.Button(path_frame, text="Browse...", command=self._browse_quartus).pack(side='left', padx=5)

        # SOF file
        sof_frame = ttk.LabelFrame(self, text="Programming File", padding=10)
        sof_frame.pack(fill='x', padx=10, pady=5)

        self.sof_var = tk.StringVar(value="No file selected")
        ttk.Entry(sof_frame, textvariable=self.sof_var, width=60).pack(side='left', padx=5)
        ttk.Button(sof_frame, text="Browse...", command=self._browse_sof).pack(side='left', padx=5)

        # Cable selection
        cable_frame = ttk.LabelFrame(self, text="JTAG Cable", padding=10)
        cable_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(cable_frame, text="Cable Number:").pack(side='left', padx=5)
        self.cable_var = tk.StringVar(value="1")
        ttk.Combobox(cable_frame, textvariable=self.cable_var, values=["1", "2", "3"], width=5).pack(side='left', padx=5)
        ttk.Button(cable_frame, text="Detect Cables", command=self._detect_cables).pack(side='left', padx=10)

        # Programming
        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)

        btn_row = ttk.Frame(prog_frame)
        btn_row.pack(fill='x')

        ttk.Button(btn_row, text="▶ Program QSPI", command=self._program_qspi, width=18).pack(side='left', padx=5)
        ttk.Button(btn_row, text="Verify", command=self._verify, width=12).pack(side='left', padx=5)
        ttk.Button(btn_row, text="Erase", command=self._erase, width=12).pack(side='left', padx=5)

        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(prog_frame, textvariable=self.progress_var).pack(pady=5)
        self.progress_bar = ttk.Progressbar(prog_frame, mode='indeterminate')
        self.progress_bar.pack(fill='x', pady=5)

    def _browse_quartus(self):
        path = filedialog.askdirectory(title="Select Quartus bin64 folder")
        if path:
            self.quartus_path = path
            self.quartus_var.set(path)

    def _browse_sof(self):
        path = filedialog.askopenfilename(
            title="Select Programming File",
            filetypes=[("SOF Files", "*.sof"), ("POF Files", "*.pof"),
                      ("JIC Files", "*.jic"), ("All Files", "*.*")]
        )
        if path:
            self.sof_file = path
            self.sof_var.set(path)

    def _detect_cables(self):
        self.log("\n--- Detecting JTAG Cables ---")
        try:
            pgm = os.path.join(self.quartus_path, "jtagconfig.exe")
            if not os.path.exists(pgm):
                self.log(f"Error: jtagconfig.exe not found at {pgm}")
                return
            result = subprocess.run([pgm], capture_output=True, text=True, timeout=10)
            self.log(result.stdout if result.stdout else "No cables detected")
            if result.stderr:
                self.log(result.stderr)
        except Exception as e:
            self.log(f"Error: {e}")

    def _program_qspi(self):
        if not self.sof_file:
            messagebox.showwarning("No File", "Please select a programming file")
            return

        def do_program():
            self.progress_bar.start()
            self.progress_var.set("Programming QSPI...")
            self.log("\n" + "="*60)
            self.log("PROGRAMMING QSPI FLASH")
            self.log("="*60)

            try:
                pgm = os.path.join(self.quartus_path, "quartus_pgm.exe")
                if not os.path.exists(pgm):
                    self.log(f"Error: quartus_pgm.exe not found at {pgm}")
                    self.progress_var.set("Error - Quartus not found")
                    return
                    
                cmd = [pgm, "-c", self.cable_var.get(), "-m", "JTAG",
                      "-o", f"P;{self.sof_file}"]

                self.log(f"Command: {' '.join(cmd)}")
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

                self.log(result.stdout if result.stdout else "")
                if result.stderr:
                    self.log(result.stderr)

                if result.returncode == 0:
                    self.progress_var.set("✓ Programming complete")
                    self.log("✓ QSPI programming successful")
                else:
                    self.progress_var.set("✗ Programming failed")
                    self.log(f"✗ Programming failed (code {result.returncode})")

            except subprocess.TimeoutExpired:
                self.progress_var.set("✗ Timeout")
                self.log("✗ Programming timed out")
            except Exception as e:
                self.progress_var.set("Error")
                self.log(f"Error: {e}")
            finally:
                self.progress_bar.stop()

        threading.Thread(target=do_program, daemon=True).start()

    def _verify(self):
        self.log("Verify not yet implemented")

    def _erase(self):
        self.log("Erase not yet implemented")


# =============================================================================
# Main Application
# =============================================================================
class FPGATestSuiteApp:
    """Main application combining all programming tools"""
    def __init__(self, root):
        self.root = root
        root.title("FPGA Test Suite - v6 (Combined GUI)")
        root.geometry("1000x800")

        # Main notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        # Log area
        log_frame = ttk.LabelFrame(root, text="Log", padding=5)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True)

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(root, textvariable=self.status_var, relief='sunken').pack(fill='x')

        # Create tabs
        self.vishay_tab = VishayTab(self.notebook, self._log)
        self.ltc_tab = LTC3888Tab(self.notebook, self._log)
        self.qspi_tab = QSPITab(self.notebook, self._log)

        self.notebook.add(self.vishay_tab, text="1. Vishay SiC450")
        self.notebook.add(self.ltc_tab, text="2. LTC3888 Core Controller")
        self.notebook.add(self.qspi_tab, text="3. QSPI Programming")

        # Startup messages
        self._log("="*60)
        self._log("FPGA Test Suite v6 - Combined GUI")
        self._log("="*60)
        self._log("Tab 1: Vishay SiC450 - WinUSB direct USB")
        self._log("Tab 2: LTC3888 - DC1613A USB-SMBus (WORKING PROTOCOL)")
        self._log("Tab 3: QSPI - Quartus quartus_pgm")
        self._log("-"*60)

        if not VISHAY_AVAILABLE:
            self._log("Note: vishay_programmer_v6 module not found")
        if not FTD2XX_AVAILABLE:
            self._log("Note: ftd2xx module not found (pip install ftd2xx)")
        
        self._log("LTC3888 Protocol: Byte=Q cmd, Word=w cmd, Write=sS...pZ")
        self._log("-"*60)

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
