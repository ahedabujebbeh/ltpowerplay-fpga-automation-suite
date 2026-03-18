"""
LTC3888 PMBus Configuration GUI
- Read/Write registers
- Load configuration from .proj file
- Store to EEPROM
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import ftd2xx as ftd
import time
import threading
import xml.etree.ElementTree as ET
import serial
import serial


class DC1613A:
    """DC1613A USB-SMBus Adapter Driver"""
    
    def __init__(self, addr=0x55):
        self.addr = addr
        self.wa = addr << 1        # Write address
        self.ra = (addr << 1) | 1  # Read address
        self.h = None
        self.connected = False
        
    def open(self):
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
        """Read word using w command"""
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
        """Write word (LSB first)"""
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        c = f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        return self._cmd(c)
    
    def send_command(self, cmd):
        """Send command byte only"""
        c = f'sS{self.wa:02X}S{cmd:02X}pZ'
        return self._cmd(c, wait=0.5)
    
    def set_page(self, page):
        """Set PAGE register"""
        return self.write_byte(0x00, page)


# PMBus register names
PMBUS_REGS = {
    0x00: 'PAGE',
    0x01: 'OPERATION',
    0x02: 'ON_OFF_CONFIG',
    0x10: 'WRITE_PROTECT',
    0x20: 'VOUT_MODE',
    0x21: 'VOUT_COMMAND',
    0x24: 'VOUT_MAX',
    0x25: 'VOUT_MARGIN_HIGH',
    0x26: 'VOUT_MARGIN_LOW',
    0x27: 'VOUT_TRANSITION_RATE',
    0x40: 'VOUT_OV_FAULT_LIMIT',
    0x42: 'VOUT_OV_WARN_LIMIT',
    0x43: 'VOUT_UV_WARN_LIMIT',
    0x44: 'VOUT_UV_FAULT_LIMIT',
    0x46: 'IOUT_OC_FAULT_LIMIT',
    0x4A: 'IOUT_OC_WARN_LIMIT',
    0x4F: 'OT_FAULT_LIMIT',
    0x51: 'OT_WARN_LIMIT',
    0x55: 'VIN_OV_FAULT_LIMIT',
    0x58: 'VIN_UV_WARN_LIMIT',
    0x79: 'STATUS_WORD',
    0x8B: 'READ_VOUT',
    0x8C: 'READ_IOUT',
    0x88: 'READ_VIN',
    0x8D: 'READ_TEMPERATURE_1',
}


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


class LTC3888GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("LTC3888 PMBus Configuration")
        self.root.geometry("900x750")
        
        self.dev = DC1613A(0x55)
        self.config_data = None
        
        # Voltage limits
        self.limits = {
            0: {'min': 0.825, 'typ': 0.850, 'max': 0.876},
            1: {'min': 1.164, 'typ': 1.200, 'max': 1.236}
        }
        
        self.create_widgets()
        
    def create_widgets(self):
        # Main notebook for tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Tab 1: Connection & Status
        tab1 = ttk.Frame(notebook)
        notebook.add(tab1, text='Connection & Status')
        self.create_connection_tab(tab1)
        
        # Tab 2: Voltage Control
        tab2 = ttk.Frame(notebook)
        notebook.add(tab2, text='Voltage Control')
        self.create_voltage_tab(tab2)
        
        # Tab 3: Configuration File
        tab3 = ttk.Frame(notebook)
        notebook.add(tab3, text='Config File')
        self.create_config_tab(tab3)
        
        # Tab 4: Raw Register Access
        tab4 = ttk.Frame(notebook)
        notebook.add(tab4, text='Raw Registers')
        self.create_register_tab(tab4)
        
        # Tab 5: LTC2937 Sequencer
        tab5 = ttk.Frame(notebook)
        notebook.add(tab5, text='LTC2937 Sequencer')
        self.create_sequencer_tab(tab5)
        
        # Status bar
        self.status_var = tk.StringVar(value="Disconnected")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief='sunken')
        status_bar.pack(fill='x', side='bottom')
        
    def create_connection_tab(self, parent):
        # Connection frame
        conn_frame = ttk.LabelFrame(parent, text="Connection")
        conn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(conn_frame, text="I2C Address (7-bit hex):").grid(row=0, column=0, padx=5, pady=5)
        self.addr_var = tk.StringVar(value="55")
        self.addr_entry = ttk.Entry(conn_frame, textvariable=self.addr_var, width=10)
        self.addr_entry.grid(row=0, column=1, padx=5, pady=5)
        
        self.connect_btn = ttk.Button(conn_frame, text="Connect", command=self.connect)
        self.connect_btn.grid(row=0, column=2, padx=5, pady=5)
        
        self.disconnect_btn = ttk.Button(conn_frame, text="Disconnect", command=self.disconnect, state='disabled')
        self.disconnect_btn.grid(row=0, column=3, padx=5, pady=5)
        
        # Device info frame
        info_frame = ttk.LabelFrame(parent, text="Device Information")
        info_frame.pack(fill='x', padx=10, pady=5)
        
        self.info_text = tk.Text(info_frame, height=6, width=80)
        self.info_text.pack(padx=5, pady=5)
        
        # Live readings frame
        readings_frame = ttk.LabelFrame(parent, text="Live Readings")
        readings_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Channel 0
        ch0_frame = ttk.LabelFrame(readings_frame, text="Channel 0")
        ch0_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.ch0_vout_var = tk.StringVar(value="--- V")
        self.ch0_iout_var = tk.StringVar(value="--- A")
        self.ch0_cmd_var = tk.StringVar(value="--- V")
        
        ttk.Label(ch0_frame, text="READ_VOUT:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_vout_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, sticky='w', padx=5)
        ttk.Label(ch0_frame, text="READ_IOUT:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_iout_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, sticky='w', padx=5)
        ttk.Label(ch0_frame, text="VOUT_CMD:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch0_frame, textvariable=self.ch0_cmd_var, font=('Arial', 14, 'bold')).grid(row=2, column=1, sticky='w', padx=5)
        
        # Channel 1
        ch1_frame = ttk.LabelFrame(readings_frame, text="Channel 1")
        ch1_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.ch1_vout_var = tk.StringVar(value="--- V")
        self.ch1_iout_var = tk.StringVar(value="--- A")
        self.ch1_cmd_var = tk.StringVar(value="--- V")
        
        ttk.Label(ch1_frame, text="READ_VOUT:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_vout_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, sticky='w', padx=5)
        ttk.Label(ch1_frame, text="READ_IOUT:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_iout_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, sticky='w', padx=5)
        ttk.Label(ch1_frame, text="VOUT_CMD:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(ch1_frame, textvariable=self.ch1_cmd_var, font=('Arial', 14, 'bold')).grid(row=2, column=1, sticky='w', padx=5)
        
        # Common readings
        common_frame = ttk.LabelFrame(readings_frame, text="Common")
        common_frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        
        self.vin_var = tk.StringVar(value="--- V")
        self.temp_var = tk.StringVar(value="--- °C")
        self.status_word_var = tk.StringVar(value="0x----")
        
        ttk.Label(common_frame, text="VIN:").grid(row=0, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.vin_var, font=('Arial', 14, 'bold')).grid(row=0, column=1, sticky='w', padx=5)
        ttk.Label(common_frame, text="TEMP:").grid(row=1, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.temp_var, font=('Arial', 14, 'bold')).grid(row=1, column=1, sticky='w', padx=5)
        ttk.Label(common_frame, text="STATUS:").grid(row=2, column=0, sticky='e', padx=5, pady=2)
        ttk.Label(common_frame, textvariable=self.status_word_var, font=('Arial', 12)).grid(row=2, column=1, sticky='w', padx=5)
        
        # Buttons
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Refresh Readings", command=self.refresh_readings).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Clear Faults", command=self.clear_faults).pack(side='left', padx=5)
        
    def create_voltage_tab(self, parent):
        # Channel selection
        ch_frame = ttk.LabelFrame(parent, text="Channel Selection")
        ch_frame.pack(fill='x', padx=10, pady=5)
        
        self.num_channels_var = tk.IntVar(value=2)
        ttk.Label(ch_frame, text="Number of Channels:").grid(row=0, column=0, padx=5, pady=5)
        ttk.Spinbox(ch_frame, from_=1, to=2, textvariable=self.num_channels_var, width=5).grid(row=0, column=1, padx=5, pady=5)
        
        # Channel 0 settings
        self.ch0_frame = ttk.LabelFrame(parent, text="Channel 0 (VCORE)")
        self.ch0_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(self.ch0_frame, text="Voltage Limits:").grid(row=0, column=0, padx=5, pady=2)
        self.ch0_limits_label = ttk.Label(self.ch0_frame, text=f"Min: {self.limits[0]['min']:.3f}V | Typ: {self.limits[0]['typ']:.3f}V | Max: {self.limits[0]['max']:.3f}V")
        self.ch0_limits_label.grid(row=0, column=1, columnspan=3, padx=5, pady=2)
        
        ttk.Label(self.ch0_frame, text="Target Voltage (V):").grid(row=1, column=0, padx=5, pady=5)
        self.ch0_target_var = tk.StringVar(value="0.850")
        self.ch0_target_entry = ttk.Entry(self.ch0_frame, textvariable=self.ch0_target_var, width=10)
        self.ch0_target_entry.grid(row=1, column=1, padx=5, pady=5)
        
        self.ch0_slider = ttk.Scale(self.ch0_frame, from_=self.limits[0]['min'], to=self.limits[0]['max'], 
                                     orient='horizontal', length=300, command=self.ch0_slider_changed)
        self.ch0_slider.set(0.850)
        self.ch0_slider.grid(row=1, column=2, columnspan=2, padx=5, pady=5)
        
        ttk.Button(self.ch0_frame, text="Set Min", command=lambda: self.set_ch0_voltage(self.limits[0]['min'])).grid(row=2, column=0, padx=5, pady=2)
        ttk.Button(self.ch0_frame, text="Set Typ", command=lambda: self.set_ch0_voltage(self.limits[0]['typ'])).grid(row=2, column=1, padx=5, pady=2)
        ttk.Button(self.ch0_frame, text="Set Max", command=lambda: self.set_ch0_voltage(self.limits[0]['max'])).grid(row=2, column=2, padx=5, pady=2)
        ttk.Button(self.ch0_frame, text="Apply", command=self.apply_ch0).grid(row=2, column=3, padx=5, pady=2)
        
        # Channel 1 settings
        self.ch1_frame = ttk.LabelFrame(parent, text="Channel 1 (VMEM)")
        self.ch1_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(self.ch1_frame, text="Voltage Limits:").grid(row=0, column=0, padx=5, pady=2)
        self.ch1_limits_label = ttk.Label(self.ch1_frame, text=f"Min: {self.limits[1]['min']:.3f}V | Typ: {self.limits[1]['typ']:.3f}V | Max: {self.limits[1]['max']:.3f}V")
        self.ch1_limits_label.grid(row=0, column=1, columnspan=3, padx=5, pady=2)
        
        ttk.Label(self.ch1_frame, text="Target Voltage (V):").grid(row=1, column=0, padx=5, pady=5)
        self.ch1_target_var = tk.StringVar(value="1.200")
        self.ch1_target_entry = ttk.Entry(self.ch1_frame, textvariable=self.ch1_target_var, width=10)
        self.ch1_target_entry.grid(row=1, column=1, padx=5, pady=5)
        
        self.ch1_slider = ttk.Scale(self.ch1_frame, from_=self.limits[1]['min'], to=self.limits[1]['max'], 
                                     orient='horizontal', length=300, command=self.ch1_slider_changed)
        self.ch1_slider.set(1.200)
        self.ch1_slider.grid(row=1, column=2, columnspan=2, padx=5, pady=5)
        
        ttk.Button(self.ch1_frame, text="Set Min", command=lambda: self.set_ch1_voltage(self.limits[1]['min'])).grid(row=2, column=0, padx=5, pady=2)
        ttk.Button(self.ch1_frame, text="Set Typ", command=lambda: self.set_ch1_voltage(self.limits[1]['typ'])).grid(row=2, column=1, padx=5, pady=2)
        ttk.Button(self.ch1_frame, text="Set Max", command=lambda: self.set_ch1_voltage(self.limits[1]['max'])).grid(row=2, column=2, padx=5, pady=2)
        ttk.Button(self.ch1_frame, text="Apply", command=self.apply_ch1).grid(row=2, column=3, padx=5, pady=2)
        
        # Actions
        action_frame = ttk.LabelFrame(parent, text="Actions")
        action_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(action_frame, text="Apply All Channels", command=self.apply_all).pack(side='left', padx=10, pady=10)
        ttk.Button(action_frame, text="Store to EEPROM", command=self.store_eeprom).pack(side='left', padx=10, pady=10)
        ttk.Button(action_frame, text="Restore from EEPROM", command=self.restore_eeprom).pack(side='left', padx=10, pady=10)
        ttk.Button(action_frame, text="Read Current Values", command=self.read_current_voltages).pack(side='left', padx=10, pady=10)
        
    def create_config_tab(self, parent):
        # File selection
        file_frame = ttk.LabelFrame(parent, text="Configuration File")
        file_frame.pack(fill='x', padx=10, pady=5)
        
        self.file_path_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_path_var, width=70).pack(side='left', padx=5, pady=5)
        ttk.Button(file_frame, text="Browse...", command=self.browse_config).pack(side='left', padx=5, pady=5)
        ttk.Button(file_frame, text="Load", command=self.load_config).pack(side='left', padx=5, pady=5)
        
        # Parsed info
        info_frame = ttk.LabelFrame(parent, text="Loaded Configuration")
        info_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Info display
        self.config_info_text = tk.Text(info_frame, height=8, width=80)
        self.config_info_text.pack(fill='x', padx=5, pady=5)
        
        # Register tree
        tree_frame = ttk.Frame(info_frame)
        tree_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        columns = ('Page', 'Register', 'Name', 'Hex Value', 'Decoded')
        self.config_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=12)
        
        for col in columns:
            self.config_tree.heading(col, text=col)
            self.config_tree.column(col, width=120)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.config_tree.yview)
        self.config_tree.configure(yscrollcommand=scrollbar.set)
        
        self.config_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Apply buttons
        apply_frame = ttk.Frame(parent)
        apply_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(apply_frame, text="Apply Configuration to Device", command=self.apply_config).pack(side='left', padx=5)
        ttk.Button(apply_frame, text="Apply & Store to EEPROM", command=self.apply_and_store).pack(side='left', padx=5)
        
    def create_register_tab(self, parent):
        # Read frame
        read_frame = ttk.LabelFrame(parent, text="Read Register")
        read_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(read_frame, text="Page:").grid(row=0, column=0, padx=5, pady=5)
        self.read_page_var = tk.StringVar(value="0")
        ttk.Entry(read_frame, textvariable=self.read_page_var, width=5).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(read_frame, text="Register (hex):").grid(row=0, column=2, padx=5, pady=5)
        self.read_reg_var = tk.StringVar(value="21")
        ttk.Entry(read_frame, textvariable=self.read_reg_var, width=8).grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(read_frame, text="Size:").grid(row=0, column=4, padx=5, pady=5)
        self.read_size_var = tk.StringVar(value="word")
        ttk.Combobox(read_frame, textvariable=self.read_size_var, values=['byte', 'word'], width=6).grid(row=0, column=5, padx=5, pady=5)
        
        ttk.Button(read_frame, text="Read", command=self.read_register).grid(row=0, column=6, padx=10, pady=5)
        
        self.read_result_var = tk.StringVar(value="")
        ttk.Label(read_frame, textvariable=self.read_result_var, font=('Courier', 12)).grid(row=0, column=7, padx=10, pady=5)
        
        # Write frame
        write_frame = ttk.LabelFrame(parent, text="Write Register")
        write_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(write_frame, text="Page:").grid(row=0, column=0, padx=5, pady=5)
        self.write_page_var = tk.StringVar(value="0")
        ttk.Entry(write_frame, textvariable=self.write_page_var, width=5).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(write_frame, text="Register (hex):").grid(row=0, column=2, padx=5, pady=5)
        self.write_reg_var = tk.StringVar(value="21")
        ttk.Entry(write_frame, textvariable=self.write_reg_var, width=8).grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(write_frame, text="Value (hex):").grid(row=0, column=4, padx=5, pady=5)
        self.write_val_var = tk.StringVar(value="0DAE")
        ttk.Entry(write_frame, textvariable=self.write_val_var, width=10).grid(row=0, column=5, padx=5, pady=5)
        
        ttk.Label(write_frame, text="Size:").grid(row=0, column=6, padx=5, pady=5)
        self.write_size_var = tk.StringVar(value="word")
        ttk.Combobox(write_frame, textvariable=self.write_size_var, values=['byte', 'word'], width=6).grid(row=0, column=7, padx=5, pady=5)
        
        ttk.Button(write_frame, text="Write", command=self.write_register).grid(row=0, column=8, padx=10, pady=5)
        
        # Command frame
        cmd_frame = ttk.LabelFrame(parent, text="Send Command (No Data)")
        cmd_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(cmd_frame, text="Command (hex):").grid(row=0, column=0, padx=5, pady=5)
        self.cmd_var = tk.StringVar(value="15")
        ttk.Entry(cmd_frame, textvariable=self.cmd_var, width=8).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Button(cmd_frame, text="Send", command=self.send_cmd).grid(row=0, column=2, padx=10, pady=5)
        
        ttk.Label(cmd_frame, text="Common: 0x03=CLEAR_FAULTS, 0x15=STORE_USER_ALL, 0x16=RESTORE_USER_ALL").grid(row=0, column=3, padx=5, pady=5)
        
        # Log
        log_frame = ttk.LabelFrame(parent, text="Log")
        log_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.log_text = tk.Text(log_frame, height=15)
        self.log_text.pack(fill='both', expand=True, padx=5, pady=5)
        
    # === Event Handlers ===
    
    def log(self, msg):
        self.log_text.insert('end', f"{msg}\n")
        self.log_text.see('end')
        
    def connect(self):
        try:
            addr = int(self.addr_var.get(), 16)
            self.dev.addr = addr
            self.dev.wa = addr << 1
            self.dev.ra = (addr << 1) | 1
            
            if self.dev.open():
                self.status_var.set(f"Connected to 0x{addr:02X}")
                self.connect_btn.config(state='disabled')
                self.disconnect_btn.config(state='normal')
                self.refresh_readings()
                self.read_device_info()
            else:
                messagebox.showerror("Error", "Failed to connect to DC1613A")
        except Exception as e:
            messagebox.showerror("Error", str(e))
            
    def disconnect(self):
        self.dev.close()
        self.status_var.set("Disconnected")
        self.connect_btn.config(state='normal')
        self.disconnect_btn.config(state='disabled')
        
    def read_device_info(self):
        if not self.dev.connected:
            return
        
        self.info_text.delete('1.0', 'end')
        
        pmbus_rev = self.dev.read_byte(0x98)
        mfr_id = self.dev.read_word(0xAD)
        
        self.info_text.insert('end', f"PMBus Revision: 0x{pmbus_rev:02X}\n" if pmbus_rev else "PMBus Revision: N/A\n")
        self.info_text.insert('end', f"MFR_SPECIAL_ID: 0x{mfr_id:04X}\n" if mfr_id else "MFR_SPECIAL_ID: N/A\n")
        self.info_text.insert('end', f"I2C Address: 0x{self.dev.addr:02X}\n")
        self.info_text.insert('end', f"Channels: 2\n")
        
    def refresh_readings(self):
        if not self.dev.connected:
            return
        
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
            
    def clear_faults(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        self.dev.send_command(0x03)
        self.status_var.set("Faults cleared")
        self.refresh_readings()
        
    def ch0_slider_changed(self, val):
        self.ch0_target_var.set(f"{float(val):.3f}")
        
    def ch1_slider_changed(self, val):
        self.ch1_target_var.set(f"{float(val):.3f}")
        
    def set_ch0_voltage(self, voltage):
        self.ch0_target_var.set(f"{voltage:.3f}")
        self.ch0_slider.set(voltage)
        
    def set_ch1_voltage(self, voltage):
        self.ch1_target_var.set(f"{voltage:.3f}")
        self.ch1_slider.set(voltage)
        
    def apply_ch0(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        try:
            voltage = float(self.ch0_target_var.get())
            if voltage < self.limits[0]['min'] or voltage > self.limits[0]['max']:
                if not messagebox.askyesno("Warning", f"Voltage {voltage}V is outside limits ({self.limits[0]['min']}-{self.limits[0]['max']}V). Continue?"):
                    return
            
            raw = voltage_to_linear16(voltage)
            self.dev.set_page(0)
            self.dev.write_word(0x21, raw)
            self.status_var.set(f"CH0 set to {voltage:.4f}V (0x{raw:04X})")
            self.refresh_readings()
        except ValueError:
            messagebox.showerror("Error", "Invalid voltage value")
            
    def apply_ch1(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        try:
            voltage = float(self.ch1_target_var.get())
            if voltage < self.limits[1]['min'] or voltage > self.limits[1]['max']:
                if not messagebox.askyesno("Warning", f"Voltage {voltage}V is outside limits ({self.limits[1]['min']}-{self.limits[1]['max']}V). Continue?"):
                    return
            
            raw = voltage_to_linear16(voltage)
            self.dev.set_page(1)
            self.dev.write_word(0x21, raw)
            self.status_var.set(f"CH1 set to {voltage:.4f}V (0x{raw:04X})")
            self.refresh_readings()
        except ValueError:
            messagebox.showerror("Error", "Invalid voltage value")
            
    def apply_all(self):
        self.apply_ch0()
        self.apply_ch1()
        
    def store_eeprom(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        if messagebox.askyesno("Confirm", "Store current settings to EEPROM?"):
            self.dev.send_command(0x15)  # STORE_USER_ALL
            time.sleep(0.5)
            self.status_var.set("Settings stored to EEPROM")
            messagebox.showinfo("Success", "Settings stored to EEPROM")
            
    def restore_eeprom(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        if messagebox.askyesno("Confirm", "Restore settings from EEPROM?"):
            self.dev.send_command(0x16)  # RESTORE_USER_ALL
            time.sleep(0.3)
            self.status_var.set("Settings restored from EEPROM")
            self.refresh_readings()
            self.read_current_voltages()
            
    def read_current_voltages(self):
        if not self.dev.connected:
            return
        
        self.dev.set_page(0)
        cmd_0 = self.dev.read_word(0x21)
        if cmd_0:
            v0 = linear16_to_voltage(cmd_0)
            self.ch0_target_var.set(f"{v0:.3f}")
            self.ch0_slider.set(v0)
        
        self.dev.set_page(1)
        cmd_1 = self.dev.read_word(0x21)
        if cmd_1:
            v1 = linear16_to_voltage(cmd_1)
            self.ch1_target_var.set(f"{v1:.3f}")
            self.ch1_slider.set(v1)
            
    def browse_config(self):
        filename = filedialog.askopenfilename(
            title="Select Configuration File",
            filetypes=[("Project Files", "*.proj"), ("All Files", "*.*")],
            initialdir="C:\\ITXR_Validation\\POWER_SUPPLIES"
        )
        if filename:
            self.file_path_var.set(filename)
            
    def load_config(self):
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
            
            # Extract chip info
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
                        'cmd': cmd,
                        'value': int(hex_val, 16),
                        'len': length
                    })
            
            # Parse pages
            for page_elem in chip.findall('Page'):
                page_num = int(page_elem.get('num'))
                page_name = page_elem.get('name', f'Page {page_num}')
                regs = []
                for reg in page_elem.findall('Reg'):
                    cmd = int(reg.get('cmd'), 16)
                    hex_val = reg.get('hex')
                    length = int(reg.get('len'))
                    regs.append({
                        'cmd': cmd,
                        'value': int(hex_val, 16),
                        'len': length
                    })
                self.config_data['pages'][page_num] = {
                    'name': page_name,
                    'regs': regs
                }
            
            # Update UI
            self.config_info_text.delete('1.0', 'end')
            self.config_info_text.insert('end', f"Model: {model}\n")
            self.config_info_text.insert('end', f"Address: {addr}\n")
            self.config_info_text.insert('end', f"Global Registers: {len(self.config_data['global_regs'])}\n")
            self.config_info_text.insert('end', f"Pages: {len(self.config_data['pages'])}\n\n")
            
            # Extract voltage settings
            for page_num, page_data in self.config_data['pages'].items():
                for reg in page_data['regs']:
                    if reg['cmd'] == 0x21:  # VOUT_COMMAND
                        voltage = linear16_to_voltage(reg['value'])
                        self.config_info_text.insert('end', f"Channel {page_num} VOUT_COMMAND: 0x{reg['value']:04X} = {voltage:.4f}V\n")
                        
                        # Auto-populate voltage controls
                        if page_num == 0:
                            self.ch0_target_var.set(f"{voltage:.3f}")
                            if self.limits[0]['min'] <= voltage <= self.limits[0]['max']:
                                self.ch0_slider.set(voltage)
                        elif page_num == 1:
                            self.ch1_target_var.set(f"{voltage:.3f}")
                            if self.limits[1]['min'] <= voltage <= self.limits[1]['max']:
                                self.ch1_slider.set(voltage)
            
            # Update address field
            self.addr_var.set(f"{self.config_data['address']:02X}")
            
            # Populate tree
            self.config_tree.delete(*self.config_tree.get_children())
            
            for reg in self.config_data['global_regs']:
                name = PMBUS_REGS.get(reg['cmd'], f"0x{reg['cmd']:02X}")
                if reg['len'] == 1:
                    hex_str = f"0x{reg['value']:02X}"
                else:
                    hex_str = f"0x{reg['value']:04X}"
                decoded = self.decode_reg(reg['cmd'], reg['value'], reg['len'])
                self.config_tree.insert('', 'end', values=('Global', f"0x{reg['cmd']:02X}", name, hex_str, decoded))
            
            for page_num, page_data in self.config_data['pages'].items():
                for reg in page_data['regs']:
                    name = PMBUS_REGS.get(reg['cmd'], f"0x{reg['cmd']:02X}")
                    if reg['len'] == 1:
                        hex_str = f"0x{reg['value']:02X}"
                    else:
                        hex_str = f"0x{reg['value']:04X}"
                    decoded = self.decode_reg(reg['cmd'], reg['value'], reg['len'])
                    self.config_tree.insert('', 'end', values=(f"Page {page_num}", f"0x{reg['cmd']:02X}", name, hex_str, decoded))
            
            self.status_var.set(f"Loaded config: {filepath}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load config: {str(e)}")
            
    def decode_reg(self, cmd, value, length):
        """Decode register value to human-readable format"""
        if cmd == 0x21:  # VOUT_COMMAND
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd == 0x24:  # VOUT_MAX
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd == 0x25:  # VOUT_MARGIN_HIGH
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd == 0x26:  # VOUT_MARGIN_LOW
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd in [0x40, 0x42, 0x43, 0x44]:  # OV/UV limits
            return f"{linear16_to_voltage(value):.4f} V"
        elif cmd == 0x01:  # OPERATION
            if value == 0x80:
                return "ON, No Margin"
            elif value == 0x00:
                return "OFF"
            return ""
        return ""
            
    def apply_config(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        if not self.config_data:
            messagebox.showwarning("Warning", "No configuration loaded")
            return
        
        if not messagebox.askyesno("Confirm", "Apply loaded configuration to device?"):
            return
        
        try:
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
            
            self.status_var.set("Configuration applied")
            self.refresh_readings()
            messagebox.showinfo("Success", "Configuration applied to device")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply config: {str(e)}")
            
    def apply_and_store(self):
        self.apply_config()
        time.sleep(0.3)
        self.store_eeprom()
        
    def read_register(self):
        if not self.dev.connected:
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
                    self.read_result_var.set(f"0x{val:02X} ({val})")
                    self.log(f"Read Page {page} Reg 0x{reg:02X}: 0x{val:02X}")
                else:
                    self.read_result_var.set("Read failed")
            else:
                val = self.dev.read_word(reg)
                if val is not None:
                    self.read_result_var.set(f"0x{val:04X} ({val})")
                    self.log(f"Read Page {page} Reg 0x{reg:02X}: 0x{val:04X}")
                else:
                    self.read_result_var.set("Read failed")
                    
        except ValueError:
            messagebox.showerror("Error", "Invalid page or register value")
            
    def write_register(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            page = int(self.write_page_var.get())
            reg = int(self.write_reg_var.get(), 16)
            val = int(self.write_val_var.get(), 16)
            size = self.write_size_var.get()
            
            self.dev.set_page(page)
            
            if size == 'byte':
                self.dev.write_byte(reg, val)
                self.log(f"Write Page {page} Reg 0x{reg:02X}: 0x{val:02X}")
            else:
                self.dev.write_word(reg, val)
                self.log(f"Write Page {page} Reg 0x{reg:02X}: 0x{val:04X}")
                
            self.status_var.set(f"Written 0x{val:X} to Page {page} Reg 0x{reg:02X}")
            
        except ValueError:
            messagebox.showerror("Error", "Invalid values")
            
    def send_cmd(self):
        if not self.dev.connected:
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            cmd = int(self.cmd_var.get(), 16)
            self.dev.send_command(cmd)
            self.log(f"Sent command 0x{cmd:02X}")
            self.status_var.set(f"Sent command 0x{cmd:02X}")
        except ValueError:
            messagebox.showerror("Error", "Invalid command value")

    # === LTC2937 Sequencer Methods ===
    
    # LTC2937 ON configuration (sequencer enabled)
    LTC2937_ON_CONFIG = {
        0x00: 0x3AA8, 0x01: 0x2313, 0x02: 0x3A04, 0x03: 0x1000,
        0x04: 0x9B1E, 0x05: 0x9B1E, 0x06: 0x9B1E, 0x07: 0x9B1E,
        0x08: 0x9B1E, 0x09: 0x9B1E,
        0x0A: 0xE000, 0x0B: 0xE000, 0x0C: 0xE000, 0x0D: 0xE000,
        0x0E: 0xE000, 0x0F: 0xE000,
        0x10: 0x0000, 0x11: 0x0000, 0x12: 0x0000, 0x13: 0x0000,
        0x14: 0x0000, 0x15: 0x0000,
        0x16: 0x5801, 0x17: 0x5801, 0x18: 0xA802, 0x19: 0x0802,
        0x1A: 0x5803, 0x1B: 0x5800, 0x1C: 0xA803, 0x1D: 0xA803,
        0x1E: 0x5802, 0x1F: 0x5802, 0x20: 0xA801, 0x21: 0xA801,
        0x22: 0x101F, 0x23: 0x0457,
    }
    
    # LTC2937 OFF configuration (sequencer disabled)
    LTC2937_OFF_CONFIG = {
        0x00: 0x3AA8, 0x01: 0x2313, 0x02: 0x3A08, 0x03: 0x1111,
        0x04: 0x4B19, 0x05: 0x9B1E, 0x06: 0x462A, 0x07: 0x9B1E,
        0x08: 0x5D3C, 0x09: 0x9B1E,
        0x0A: 0xE000, 0x0B: 0xE000, 0x0C: 0xE000, 0x0D: 0xE000,
        0x0E: 0xE000, 0x0F: 0xE000,
        0x10: 0x0000, 0x11: 0x0000, 0x12: 0x0000, 0x13: 0x0000,
        0x14: 0x0000, 0x15: 0x0000,
        0x16: 0x5801, 0x17: 0x5802, 0x18: 0xA802, 0x19: 0x0803,
        0x1A: 0x5803, 0x1B: 0x5804, 0x1C: 0xA804, 0x1D: 0xA803,
        0x1E: 0x5803, 0x1F: 0x5802, 0x20: 0xA802, 0x21: 0xA801,
        0x22: 0xB03F, 0x23: 0x0457,
    }
    
    def create_sequencer_tab(self, parent):
        """Create the LTC2937 Sequencer control tab"""
        # Info frame
        info_frame = ttk.LabelFrame(parent, text="LTC2937 Power Sequencer")
        info_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(info_frame, text="I2C Address: 0x49 (7-bit) | Controls power rail sequencing").pack(padx=5, pady=5)
        ttk.Label(info_frame, text="ON Config: Sequencer enabled (570XPS_LTC2937_0x49_settings_2019MAY10A.proj)").pack(padx=5, pady=2)
        ttk.Label(info_frame, text="OFF Config: Sequencer disabled (AXUS_LTC2937_0x49_sequencer_off_oct27.proj)").pack(padx=5, pady=2)
        
        # Control buttons frame
        btn_frame = ttk.LabelFrame(parent, text="Sequencer Control")
        btn_frame.pack(fill='x', padx=10, pady=10)
        
        # Big buttons for ON/OFF
        on_btn = tk.Button(btn_frame, text="Sequencer ON", command=self.sequencer_on,
                          bg='green', fg='white', font=('Arial', 14, 'bold'),
                          width=20, height=2)
        on_btn.pack(side='left', padx=20, pady=20)
        
        off_btn = tk.Button(btn_frame, text="Sequencer OFF", command=self.sequencer_off,
                           bg='red', fg='white', font=('Arial', 14, 'bold'),
                           width=20, height=2)
        off_btn.pack(side='left', padx=20, pady=20)
        
        # Progress frame
        progress_frame = ttk.LabelFrame(parent, text="Programming Progress")
        progress_frame.pack(fill='x', padx=10, pady=5)
        
        self.seq_progress_var = tk.DoubleVar(value=0)
        self.seq_progress = ttk.Progressbar(progress_frame, variable=self.seq_progress_var,
                                            maximum=100, length=400)
        self.seq_progress.pack(padx=10, pady=10)
        
        self.seq_status_var = tk.StringVar(value="Ready")
        ttk.Label(progress_frame, textvariable=self.seq_status_var, font=('Arial', 11)).pack(pady=5)
        
        # Log frame
        log_frame = ttk.LabelFrame(parent, text="Sequencer Log")
        log_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.seq_log_text = tk.Text(log_frame, height=15, width=80)
        self.seq_log_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        scrollbar = ttk.Scrollbar(self.seq_log_text, orient='vertical', command=self.seq_log_text.yview)
        self.seq_log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
    
    def seq_log(self, msg):
        """Log message to sequencer log"""
        self.seq_log_text.insert('end', f"{msg}\n")
        self.seq_log_text.see('end')
        self.root.update()
    
    def program_ltc2937(self, config, name):
        """Program LTC2937 with given configuration"""
        try:
            self.seq_log(f"\n{'='*50}")
            self.seq_log(f"Programming LTC2937 with {name} configuration...")
            self.seq_log(f"{'='*50}")
            self.seq_status_var.set(f"Programming {name}...")
            self.seq_progress_var.set(0)
            self.root.update()
            
            # Open serial connection
            ser = serial.Serial('COM4', 460800, timeout=1.0)
            time.sleep(0.3)
            
            # Initialize adapter
            self.seq_log("Initializing DC1613A adapter...")
            for _ in range(3):
                ser.write(b'MI')
                time.sleep(0.2)
                ser.read(ser.in_waiting)
            
            # Set I2C speed
            ser.write(b'X4')
            time.sleep(0.1)
            ser.read(ser.in_waiting)
            
            # Set write address for LTC2937 (0x49)
            ser.write(b'w92Z')
            time.sleep(0.05)
            ser.read(ser.in_waiting)
            
            # Program all registers
            total_regs = len(config)
            errors = 0
            
            for i, (reg, value) in enumerate(sorted(config.items())):
                lsb = value & 0xFF
                msb = (value >> 8) & 0xFF
                cmd = f'sS92S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
                
                ser.reset_input_buffer()
                ser.write(cmd.encode())
                time.sleep(0.02)
                resp = ser.read(ser.in_waiting)
                
                ok = b'N' not in resp
                if not ok:
                    errors += 1
                status = "OK" if ok else "NACK"
                self.seq_log(f"  Reg 0x{reg:02X} = 0x{value:04X}  {status}")
                
                progress = ((i + 1) / total_regs) * 80  # 80% for programming
                self.seq_progress_var.set(progress)
                self.root.update()
            
            if errors > 0:
                self.seq_log(f"\nERROR: {errors} registers failed to write!")
                ser.close()
                self.seq_status_var.set(f"FAILED - {errors} errors")
                return False
            
            # Store to EEPROM
            self.seq_log("\nStoring to EEPROM...")
            self.seq_status_var.set("Storing to EEPROM...")
            self.seq_progress_var.set(85)
            self.root.update()
            
            # STORE_USER command
            ser.reset_input_buffer()
            ser.write(b'sS92S25pZ')
            time.sleep(0.1)
            self.seq_log("  STORE_USER (0x25) sent")
            time.sleep(5)  # Wait for EEPROM write
            
            self.seq_progress_var.set(90)
            self.root.update()
            
            # Undocumented commands from LTpowerPlay captures
            ser.reset_input_buffer()
            ser.write(b'sS92S2EpZ')
            time.sleep(0.5)
            self.seq_log("  Command 0x2E sent")
            
            ser.reset_input_buffer()
            ser.write(b'sS92S2CpZ')
            time.sleep(0.5)
            self.seq_log("  Command 0x2C sent")
            
            time.sleep(3)  # Final wait
            
            ser.close()
            
            self.seq_progress_var.set(100)
            self.seq_log(f"\n{'='*50}")
            self.seq_log(f"SUCCESS! {name} configuration programmed and stored.")
            self.seq_log(f"Power cycle the board to apply changes.")
            self.seq_log(f"{'='*50}")
            self.seq_status_var.set(f"{name} - Complete! Power cycle to apply.")
            
            messagebox.showinfo("Success", 
                f"{name} configuration programmed and stored to EEPROM.\n\n"
                f"Power cycle the board to apply the new settings.")
            return True
            
        except serial.SerialException as e:
            self.seq_log(f"\nERROR: Serial port error - {e}")
            self.seq_status_var.set("ERROR - Check COM port")
            messagebox.showerror("Error", f"Serial port error: {e}\n\nMake sure COM4 is available.")
            return False
        except Exception as e:
            self.seq_log(f"\nERROR: {e}")
            self.seq_status_var.set(f"ERROR - {e}")
            messagebox.showerror("Error", str(e))
            return False
    
    def sequencer_on(self):
        """Program sequencer ON configuration"""
        if messagebox.askyesno("Confirm", "Program LTC2937 with SEQUENCER ON configuration?\n\nThis will enable power rail sequencing."):
            self.program_ltc2937(self.LTC2937_ON_CONFIG, "Sequencer ON")
    
    def sequencer_off(self):
        """Program sequencer OFF configuration"""
        if messagebox.askyesno("Confirm", "Program LTC2937 with SEQUENCER OFF configuration?\n\nThis will disable power rail sequencing."):
            self.program_ltc2937(self.LTC2937_OFF_CONFIG, "Sequencer OFF")


def main():
    root = tk.Tk()
    app = LTC3888GUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
