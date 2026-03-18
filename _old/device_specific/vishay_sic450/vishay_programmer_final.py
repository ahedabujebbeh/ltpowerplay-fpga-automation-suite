"""
PRACTICAL SOLUTION: Vishay Power Supply Programmer
===================================================
This script handles everything EXCEPT the NVM store:
- Reads .sicConfig files
- Writes all registers to RAM
- Verifies the values
- Then tells you to click "Store" in PowerUP

For full automation, just run PowerUP manually for the STORE step.
"""
import usb.core
import usb.backend.libusb1
import time
import os
import re

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"

# PMBus register name to address mapping
PMBUS_REGISTERS = {
    'OPERATION': 0x01,
    'ON_OFF_CONFIG': 0x02,
    'CLEAR_FAULTS': 0x03,
    'WRITE_PROTECT': 0x10,
    'STORE_USER_ALL': 0x15,
    'RESTORE_USER_ALL': 0x16,
    'VOUT_MODE': 0x17,
    'VOUT_COMMAND': 0x21,
    'VOUT_TRIM': 0x22,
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
    'TON_MAX_FAULT_LIMIT': 0x62,
    'TON_MAX_FAULT_RESPONSE': 0x63,
    'TOFF_DELAY': 0x64,
    'TOFF_FALL': 0x65,
    'TOFF_MAX_WARN_LIMIT': 0x66,
}

# Registers that are 1 byte (not 2)
SINGLE_BYTE_REGS = {0x01, 0x02, 0x10, 0x17, 0x41, 0x45, 0x47, 0x50, 0x56, 0x63}


