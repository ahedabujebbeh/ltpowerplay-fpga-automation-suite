"""
FPGA Test Suite GUI - v8 (Dynamic Channels, Simplified UI)
============================================================
- Tab 1: Vishay SiC450 Power Supply (Direct USB via WinUSB)
- Tab 2: LTC3888 Core Controller (Direct USB via DC1613A - WORKING PROTOCOL)
- Tab 3: QSPI Programming (Quartus quartus_pgm)

WORKFLOW: Load Config File FIRST → Connect → Controls auto-populated
- Supports variable number of channels (dynamically created from config)
- Simplified Step 4: Apply (green) and Read (grey)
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
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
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
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_byte(self, reg):
        c = f'sS{self.wa:02X}S{reg:02X}sS{self.ra:02X}QZ'
        r = self._cmd(c)
        if len(r) == 2:
            return int(r, 16)
        return None
    
    def read_word(self, reg):
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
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

        status_frame = ttk.LabelFrame(self, text="Connection Status", padding=10)
        status_frame.pack(fill='x', padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Disconnected", 
                                      foreground='red', font=('Arial', 12, 'bold'))
        self.status_label.pack(side='left')
        
        self.connect_btn = ttk.Button(status_frame, text="Connect", command=self._toggle_connect)
        self.connect_btn.pack(side='right', padx=5)

        info_frame = ttk.LabelFrame(self, text="Live Readings", padding=10)
        info_frame.pack(fill='x', padx=10, pady=5)
        
        self.info_labels = {}
        for i, label in enumerate(['VIN', 'VOUT', 'IOUT', 'Temp', 'Power']):
            ttk.Label(info_frame, text=f"{label}:").grid(row=0, column=i*2, padx=5)
            self.info_labels[label] = ttk.Label(info_frame, text="--", font=('Arial', 12, 'bold'))
            self.info_labels[label].grid(row=0, column=i*2+1, padx=5)
        
        ttk.Button(info_frame, text="↻ Refresh", command=self._refresh_info).grid(row=0, column=10, padx=10)

        config_frame = ttk.LabelFrame(self, text="Configuration File", padding=10)
        config_frame.pack(fill='x', padx=10, pady=5)
        
        self.config_var = tk.StringVar(value="No file selected")
        ttk.Label(config_frame, textvariable=self.config_var, width=50).pack(side='left', padx=10)
        ttk.Button(config_frame, text="Browse...", command=self._browse_config).pack(side='left', padx=5)

        prog_frame = ttk.LabelFrame(self, text="Programming", padding=10)
        prog_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(prog_frame, text="▶ Program All", command=self._program_all, width=20).pack(side='left', padx=5)
        ttk.Button(prog_frame, text="Clear Faults", command=self._clear_faults, width=15).pack(side='left', padx=5)
        ttk.Button(prog_frame, text="Store NVM", command=self._store_nvm, width=15).pack(side='left', padx=5)
        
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
        path = filedialog.askopenfilename(filetypes=[("SiC Config", "*.sicConfig"), ("All Files", "*.*")])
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
            ttk.Label(self, text="ftd2xx module not available", font=('Arial', 12)).pack(pady=50)
            ttk.Label(self, text="Install with: pip install ftd2xx", font=('Arial', 10)).pack()
            return

        # =================================================================
        # STEP 1: Load Configuration File
        # =================================================================
        step1_frame = ttk.LabelFrame(self, text="Step 1: Load Configuration File", padding=10)
        step1_frame.pack(fill='x', padx=10, pady=5)
        
        file_row = ttk.Frame(step1_frame)
        file_row.pack(fill='x', pady=5)
        
        self.file_path_var = tk.StringVar(value="")
        ttk.Entry(file_row, textvariable=self.file_path_var, width=55).pack(side='left', padx=5)
        ttk.Button(file_row, text="Browse...", command=self._browse_config).pack(side='left', padx=5)
        ttk.Button(file_row, text="Load Config", command=self._load_config, width=12).pack(side='left', padx=5)
        
        self.config_status_var = tk.StringVar(value="No configuration loaded")
        self.config_status_label = ttk.Label(step1_frame, textvariable=self.config_status_var, 
                                             font=('Arial', 10), foreground='gray')
        self.config_status_label.pack(anchor='w', pady=5)
        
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
        
        ttk.Button(conn_row, text="Clear Faults", command=self._clear_faults).pack(side='left', padx=5)
        
        # Readings frame (will hold dynamic channel readings)
        self.readings_frame = ttk.Frame(step2_frame)
        self.readings_frame.pack(fill='x', pady=10)
        
        # Common readings (always present)
        self.common_read = ttk.LabelFrame(self.readings_frame, text="Common", padding=5)
        self.common_read.pack(side='right', fill='both', padx=5)
        
        self.vin_var = tk.StringVar(value="--- V")
        self.temp_var = tk.StringVar(value="--- °C")
        
        ttk.Label(self.common_read, text="VIN:").grid(row=0, column=0, padx=5)
        ttk.Label(self.common_read, textvariable=self.vin_var, font=('Arial', 12, 'bold')).grid(row=0, column=1, padx=5)
        ttk.Label(self.common_read, text="TEMP:").grid(row=1, column=0, padx=5)
        ttk.Label(self.common_read, textvariable=self.temp_var, font=('Arial', 12, 'bold')).grid(row=1, column=1, padx=5)
        
        # =================================================================
        # STEP 3: Voltage Control (Dynamic - created when config loads)
        # =================================================================
        self.step3_frame = ttk.LabelFrame(self, text="Step 3: Voltage Control (from config file)", padding=10)
        self.step3_frame.pack(fill='x', padx=10, pady=5)
        
        self.channels_container = ttk.Frame(self.step3_frame)
        self.channels_container.pack(fill='x')
        
        ttk.Label(self.channels_container, text="Load configuration file to see channel controls", 
                 foreground='gray').pack(pady=20)
        
        # =================================================================
        # STEP 4: Actions (Apply green, Read grey)
        # =================================================================
        step4_frame = ttk.LabelFrame(self, text="Step 4: Actions", padding=10)
        step4_frame.pack(fill='x', padx=10, pady=5)
        
        # Apply button (green)
        self.apply_btn = tk.Button(step4_frame, text="✓ Apply", command=self._apply_all, 
                                   width=15, height=2, bg='#4CAF50', fg='white', 
                                   font=('Arial', 11, 'bold'), relief='raised')
        self.apply_btn.pack(side='left', padx=20, pady=5)
        
        # Read button (grey)
        self.read_btn = tk.Button(step4_frame, text="↻ Read", command=self._read_all,
                                  width=15, height=2, bg='#9E9E9E', fg='white',
                                  font=('Arial', 11, 'bold'), relief='raised')
        self.read_btn.pack(side='left', padx=20, pady=5)
        
        self.action_status_var = tk.StringVar(value="")
        ttk.Label(step4_frame, textvariable=self.action_status_var, font=('Arial', 11)).pack(side='right', padx=20)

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
            read_frame = ttk.LabelFrame(self.readings_frame, text=f"CH{ch_num}", padding=5)
            read_frame.pack(side='left', fill='both', expand=True, padx=5)
            
            vout_var = tk.StringVar(value="--- V")
            iout_var = tk.StringVar(value="--- A")
            
            ttk.Label(read_frame, text="VOUT:").grid(row=0, column=0, padx=3)
            ttk.Label(read_frame, textvariable=vout_var, font=('Arial', 11, 'bold')).grid(row=0, column=1, padx=3)
            ttk.Label(read_frame, text="IOUT:").grid(row=1, column=0, padx=3)
            ttk.Label(read_frame, textvariable=iout_var, font=('Arial', 11, 'bold')).grid(row=1, column=1, padx=3)
            
            ch_data['vout_var'] = vout_var
            ch_data['iout_var'] = iout_var
            
            # Create control frame for this channel
            ch_frame = ttk.LabelFrame(self.channels_container, text=f"Channel {ch_num} ({limits.get('name', '')})", padding=8)
            ch_frame.pack(fill='x', pady=3)
            
            # Limits label
            limits_text = f"Min: {limits['min']:.3f}V | Typ: {limits['typ']:.3f}V | Max: {limits['max']:.3f}V"
            ttk.Label(ch_frame, text=limits_text, font=('Arial', 9)).pack(anchor='w')
            
            # Control row
            ctrl_row = ttk.Frame(ch_frame)
            ctrl_row.pack(fill='x', pady=5)
            
            ttk.Label(ctrl_row, text="Target (V):").pack(side='left', padx=5)
            
            target_var = tk.StringVar(value=f"{limits['typ']:.3f}")
            entry = ttk.Entry(ctrl_row, textvariable=target_var, width=10)
            entry.pack(side='left', padx=5)
            
            slider = ttk.Scale(ctrl_row, from_=limits['min'], to=limits['max'], orient='horizontal', length=180,
                              command=lambda v, tv=target_var: tv.set(f"{float(v):.3f}"))
            slider.set(limits['typ'])
            slider.pack(side='left', padx=10)
            
            # Min/Typ/Max buttons
            ttk.Button(ctrl_row, text="Min", width=5,
                      command=lambda tv=target_var, sl=slider, lim=limits: self._quick_set(tv, sl, lim['min'])).pack(side='left', padx=2)
            ttk.Button(ctrl_row, text="Typ", width=5,
                      command=lambda tv=target_var, sl=slider, lim=limits: self._quick_set(tv, sl, lim['typ'])).pack(side='left', padx=2)
            ttk.Button(ctrl_row, text="Max", width=5,
                      command=lambda tv=target_var, sl=slider, lim=limits: self._quick_set(tv, sl, lim['max'])).pack(side='left', padx=2)
            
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
            self.config_status_label.config(foreground='green')
            
            # Create dynamic channel widgets
            self._create_channel_widgets()
            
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
            messagebox.showwarning("Warning", "Not connected")
            return
        if not self.config_loaded:
            messagebox.showwarning("Warning", "No configuration loaded")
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
            messagebox.showwarning("Warning", "Not connected")
            return
        
        try:
            self.action_status_var.set("Reading...")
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


# =============================================================================
# Tab 3: QSPI Programming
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
        root.title("FPGA Test Suite - v8")
        root.geometry("1000x800")

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        log_frame = ttk.LabelFrame(root, text="Log", padding=5)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True)

        self.vishay_tab = VishayTab(self.notebook, self._log)
        self.ltc_tab = LTC3888Tab(self.notebook, self._log)
        self.qspi_tab = QSPITab(self.notebook, self._log)

        self.notebook.add(self.vishay_tab, text="1. Vishay SiC450")
        self.notebook.add(self.ltc_tab, text="2. LTC3888 Controller")
        self.notebook.add(self.qspi_tab, text="3. QSPI Programming")

        self._log("="*50)
        self._log("FPGA Test Suite v8 - Dynamic Channels")
        self._log("="*50)
        self._log("LTC3888: Load Config → Connect → Adjust → Apply")
        self._log("-"*50)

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
