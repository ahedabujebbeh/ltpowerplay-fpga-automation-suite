"""
FPGA Test Suite GUI - v7 (Config-First Workflow)
=================================================
- Tab 1: Vishay SiC450 Power Supply (Direct USB via WinUSB)
- Tab 2: LTC3888 Core Controller (Direct USB via DC1613A - WORKING PROTOCOL)
- Tab 3: QSPI Programming (Quartus quartus_pgm)

WORKFLOW: Load Config File FIRST → Connect → Controls auto-populated

The config file (.proj) contains:
- I2C address (addr7bit="0x55")
- VOUT_COMMAND values for each channel
- OV/UV fault limits (used to calculate min/max)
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
# Tab 2: LTC3888 Core Controller (CONFIG-FIRST WORKFLOW)
# =============================================================================
class LTC3888Tab(ttk.Frame):
    """
    LTC3888 Core Controller - Config-First Workflow
    
    1. Load config file (.proj) - extracts I2C address, voltages, limits
    2. Connect using address from file
    3. All controls auto-populated from file
    """
    def __init__(self, parent, log_func):
        super().__init__(parent)
        self.log = log_func
        self.dev = None
        self.connected = False
        self.config_loaded = False
        self.config_data = None
        
        # Default voltage limits (will be overwritten by config file)
        self.limits = {
            0: {'min': 0.825, 'typ': 0.850, 'max': 0.876, 'name': 'Channel 0'},
            1: {'min': 1.164, 'typ': 1.200, 'max': 1.236, 'name': 'Channel 1'}
        }
        
        # Number of channels (can be updated from config)
        self.num_channels = 2
        
        self._setup_ui()

    def _setup_ui(self):
        if not FTD2XX_AVAILABLE:
            ttk.Label(self, text="ftd2xx module not available", 
                     font=('Arial', 12)).pack(pady=50)
            ttk.Label(self, text="Install with: pip install ftd2xx",
                     font=('Arial', 10)).pack()
            return

        # =================================================================
        # STEP 1: Load Configuration File (FIRST!)
        # =================================================================
        step1_frame = ttk.LabelFrame(self, text="Step 1: Load Configuration File", padding=10)
        step1_frame.pack(fill='x', padx=10, pady=5)
        
        file_row = ttk.Frame(step1_frame)
        file_row.pack(fill='x', pady=5)
        
        self.file_path_var = tk.StringVar(value="")
        ttk.Entry(file_row, textvariable=self.file_path_var, width=55).pack(side='left', padx=5)
        ttk.Button(file_row, text="Browse...", command=self._browse_config).pack(side='left', padx=5)
        ttk.Button(file_row, text="Load Config", command=self._load_config, width=12).pack(side='left', padx=5)
        
        # Config info display
        self.config_status_var = tk.StringVar(value="No configuration loaded")
        self.config_status_label = ttk.Label(step1_frame, textvariable=self.config_status_var, 
                                             font=('Arial', 10), foreground='gray')
        self.config_status_label.pack(anchor='w', pady=5)
        
        # Parsed config details
        config_details = ttk.Frame(step1_frame)
        config_details.pack(fill='x', pady=5)
        
        ttk.Label(config_details, text="Model:").grid(row=0, column=0, sticky='e', padx=5)
        self.model_var = tk.StringVar(value="--")
        ttk.Label(config_details, textvariable=self.model_var, font=('Arial', 10, 'bold')).grid(row=0, column=1, sticky='w', padx=5)
        
        ttk.Label(config_details, text="I2C Address:").grid(row=0, column=2, sticky='e', padx=15)
        self.addr_var = tk.StringVar(value="--")
        ttk.Label(config_details, textvariable=self.addr_var, font=('Arial', 10, 'bold')).grid(row=0, column=3, sticky='w', padx=5)
        
        ttk.Label(config_details, text="Channels:").grid(row=0, column=4, sticky='e', padx=15)
        self.channels_var = tk.StringVar(value="--")
        ttk.Label(config_details, textvariable=self.channels_var, font=('Arial', 10, 'bold')).grid(row=0, column=5, sticky='w', padx=5)
        
        # =================================================================
        # STEP 2: Connect to Device
        # =================================================================
        step2_frame = ttk.LabelFrame(self, text="Step 2: Connect to Device", padding=10)
        step2_frame.pack(fill='x', padx=10, pady=5)
        
        conn_row = ttk.Frame(step2_frame)
        conn_row.pack(fill='x')
        
        self.status_label = ttk.Label(conn_row, text="Disconnected", 
                                      foreground='red', font=('Arial', 12, 'bold'))
        self.status_label.pack(side='left', padx=10)
        
        self.connect_btn = ttk.Button(conn_row, text="Connect", command=self._toggle_connect, width=12)
        self.connect_btn.pack(side='left', padx=5)
        
        ttk.Button(conn_row, text="↻ Refresh", command=self._refresh_readings).pack(side='left', padx=5)
        ttk.Button(conn_row, text="Clear Faults", command=self._clear_faults).pack(side='left', padx=5)
        
        # Live readings
        readings_frame = ttk.Frame(step2_frame)
        readings_frame.pack(fill='x', pady=10)
        
        # Channel 0 readings
        ch0_read = ttk.LabelFrame(readings_frame, text="Channel 0", padding=5)
        ch0_read.pack(side='left', fill='both', expand=True, padx=5)
        
        self.ch0_vout_var = tk.StringVar(value="--- V")
        self.ch0_iout_var = tk.StringVar(value="--- A")
        
        ttk.Label(ch0_read, text="VOUT:").grid(row=0, column=0, padx=5)
        ttk.Label(ch0_read, textvariable=self.ch0_vout_var, font=('Arial', 12, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(ch0_read, text="IOUT:").grid(row=0, column=2, padx=10)
        ttk.Label(ch0_read, textvariable=self.ch0_iout_var, font=('Arial', 12, 'bold')).grid(row=0, column=3, padx=5)
        
        # Channel 1 readings
        ch1_read = ttk.LabelFrame(readings_frame, text="Channel 1", padding=5)
        ch1_read.pack(side='left', fill='both', expand=True, padx=5)
        
        self.ch1_vout_var = tk.StringVar(value="--- V")
        self.ch1_iout_var = tk.StringVar(value="--- A")
        
        ttk.Label(ch1_read, text="VOUT:").grid(row=0, column=0, padx=5)
        ttk.Label(ch1_read, textvariable=self.ch1_vout_var, font=('Arial', 12, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(ch1_read, text="IOUT:").grid(row=0, column=2, padx=10)
        ttk.Label(ch1_read, textvariable=self.ch1_iout_var, font=('Arial', 12, 'bold')).grid(row=0, column=3, padx=5)
        
        # Common readings
        common_read = ttk.LabelFrame(readings_frame, text="Common", padding=5)
        common_read.pack(side='left', fill='both', expand=True, padx=5)
        
        self.vin_var = tk.StringVar(value="--- V")
        self.temp_var = tk.StringVar(value="--- °C")
        
        ttk.Label(common_read, text="VIN:").grid(row=0, column=0, padx=5)
        ttk.Label(common_read, textvariable=self.vin_var, font=('Arial', 12, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(common_read, text="TEMP:").grid(row=0, column=2, padx=10)
        ttk.Label(common_read, textvariable=self.temp_var, font=('Arial', 12, 'bold')).grid(row=0, column=3, padx=5)
        
        # =================================================================
        # STEP 3: Voltage Control (Auto-populated from config)
        # =================================================================
        step3_frame = ttk.LabelFrame(self, text="Step 3: Voltage Control (from config file)", padding=10)
        step3_frame.pack(fill='x', padx=10, pady=5)
        
        # Channel 0
        self.ch0_frame = ttk.LabelFrame(step3_frame, text="Channel 0", padding=10)
        self.ch0_frame.pack(fill='x', pady=5)
        
        self.ch0_limits_var = tk.StringVar(value="Limits: Load config file to see limits")
        ttk.Label(self.ch0_frame, textvariable=self.ch0_limits_var, font=('Arial', 9)).pack(anchor='w')
        
        ch0_ctrl = ttk.Frame(self.ch0_frame)
        ch0_ctrl.pack(fill='x', pady=5)
        
        ttk.Label(ch0_ctrl, text="Target (V):").pack(side='left', padx=5)
        self.ch0_target_var = tk.StringVar(value="0.850")
        self.ch0_entry = ttk.Entry(ch0_ctrl, textvariable=self.ch0_target_var, width=10)
        self.ch0_entry.pack(side='left', padx=5)
        
        self.ch0_slider = ttk.Scale(ch0_ctrl, from_=0.5, to=1.5, orient='horizontal', length=200,
                                     command=lambda v: self.ch0_target_var.set(f"{float(v):.3f}"))
        self.ch0_slider.pack(side='left', padx=10)
        
        self.ch0_min_btn = ttk.Button(ch0_ctrl, text="Min", command=lambda: self._set_voltage(0, 'min'), width=6)
        self.ch0_min_btn.pack(side='left', padx=2)
        self.ch0_typ_btn = ttk.Button(ch0_ctrl, text="Typ", command=lambda: self._set_voltage(0, 'typ'), width=6)
        self.ch0_typ_btn.pack(side='left', padx=2)
        self.ch0_max_btn = ttk.Button(ch0_ctrl, text="Max", command=lambda: self._set_voltage(0, 'max'), width=6)
        self.ch0_max_btn.pack(side='left', padx=2)
        
        ttk.Button(ch0_ctrl, text="Apply", command=lambda: self._apply_voltage(0), width=8).pack(side='right', padx=5)
        
        # Channel 1
        self.ch1_frame = ttk.LabelFrame(step3_frame, text="Channel 1", padding=10)
        self.ch1_frame.pack(fill='x', pady=5)
        
        self.ch1_limits_var = tk.StringVar(value="Limits: Load config file to see limits")
        ttk.Label(self.ch1_frame, textvariable=self.ch1_limits_var, font=('Arial', 9)).pack(anchor='w')
        
        ch1_ctrl = ttk.Frame(self.ch1_frame)
        ch1_ctrl.pack(fill='x', pady=5)
        
        ttk.Label(ch1_ctrl, text="Target (V):").pack(side='left', padx=5)
        self.ch1_target_var = tk.StringVar(value="1.200")
        self.ch1_entry = ttk.Entry(ch1_ctrl, textvariable=self.ch1_target_var, width=10)
        self.ch1_entry.pack(side='left', padx=5)
        
        self.ch1_slider = ttk.Scale(ch1_ctrl, from_=0.5, to=2.0, orient='horizontal', length=200,
                                     command=lambda v: self.ch1_target_var.set(f"{float(v):.3f}"))
        self.ch1_slider.pack(side='left', padx=10)
        
        self.ch1_min_btn = ttk.Button(ch1_ctrl, text="Min", command=lambda: self._set_voltage(1, 'min'), width=6)
        self.ch1_min_btn.pack(side='left', padx=2)
        self.ch1_typ_btn = ttk.Button(ch1_ctrl, text="Typ", command=lambda: self._set_voltage(1, 'typ'), width=6)
        self.ch1_typ_btn.pack(side='left', padx=2)
        self.ch1_max_btn = ttk.Button(ch1_ctrl, text="Max", command=lambda: self._set_voltage(1, 'max'), width=6)
        self.ch1_max_btn.pack(side='left', padx=2)
        
        ttk.Button(ch1_ctrl, text="Apply", command=lambda: self._apply_voltage(1), width=8).pack(side='right', padx=5)
        
        # =================================================================
        # STEP 4: Actions
        # =================================================================
        step4_frame = ttk.LabelFrame(self, text="Step 4: Actions", padding=10)
        step4_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(step4_frame, text="Apply All from Config", command=self._apply_all_from_config, width=20).pack(side='left', padx=10)
        ttk.Button(step4_frame, text="Store to EEPROM", command=self._store_eeprom, width=18).pack(side='left', padx=10)
        ttk.Button(step4_frame, text="Read Current Values", command=self._read_current_voltages, width=18).pack(side='left', padx=10)
        
        self.action_status_var = tk.StringVar(value="")
        ttk.Label(step4_frame, textvariable=self.action_status_var, font=('Arial', 10)).pack(side='right', padx=10)

    # =================================================================
    # Config File Methods
    # =================================================================
    
    def _browse_config(self):
        filename = filedialog.askopenfilename(
            title="Select LTC3888 Configuration File",
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")],
            initialdir=r"C:\ITXR_Validation\POWER_SUPPLIES"
        )
        if filename:
            self.file_path_var.set(filename)
    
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
                messagebox.showerror("Error", "Invalid config file format - no Chip element found")
                return
            
            # Extract basic info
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
                    
                    # Extract key voltage values
                    if cmd == 0x21:  # VOUT_COMMAND
                        vout_cmd = linear16_to_voltage(value)
                    elif cmd == 0x40:  # VOUT_OV_FAULT_LIMIT
                        vout_ov = linear16_to_voltage(value)
                    elif cmd == 0x44:  # VOUT_UV_FAULT_LIMIT
                        vout_uv = linear16_to_voltage(value)
                    elif cmd == 0x25:  # VOUT_MARGIN_HIGH
                        vout_margin_high = linear16_to_voltage(value)
                    elif cmd == 0x26:  # VOUT_MARGIN_LOW
                        vout_margin_low = linear16_to_voltage(value)
                
                self.config_data['pages'][page_num] = {
                    'name': page_name,
                    'regs': regs,
                    'vout_cmd': vout_cmd,
                    'vout_ov': vout_ov,
                    'vout_uv': vout_uv,
                    'vout_margin_high': vout_margin_high,
                    'vout_margin_low': vout_margin_low
                }
                
                # Update limits from config
                if page_num in self.limits:
                    if vout_cmd:
                        self.limits[page_num]['typ'] = vout_cmd
                    if vout_margin_high:
                        self.limits[page_num]['max'] = vout_margin_high
                    elif vout_ov:
                        # Use OV limit with some margin as max
                        self.limits[page_num]['max'] = vout_ov * 0.95
                    if vout_margin_low:
                        self.limits[page_num]['min'] = vout_margin_low
                    elif vout_uv:
                        # Use UV limit with some margin as min
                        self.limits[page_num]['min'] = vout_uv * 1.05
                    self.limits[page_num]['name'] = page_name
            
            # Update number of channels
            self.num_channels = len(self.config_data['pages'])
            
            # Update UI with loaded values
            self._update_ui_from_config()
            
            self.config_loaded = True
            self.config_status_var.set(f"✓ Configuration loaded from {os.path.basename(filepath)}")
            self.config_status_label.config(foreground='green')
            
            self.log(f"✓ Loaded config: {filepath}")
            self.log(f"  Model: {model}, Address: 0x{self.i2c_address:02X}, Channels: {self.num_channels}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {str(e)}")
            self.log(f"✗ Config load error: {e}")
    
    def _update_ui_from_config(self):
        """Update all UI elements with values from loaded config"""
        # Update basic info
        self.model_var.set(self.config_data['model'])
        self.addr_var.set(f"0x{self.config_data['address']:02X}")
        self.channels_var.set(str(self.num_channels))
        
        # Update Channel 0
        if 0 in self.limits:
            lim = self.limits[0]
            self.ch0_limits_var.set(f"Limits: Min={lim['min']:.3f}V | Typ={lim['typ']:.3f}V | Max={lim['max']:.3f}V")
            self.ch0_slider.configure(from_=lim['min'], to=lim['max'])
            self.ch0_slider.set(lim['typ'])
            self.ch0_target_var.set(f"{lim['typ']:.3f}")
            self.ch0_frame.configure(text=f"Channel 0 ({lim.get('name', 'CH0')})")
        
        # Update Channel 1
        if 1 in self.limits:
            lim = self.limits[1]
            self.ch1_limits_var.set(f"Limits: Min={lim['min']:.3f}V | Typ={lim['typ']:.3f}V | Max={lim['max']:.3f}V")
            self.ch1_slider.configure(from_=lim['min'], to=lim['max'])
            self.ch1_slider.set(lim['typ'])
            self.ch1_target_var.set(f"{lim['typ']:.3f}")
            self.ch1_frame.configure(text=f"Channel 1 ({lim.get('name', 'CH1')})")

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
                    self.log(f"✓ Connected to {self.config_data['model']} at 0x{self.i2c_address:02X}")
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
    
    def _refresh_readings(self):
        if not self.connected:
            return
        
        try:
            # Channel 0
            self.dev.set_page(0)
            vout_0 = self.dev.read_word(0x8B)
            iout_0 = self.dev.read_word(0x8C)
            
            if vout_0 is not None:
                self.ch0_vout_var.set(f"{linear16_to_voltage(vout_0):.4f} V")
            if iout_0 is not None:
                self.ch0_iout_var.set(f"{linear11_to_float(iout_0):.3f} A")
            
            # Channel 1
            self.dev.set_page(1)
            vout_1 = self.dev.read_word(0x8B)
            iout_1 = self.dev.read_word(0x8C)
            
            if vout_1 is not None:
                self.ch1_vout_var.set(f"{linear16_to_voltage(vout_1):.4f} V")
            if iout_1 is not None:
                self.ch1_iout_var.set(f"{linear11_to_float(iout_1):.3f} A")
            
            # Common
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
            messagebox.showwarning("Warning", "Not connected")
            return
        self.dev.send_command(0x03)
        self.log("Faults cleared")
        self._refresh_readings()

    # =================================================================
    # Voltage Control Methods
    # =================================================================
    
    def _set_voltage(self, channel, level):
        """Set voltage slider/entry to min/typ/max"""
        if channel in self.limits:
            voltage = self.limits[channel][level]
            if channel == 0:
                self.ch0_target_var.set(f"{voltage:.3f}")
                self.ch0_slider.set(voltage)
            elif channel == 1:
                self.ch1_target_var.set(f"{voltage:.3f}")
                self.ch1_slider.set(voltage)
    
    def _apply_voltage(self, channel):
        """Apply voltage to specific channel"""
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            if channel == 0:
                voltage = float(self.ch0_target_var.get())
            else:
                voltage = float(self.ch1_target_var.get())
            
            # Check limits
            lim = self.limits.get(channel, {})
            if lim:
                if voltage < lim['min'] or voltage > lim['max']:
                    if not messagebox.askyesno("Warning", 
                        f"Voltage {voltage}V is outside limits ({lim['min']:.3f}-{lim['max']:.3f}V). Continue?"):
                        return
            
            raw = voltage_to_linear16(voltage)
            self.dev.set_page(channel)
            self.dev.write_word(0x21, raw)
            
            self.log(f"CH{channel} set to {voltage:.4f}V (0x{raw:04X})")
            self.action_status_var.set(f"CH{channel} → {voltage:.4f}V ✓")
            self._refresh_readings()
            
        except ValueError:
            messagebox.showerror("Error", "Invalid voltage value")
    
    def _apply_all_from_config(self):
        """Apply all settings from loaded config file"""
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        if not self.config_loaded:
            messagebox.showwarning("Warning", "No configuration loaded")
            return
        
        if not messagebox.askyesno("Confirm", "Apply all settings from configuration file?"):
            return
        
        try:
            self.log("Applying configuration...")
            
            # Write global registers
            for reg in self.config_data['global_regs']:
                if reg['len'] == 1:
                    self.dev.write_byte(reg['cmd'], reg['value'])
                else:
                    self.dev.write_word(reg['cmd'], reg['value'])
                time.sleep(0.05)
            
            # Write page-specific registers
            for page_num, page_data in self.config_data['pages'].items():
                self.dev.set_page(page_num)
                for reg in page_data['regs']:
                    if reg['len'] == 1:
                        self.dev.write_byte(reg['cmd'], reg['value'])
                    else:
                        self.dev.write_word(reg['cmd'], reg['value'])
                    time.sleep(0.05)
            
            self.log("✓ Configuration applied")
            self.action_status_var.set("Config applied ✓")
            self._refresh_readings()
            messagebox.showinfo("Success", "Configuration applied to device")
            
        except Exception as e:
            self.log(f"✗ Apply error: {e}")
            messagebox.showerror("Error", f"Failed to apply config: {str(e)}")
    
    def _store_eeprom(self):
        if not self.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        if messagebox.askyesno("Confirm", "Store current settings to EEPROM?\n\nThis will make the settings permanent."):
            self.dev.send_command(0x15)  # STORE_USER_ALL
            time.sleep(0.5)
            self.log("✓ Settings stored to EEPROM")
            self.action_status_var.set("Stored to EEPROM ✓")
            messagebox.showinfo("Success", "Settings stored to EEPROM")
    
    def _read_current_voltages(self):
        """Read current VOUT_COMMAND values from device"""
        if not self.connected:
            return
        
        self.dev.set_page(0)
        cmd_0 = self.dev.read_word(0x21)
        if cmd_0:
            v0 = linear16_to_voltage(cmd_0)
            self.ch0_target_var.set(f"{v0:.3f}")
            if self.limits[0]['min'] <= v0 <= self.limits[0]['max']:
                self.ch0_slider.set(v0)
            self.log(f"CH0 VOUT_COMMAND: {v0:.4f}V")
        
        self.dev.set_page(1)
        cmd_1 = self.dev.read_word(0x21)
        if cmd_1:
            v1 = linear16_to_voltage(cmd_1)
            self.ch1_target_var.set(f"{v1:.3f}")
            if self.limits[1]['min'] <= v1 <= self.limits[1]['max']:
                self.ch1_slider.set(v1)
            self.log(f"CH1 VOUT_COMMAND: {v1:.4f}V")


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
        root.title("FPGA Test Suite - v7 (Config-First Workflow)")
        root.geometry("1000x850")

        # Main notebook for tabs
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        # Log area
        log_frame = ttk.LabelFrame(root, text="Log", padding=5)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, font=('Consolas', 9))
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
        self._log("FPGA Test Suite v7 - Config-First Workflow")
        self._log("="*60)
        self._log("")
        self._log("LTC3888 Workflow:")
        self._log("  1. Load config file (.proj) - extracts address & settings")
        self._log("  2. Connect - uses address from config file")
        self._log("  3. Voltage controls auto-populated from config")
        self._log("  4. Apply changes & Store to EEPROM")
        self._log("")
        self._log("-"*60)

        if not VISHAY_AVAILABLE:
            self._log("Note: vishay_programmer_v6 module not found")
        if not FTD2XX_AVAILABLE:
            self._log("Note: ftd2xx module not found (pip install ftd2xx)")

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
