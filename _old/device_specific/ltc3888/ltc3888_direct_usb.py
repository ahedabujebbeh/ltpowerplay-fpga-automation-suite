"""
LTC3888 Direct USB Communication
Using captured protocol structure: [49 06 00 XX addr reg data...]
"""
import usb.core
import usb.util
import time


class LTC3888DirectUSB:
    """Direct USB communication to LTC3888 via FTDI adapter"""
    
    FTDI_VID = 0x0403
    FTDI_PID = 0x6001
    I2C_ADDR_WRITE = 0x55  # LTC3888 write address
    I2C_ADDR_READ = 0xAA   # LTC3888 read address (0x55 << 1 | 1)
    
    def __init__(self):
        self.dev = None
        self.ep_out = None
        self.ep_in = None
        
    def connect(self):
        """Find and connect to FTDI device"""
        print(f"Searching for FTDI adapter (VID:0x{self.FTDI_VID:04X}, PID:0x{self.FTDI_PID:04X})...")
        
        self.dev = usb.core.find(idVendor=self.FTDI_VID, idProduct=self.FTDI_PID)
        
        if self.dev is None:
            print("✗ FTDI adapter not found")
            return False
        
        print(f"✓ Found FTDI adapter: {self.dev}")
        
        # Detach kernel driver if necessary
        if self.dev.is_kernel_driver_active(0):
            try:
                self.dev.detach_kernel_driver(0)
                print("✓ Detached kernel driver")
            except Exception as e:
                print(f"Warning: Could not detach kernel driver: {e}")
        
        # Set configuration
        try:
            self.dev.set_configuration()
            print("✓ Configuration set")
        except Exception as e:
            print(f"Warning: Could not set configuration: {e}")
        
        # Get endpoints
        cfg = self.dev.get_active_configuration()
        intf = cfg[(0,0)]
        
        self.ep_out = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
        )
        
        self.ep_in = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN
        )
        
        if self.ep_out is None or self.ep_in is None:
            print("✗ Could not find endpoints")
            return False
        
        print(f"✓ OUT endpoint: 0x{self.ep_out.bEndpointAddress:02X}")
        print(f"✓ IN endpoint:  0x{self.ep_in.bEndpointAddress:02X}")
        
        return True
    
    def _build_command(self, i2c_addr, register, data=None):
        """
        Build USB command packet based on captured protocol
        Format: [49 06 00 XX addr reg data...]
        """
        cmd = [0x49, 0x06, 0x00]
        
        if data is None:
            # Read command
            cmd.append(0x00)  # Length placeholder
            cmd.append(i2c_addr)
            cmd.append(register)
        else:
            # Write command
            if isinstance(data, int):
                data = [data]
            cmd.append(len(data))  # Data length
            cmd.append(i2c_addr)
            cmd.append(register)
            cmd.extend(data)
        
        return bytes(cmd)
    
    def write_register(self, register, data):
        """Write data to register"""
        if isinstance(data, int):
            data = [data]
        
        cmd = self._build_command(self.I2C_ADDR_WRITE, register, data)
        
        try:
            self.ep_out.write(cmd, timeout=1000)
            time.sleep(0.01)  # Small delay
            return True
        except Exception as e:
            print(f"✗ Write failed: {e}")
            return False
    
    def read_register(self, register, num_bytes=2):
        """Read data from register"""
        # Send read command
        cmd = self._build_command(self.I2C_ADDR_READ, register)
        
        try:
            self.ep_out.write(cmd, timeout=1000)
            time.sleep(0.01)
            
            # Read response
            response = self.ep_in.read(num_bytes + 10, timeout=1000)  # Extra bytes for protocol overhead
            return list(response)
        except Exception as e:
            print(f"✗ Read failed: {e}")
            return None
    
    def load_project_settings(self, project_file):
        """
        Load settings from LTPowerPlay project file
        This would parse the .proj file and extract register writes
        """
        print(f"Loading project: {project_file}")
        # TODO: Parse .proj XML file to extract register settings
        print("Project parsing not yet implemented")
        return []
    
    def store_user_all(self, password=0x6D):
        """Send STORE_USER_ALL command (0x15) with password"""
        print(f"Sending STORE_USER_ALL (0x15) with password 0x{password:02X}...")
        return self.write_register(0x15, [password])
    
    def disconnect(self):
        """Release USB device"""
        if self.dev:
            usb.util.dispose_resources(self.dev)
            self.dev = None
            print("✓ Disconnected")


def main():
    """Test LTC3888 direct USB communication"""
    print("="*60)
    print("LTC3888 DIRECT USB COMMUNICATION TEST")
    print("="*60)
    
    ltc = LTC3888DirectUSB()
    
    if not ltc.connect():
        print("\n✗ Failed to connect to FTDI adapter")
        print("\nMake sure:")
        print("  1. FTDI adapter is connected")
        print("  2. LTC3888 is powered")
        print("  3. No other application is using the adapter")
        return
    
    print("\n" + "="*60)
    print("CONNECTED - Ready for testing")
    print("="*60)
    
    # Test: Read a register
    print("\nTest 1: Reading STATUS_WORD register (0x79)...")
    result = ltc.read_register(0x79, 2)
    if result:
        print(f"✓ Read result: {' '.join(f'{b:02X}' for b in result)}")
    
    # Test: STORE command
    print("\nTest 2: Sending STORE_USER_ALL...")
    if ltc.store_user_all():
        print("✓ STORE command sent")
    
    ltc.disconnect()
    
    print("\n" + "="*60)
    print("TEST COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()
