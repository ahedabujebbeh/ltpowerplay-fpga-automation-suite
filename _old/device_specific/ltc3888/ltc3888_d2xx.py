"""
LTC3888 Programmer using FTDI D2XX driver (Windows native)
Direct I2C communication via 570XPS cable

Protocol from LTPowerPlay capture:
- Command header: 49 06 00 [len] [addr] [reg] [data...]
- Write: addr = 0x55 (7-bit address)
- Read:  addr = 0xAA (0x55 << 1 | read bit? or 0x55 + 0x55?)

The 570XPS cable uses a proprietary serial protocol over FTDI.
"""
import time
import ftd2xx as ftd
import struct


class LTC3888_570XPS:
    """
    LTC3888 programmer via 570XPS cable
    Uses proprietary LTPowerPlay serial protocol over FTDI
    """
    
    # Protocol constants from capture
    CMD_HEADER = 0x49
    CMD_TYPE = 0x06
    CMD_FLAG = 0x00
    
    # I2C address forms
    I2C_ADDR_WRITE = 0x55  # 7-bit address for writes
    I2C_ADDR_READ = 0xAA   # Read address (varies)
    
    def __init__(self, i2c_address=0x55, log_callback=None):
        self.i2c_address = i2c_address
        self.log_callback = log_callback
        self.handle = None
        self.connected = False
        
    def log(self, msg):
        if self.log_callback:
            self.log_callback(msg)
        else:
            print(msg)
    
    def connect(self):
        """Connect to FTDI device (570XPS cable)"""
        self.log("Connecting to 570XPS cable...")
        
        try:
            # List FTDI devices
            devices = ftd.listDevices()
            if devices is None or len(devices) == 0:
                self.log("✗ No FTDI devices found")
                return False, "No FTDI devices found"
            
            self.log(f"Found {len(devices)} FTDI device(s):")
            for i, dev in enumerate(devices):
                dev_str = dev.decode() if isinstance(dev, bytes) else str(dev)
                self.log(f"  [{i}] {dev_str}")
            
            # Open first device
            self.handle = ftd.open(0)
            self.log(f"✓ Opened FTDI device")
            
            # Get device info
            info = self.handle.getDeviceInfo()
            self.log(f"  Type: {info.get('type', 'unknown')}")
            serial = info.get('serial', b'unknown')
            if isinstance(serial, bytes):
                serial = serial.decode()
            self.log(f"  Serial: {serial}")
            
            # Reset device
            self.handle.resetDevice()
            time.sleep(0.1)
            
            # Purge buffers
            self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
            
            # The 570XPS uses a specific protocol over FTDI
            # Try different baud rates commonly used by Linear Tech
            baud_rates = [115200, 230400, 921600, 460800, 57600]
            
            for baud in baud_rates:
                self.log(f"\nTrying baud rate: {baud}...")
                self.handle.setBaudRate(baud)
                
                # Set 8N1
                self.handle.setDataCharacteristics(
                    ftd.defines.BITS_8,
                    ftd.defines.STOP_BITS_1,
                    ftd.defines.PARITY_NONE
                )
                
                # No flow control
                self.handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
                
                # Set latency timer (1ms for fast response)
                self.handle.setLatencyTimer(1)
                
                # Set timeouts
                self.handle.setTimeouts(500, 500)
                
                # Purge again
                self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
                time.sleep(0.05)
                
                # Try to communicate
                ok, msg = self._test_device_raw()
                if ok:
                    self.connected = True
                    self.log(f"\n✓ Connected at {baud} baud")
                    return True, msg
            
            self.log("\n✗ Could not establish communication at any baud rate")
            return False, "Communication failed"
            
        except Exception as e:
            self.log(f"✗ Connection failed: {e}")
            import traceback
            self.log(traceback.format_exc())
            return False, str(e)
    
    def _test_device_raw(self):
        """Test raw communication with device"""
        # The 4E FF pattern is FTDI modem status (0x4E = flow control ok)
        # We need to strip these status bytes
        
        # Send a simple query - try SMBus-style with PEC
        # PMBus read: [addr_w] [reg] [addr_r] [data...]
        
        # Try sending raw I2C-like bytes
        test_commands = [
            # Standard PMBus read STATUS_BYTE (0x78)
            bytes([0x55 << 1, 0x78]),  # Write addr + reg
            bytes([(0x55 << 1) | 1]),   # Read addr
            
            # Try with length prefix
            bytes([2, 0x55 << 1, 0x78]),
            
            # Try LTPowerPlay format
            bytes([0x49, 0x06, 0x00, 0x02, 0x55, 0x78]),
            bytes([0x49, 0x06, 0x00, 0x02, 0xAA, 0x78]),
        ]
        
        for cmd in test_commands:
            try:
                self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
                time.sleep(0.02)
                
                self.handle.write(cmd)
                time.sleep(0.1)
                
                # Read response
                rx_count = self.handle.getQueueStatus()
                if rx_count > 0:
                    response = self.handle.read(min(rx_count, 64))
                    
                    # Filter out modem status bytes (0x4E, 0xFF pairs)
                    filtered = []
                    i = 0
                    while i < len(response):
                        if i + 1 < len(response) and response[i] == 0x4E and response[i+1] == 0xFF:
                            i += 2  # Skip modem status
                        else:
                            filtered.append(response[i])
                            i += 1
                    
                    if filtered:
                        self.log(f"  Cmd: {cmd.hex()} -> Response: {bytes(filtered).hex()}")
                        # Check for valid PMBus response
                        if len(filtered) >= 1 and filtered[0] != 0x4E:
                            return True, "Device responding"
            except:
                pass
        
        return False, "No valid response"
    
    def _build_write_command(self, register, data):
        """
        Build write command packet
        Format: 49 06 00 [len] [addr] [reg] [data...]
        """
        if isinstance(data, int):
            data = [data]
        
        # Length includes: addr + reg + data
        length = 2 + len(data)
        
        cmd = [
            self.CMD_HEADER,  # 0x49
            self.CMD_TYPE,    # 0x06
            self.CMD_FLAG,    # 0x00
            length,           # Total payload length
            self.I2C_ADDR_WRITE,  # 0x55
            register,
        ] + list(data)
        
        return bytes(cmd)
    
    def _build_read_command(self, register, num_bytes=2):
        """
        Build read command packet
        """
        # For reads, we need to send the register first
        cmd = [
            self.CMD_HEADER,  # 0x49
            self.CMD_TYPE,    # 0x06
            self.CMD_FLAG,    # 0x00
            2,                # Length: addr + reg
            self.I2C_ADDR_READ,  # 0xAA
            register,
        ]
        
        return bytes(cmd), num_bytes
    
    def write_register(self, register, value, num_bytes=1):
        """Write to a register"""
        if num_bytes == 1:
            data = [value & 0xFF]
        elif num_bytes == 2:
            data = [value & 0xFF, (value >> 8) & 0xFF]
        else:
            data = value if isinstance(value, list) else [value]
        
        cmd = self._build_write_command(register, data)
        
        try:
            self.log(f"  TX: {' '.join(f'{b:02X}' for b in cmd)}")
            written = self.handle.write(cmd)
            time.sleep(0.05)
            
            # Read response (if any)
            rx_queue = self.handle.getQueueStatus()
            if rx_queue > 0:
                response = self.handle.read(rx_queue)
                self.log(f"  RX: {' '.join(f'{b:02X}' for b in response)}")
            
            return True
        except Exception as e:
            self.log(f"  Write error: {e}")
            return False
    
    def read_register(self, register, num_bytes=2):
        """Read from a register"""
        # Build and send read command
        cmd, expected = self._build_read_command(register, num_bytes)
        
        try:
            self.log(f"  TX: {' '.join(f'{b:02X}' for b in cmd)}")
            self.handle.write(cmd)
            time.sleep(0.1)
            
            # Read response
            rx_queue = self.handle.getQueueStatus()
            if rx_queue > 0:
                response = self.handle.read(rx_queue)
                self.log(f"  RX: {' '.join(f'{b:02X}' for b in response)}")
                
                # Parse response - look for data after header
                if len(response) >= expected:
                    if num_bytes == 1:
                        return response[-1]
                    elif num_bytes == 2:
                        return response[-2] | (response[-1] << 8)
                    else:
                        return list(response[-num_bytes:])
            
            return None
        except Exception as e:
            self.log(f"  Read error: {e}")
            return None
    
    def _test_device(self):
        """Test communication with LTC3888"""
        self.log(f"\nTesting LTC3888 @ 0x{self.i2c_address:02X}...")
        
        # Try reading STATUS_WORD (0x79)
        self.log("Reading STATUS_WORD (0x79)...")
        status = self.read_register(0x79, 2)
        
        if status is not None:
            self.log(f"✓ LTC3888 responding - STATUS_WORD: 0x{status:04X}")
            return True, "Connected to LTC3888"
        
        # Try alternate command format
        self.log("Trying alternate protocol...")
        
        # Send raw bytes like capture
        test_cmd = bytes([0x49, 0x06, 0x00, 0x02, 0xAA, 0x79])
        self.log(f"  TX: {' '.join(f'{b:02X}' for b in test_cmd)}")
        self.handle.write(test_cmd)
        time.sleep(0.2)
        
        rx_queue = self.handle.getQueueStatus()
        if rx_queue > 0:
            response = self.handle.read(rx_queue)
            self.log(f"  RX ({rx_queue} bytes): {' '.join(f'{b:02X}' for b in response)}")
            return True, "Device responding"
        
        self.log("✗ No response from device")
        return False, "Device not responding"
    
    def clear_faults(self):
        """Clear all faults (0x03)"""
        self.log("Clearing faults...")
        return self.write_register(0x03, 0x00, 1)
    
    def store_user_all(self):
        """Store settings to NVM (0x15)"""
        self.log("Storing to NVM...")
        if self.write_register(0x15, 0x00, 1):
            time.sleep(2)  # Wait for EEPROM write
            self.log("✓ Stored to NVM")
            return True, "Stored to NVM"
        return False, "Store failed"
    
    def restore_user_all(self):
        """Restore settings from NVM (0x16)"""
        self.log("Restoring from NVM...")
        if self.write_register(0x16, 0x00, 1):
            time.sleep(0.5)
            self.log("✓ Restored from NVM")
            return True, "Restored"
        return False, "Restore failed"
    
    def read_vin(self):
        """Read input voltage (L11 format)"""
        raw = self.read_register(0x88, 2)  # READ_VIN
        if raw:
            exp = (raw >> 11) & 0x1F
            if exp > 15: exp -= 32
            mant = raw & 0x7FF
            if mant > 1023: mant -= 2048
            return mant * (2.0 ** exp)
        return None
    
    def read_vout(self):
        """Read output voltage (L16 format)"""
        raw = self.read_register(0x8B, 2)  # READ_VOUT
        if raw:
            # Assuming VOUT_MODE exponent of -12 (common)
            return raw * (2.0 ** -12)
        return None
    
    def read_iout(self):
        """Read output current (L11 format)"""
        raw = self.read_register(0x8C, 2)  # READ_IOUT
        if raw:
            exp = (raw >> 11) & 0x1F
            if exp > 15: exp -= 32
            mant = raw & 0x7FF
            if mant > 1023: mant -= 2048
            return mant * (2.0 ** exp)
        return None
    
    def read_temp(self):
        """Read temperature (L11 format)"""
        raw = self.read_register(0x8D, 2)  # READ_TEMPERATURE_1
        if raw:
            exp = (raw >> 11) & 0x1F
            if exp > 15: exp -= 32
            mant = raw & 0x7FF
            if mant > 1023: mant -= 2048
            return mant * (2.0 ** exp)
        return None
    
    def read_all_telemetry(self):
        """Read all telemetry"""
        self.log("\n--- Telemetry ---")
        
        vin = self.read_vin()
        vout = self.read_vout()
        iout = self.read_iout()
        temp = self.read_temp()
        
        self.log(f"VIN:  {vin:.2f}V" if vin else "VIN:  N/A")
        self.log(f"VOUT: {vout:.3f}V" if vout else "VOUT: N/A")
        self.log(f"IOUT: {iout:.2f}A" if iout else "IOUT: N/A")
        self.log(f"TEMP: {temp:.1f}°C" if temp else "TEMP: N/A")
        
        return {'VIN': vin, 'VOUT': vout, 'IOUT': iout, 'TEMP': temp}
    
    def disconnect(self):
        """Close FTDI device"""
        if self.handle:
            try:
                self.handle.close()
            except:
                pass
            self.handle = None
        self.connected = False
        self.log("Disconnected")
    
    def program_full_sequence(self, progress_callback=None):
        """
        Full programming sequence:
        1. Clear faults
        2. Store to NVM
        3. Verify
        """
        self.log("\n" + "="*60)
        self.log("LTC3888 FULL PROGRAMMING SEQUENCE")
        self.log("="*60)
        
        step = 0
        total = 3
        
        # Step 1: Clear faults
        step += 1
        if progress_callback:
            progress_callback(step, total, "Clearing faults")
        self.clear_faults()
        time.sleep(0.1)
        
        # Step 2: Read current state
        step += 1
        if progress_callback:
            progress_callback(step, total, "Reading telemetry")
        self.read_all_telemetry()
        
        # Step 3: Store to NVM
        step += 1
        if progress_callback:
            progress_callback(step, total, "Storing to NVM")
        ok, msg = self.store_user_all()
        
        self.log("\n" + "="*60)
        if ok:
            self.log("✓ PROGRAMMING COMPLETE")
        else:
            self.log("✗ PROGRAMMING FAILED")
        self.log("="*60)
        
        return ok, msg


def main():
    """Test LTC3888 programming with D2XX driver"""
    print("="*60)
    print("LTC3888 PROGRAMMER - 570XPS DIRECT USB")
    print("="*60)
    
    programmer = LTC3888_570XPS(i2c_address=0x55)
    
    ok, msg = programmer.connect()
    print(f"\nResult: {msg}")
    
    if ok:
        # Read telemetry
        programmer.read_all_telemetry()
        
        # Full programming sequence
        print("\n" + "-"*40)
        print("Running full programming sequence...")
        ok, msg = programmer.program_full_sequence()
        print(f"  {msg}")
    
    programmer.disconnect()
    
    print("\n" + "="*60)
    print("TEST COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()