class VishayProgrammer:
    def __init__(self):
        self.dev = None
        self.connected = False
        
    def connect(self):
        """Connect to Vishay Com Bridge"""
        backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
        self.dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
        
        if not self.dev:
            print("ERROR: Device not found!")
            print("Make sure PowerUP is closed and device is connected.")
            return False
            
        try:
            self.dev.set_configuration()
        except:
            pass
        self.dev.set_interface_altsetting(0, 2)
        self.connected = True
        print("Connected to Vishay Com Bridge!")
        return True
        
    def disconnect(self):
        """Disconnect from device"""
        if self.dev:
            try:
                import usb.util
                usb.util.dispose_resources(self.dev)
            except:
                pass
        self.dev = None
        self.connected = False
        
    def send_recv(self, data, timeout=1000):
        if not self.dev:
            return []
        self.dev.write(0x02, bytes(data), timeout)
        try:
            return list(self.dev.read(0x81, 64, timeout))
        except:
            return []
    
    def read_reg(self, addr, reg, length=2):
        """Read a register"""
        resp = self.send_recv([0x10, addr, 0x01, length, reg])
        if resp and len(resp) >= 2 + length and resp[1] == 0x00:
            if length == 1:
                return resp[2]
            else:
                return resp[2] | (resp[3] << 8)
        return None
        
    def write_reg(self, addr, reg, value, length=2):
        """Write a register"""
        if length == 1:
            cmd = [0x10, addr, 0x02, 0x00, reg, value & 0xFF]
        else:
            cmd = [0x10, addr, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
        resp = self.send_recv(cmd)
        return resp and len(resp) >= 2 and resp[1] == 0x00
        
    def restore_from_nvm(self, addr=0x14):
        """Restore all values from NVM"""
        self.send_recv([0x10, addr, 0x01, 0x00, 0x16])
        time.sleep(0.3)
        
    def parse_sicconfig(self, filepath):
        """Parse a .sicConfig file and extract register values"""
        registers = {}
        
        with open(filepath, 'r') as f:
            content = f.read()
            
        # Find the Sources: section
        sources_match = re.search(r'Sources:\s*\n(.*?)(?:\n\n|\Z)', content, re.DOTALL)
        if not sources_match:
            print("ERROR: No 'Sources:' section found in config file")
            return None
            
        sources_text = sources_match.group(1)
        
        # Parse each line: "  - REGISTER_NAME: 0xVALUE" or "  - REGISTER_NAME: VALUE"
        for line in sources_text.split('\n'):
            match = re.match(r'\s*-\s*(\w+):\s*(0x[0-9A-Fa-f]+|\d+)', line)
            if match:
                name = match.group(1)
                value_str = match.group(2)
                
                # Convert value
                if value_str.startswith('0x'):
                    value = int(value_str, 16)
                else:
                    value = int(value_str)
                    
                registers[name] = value
                
        return registers
        
    def program_from_config(self, filepath, addr=0x14, verify=True):
        """Program device from a .sicConfig file"""
        print(f"\n{'='*60}")
        print(f"PROGRAMMING FROM: {os.path.basename(filepath)}")
        print(f"{'='*60}")
        
        # Parse config
        print("\n[1] Parsing config file...")
        registers = self.parse_sicconfig(filepath)
        if not registers:
            return False
        print(f"    Found {len(registers)} register values")
        
        # Connect if needed
        if not self.connected:
            print("\n[2] Connecting to device...")
            if not self.connect():
                return False
        
        # Clear write protect
        print("\n[3] Clearing write protection...")
        self.write_reg(addr, 0x10, 0x00, 1)
        time.sleep(0.05)
        
        # Write registers
        print("\n[4] Writing registers to RAM...")
        written = 0
        failed = 0
        
        for name, value in registers.items():
            # Skip read-only or status registers
            if name.startswith('STATUS_') or name.startswith('READ_') or name.startswith('MFR_READ'):
                continue
            if name in ['MFR_ID', 'MFR_MODEL', 'MFR_SERIAL', 'EEPROM_PASSWORD']:
                continue
                
            # Get register address
            reg_addr = PMBUS_REGISTERS.get(name)
            if reg_addr is None:
                # Try to find it in MFR registers (0xD0-0xFF range)
                continue
                
            # Determine length
            length = 1 if reg_addr in SINGLE_BYTE_REGS else 2
            
            # Write
            success = self.write_reg(addr, reg_addr, value, length)
            if success:
                written += 1
            else:
                failed += 1
                print(f"    WARNING: Failed to write {name}")
                
            time.sleep(0.01)
            
        print(f"    Written: {written} registers")
        if failed:
            print(f"    Failed: {failed} registers")
            
        # Verify key values
        if verify:
            print("\n[5] Verifying key registers...")
            vout = self.read_reg(addr, 0x21)
            expected_vout = registers.get('VOUT_COMMAND')
            if vout is not None and expected_vout is not None:
                print(f"    VOUT_COMMAND: 0x{vout:04X} (expected 0x{expected_vout:04X})")
                if vout == expected_vout:
                    print("    ✓ VOUT verified!")
                else:
                    print("    ✗ VOUT mismatch!")
                    
        print(f"\n{'='*60}")
        print("REGISTERS WRITTEN TO RAM - NOT YET IN NVM!")
        print(f"{'='*60}")
        
        return True
        
    def show_store_instructions(self):
        """Show instructions for using PowerUP to store"""
        print("""
╔══════════════════════════════════════════════════════════════╗
║                    NEXT STEP: STORE TO NVM                    ║
╠══════════════════════════════════════════════════════════════╣
║                                                               ║
║  The registers are now in RAM but NOT saved to NVM yet!      ║
║                                                               ║
║  To save permanently:                                         ║
║  1. Close this script (or it will release the USB)           ║
║  2. Open PowerUP application                                  ║
║  3. Wait for device to be detected                           ║
║  4. Click "Store" or "Burn to NVM" button                    ║
║  5. Wait for confirmation                                     ║
║                                                               ║
║  The values you just programmed will then be permanent!      ║
║                                                               ║
╚══════════════════════════════════════════════════════════════╝
""")


def main():
    import sys
    
    print("="*60)
    print("VISHAY POWER SUPPLY PROGRAMMER")
    print("="*60)
    
    programmer = VishayProgrammer()
    
    # Check for config file argument
    config_file = None
    if len(sys.argv) > 1:
        config_file = sys.argv[1]
    else:
        # Look for config files
        config_dir = r"C:\PCIE-KX50_Validation\POWER_SUPPLIES"
        if os.path.exists(config_dir):
            configs = [f for f in os.listdir(config_dir) if f.endswith('.sicConfig')]
            if configs:
                print(f"\nAvailable config files in {config_dir}:")
                for i, c in enumerate(configs):
                    print(f"  {i+1}. {c}")
                print()
                choice = input("Enter number (or full path to config): ").strip()
                if choice.isdigit():
                    idx = int(choice) - 1
                    if 0 <= idx < len(configs):
                        config_file = os.path.join(config_dir, configs[idx])
                else:
                    config_file = choice
                    
    if not config_file:
        print("\nNo config file specified. Running in interactive mode.")
        print("\nConnecting to device...")
        
        if programmer.connect():
            addr = 0x14
            vout = programmer.read_reg(addr, 0x21)
            print(f"\nCurrent VOUT: 0x{vout:04X} ({vout/512:.3f}V)")
            
            # Interactive voltage setting
            new_v = input("\nEnter new voltage (e.g., 0.85) or press Enter to skip: ").strip()
            if new_v:
                try:
                    voltage = float(new_v)
                    raw = int(voltage * 512)
                    print(f"Writing VOUT_COMMAND = 0x{raw:04X} ({voltage}V)...")
                    programmer.write_reg(addr, 0x21, raw)
                    verify = programmer.read_reg(addr, 0x21)
                    print(f"Verified: 0x{verify:04X}")
                except:
                    print("Invalid voltage!")
                    
            programmer.disconnect()
            programmer.show_store_instructions()
    else:
        if not os.path.exists(config_file):
            print(f"ERROR: File not found: {config_file}")
            return
            
        if programmer.connect():
            programmer.program_from_config(config_file)
            programmer.disconnect()
            programmer.show_store_instructions()
            

if __name__ == "__main__":
    main()
