"""
Hybrid approach: Use our Python code for reading/writing to RAM,
but launch PowerUP to do the actual NVM STORE operation.

This script can:
1. Load a .sicConfig file and parse the register values
2. Connect to the device and write all registers
3. Launch PowerUP to do the STORE to NVM
4. Or: Use pyautogui to automate PowerUP clicking "Store"
"""
import subprocess
import time
import os
import sys

# Check if pyautogui is available for UI automation
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    print("Note: pyautogui not installed. Install with: pip install pyautogui")

POWERUP_EXE = r"C:\Users\aabujebbeh\AppData\Local\Programs\Vishay\PowerUP\PowerUP.exe"

def launch_powerup():
    """Launch PowerUP application"""
    print("Launching PowerUP...")
    subprocess.Popen([POWERUP_EXE], shell=True)
    time.sleep(5)  # Wait for it to start
    print("PowerUP launched. Please perform STORE manually or wait for automation.")

def close_powerup():
    """Close PowerUP"""
    os.system("taskkill /f /im PowerUP.exe 2>nul")
    time.sleep(2)

def automate_powerup_store():
    """
    Use pyautogui to automate PowerUP's STORE button.
    This requires knowing the exact screen position or using image recognition.
    """
    if not PYAUTOGUI_AVAILABLE:
        print("ERROR: pyautogui not available for UI automation")
        return False
    
    # Launch PowerUP
    launch_powerup()
    time.sleep(3)
    
    # Try to find and click the Store button
    # This would need to be calibrated for your screen
    # Option 1: Click at specific coordinates (need to measure)
    # Option 2: Use image recognition (need screenshot of button)
    
    print("Looking for Store button...")
    
    # Try image recognition if we have a screenshot of the button
    # store_button = pyautogui.locateOnScreen('store_button.png')
    # if store_button:
    #     pyautogui.click(store_button)
    
    # For now, just print instructions
    print("\nPowerUP is now open. Please:")
    print("1. Select the correct device/address")
    print("2. Click 'Store to NVM' or similar button")
    print("3. Wait for confirmation")
    print("4. Close PowerUP")
    
    return True

class HybridVishayProgrammer:
    """
    Hybrid programmer that uses Python for register access
    and PowerUP for NVM storage.
    """
    
    def __init__(self):
        self.connected = False
        self.dev = None
        
    def connect(self):
        """Connect to the Vishay Com Bridge"""
        import usb.core
        import usb.backend.libusb1
        
        LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
        backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
        self.dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
        
        if not self.dev:
            return False
            
        try:
            self.dev.set_configuration()
        except:
            pass
        self.dev.set_interface_altsetting(0, 2)
        self.connected = True
        return True
        
    def send_recv(self, data, timeout=1000):
        self.dev.write(0x02, bytes(data), timeout)
        try:
            return list(self.dev.read(0x81, 64, timeout))
        except:
            return []
    
    def read_reg(self, addr, reg, length=2):
        resp = self.send_recv([0x10, addr, 0x01, length, reg])
        if resp and len(resp) >= 2 + length and resp[1] == 0x00:
            if length == 1:
                return resp[2]
            elif length == 2:
                return resp[2] | (resp[3] << 8)
        return None
        
    def write_reg(self, addr, reg, value, length=2):
        if length == 1:
            cmd = [0x10, addr, 0x02, 0x00, reg, value & 0xFF]
        else:
            cmd = [0x10, addr, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
        return self.send_recv(cmd)
    
    def restore(self, addr=0x14):
        """Restore from NVM (this works!)"""
        self.send_recv([0x10, addr, 0x01, 0x00, 0x16])
        time.sleep(0.2)
    
    def disconnect(self):
        """Release the USB device"""
        if self.dev:
            try:
                import usb.util
                usb.util.dispose_resources(self.dev)
            except:
                pass
        self.dev = None
        self.connected = False
    
    def program_with_powerup(self, config_file=None, target_voltage=None):
        """
        Full programming flow:
        1. Write desired values to RAM via Python
        2. Disconnect from device
        3. Launch PowerUP for STORE to NVM
        4. User clicks Store in PowerUP
        5. Close PowerUP
        6. Reconnect and verify
        """
        print("="*60)
        print("HYBRID VISHAY PROGRAMMER")
        print("="*60)
        
        # Step 1: Connect and write values
        print("\n[1] Connecting to device...")
        if not self.connect():
            print("ERROR: Could not connect to device")
            return False
        
        addr = 0x14  # Default SiC450 address
        
        # Read current value
        current = self.read_reg(addr, 0x21)
        print(f"    Current VOUT: 0x{current:04X} ({current/512:.3f}V)")
        
        # Write new value
        if target_voltage:
            new_raw = int(target_voltage * 512)
            print(f"\n[2] Writing new voltage: {target_voltage}V (0x{new_raw:04X})...")
            self.write_reg(addr, 0x21, new_raw)
            verify = self.read_reg(addr, 0x21)
            print(f"    Verified: 0x{verify:04X}")
        
        # Step 2: Disconnect to allow PowerUP access
        print("\n[3] Disconnecting to allow PowerUP access...")
        self.disconnect()
        time.sleep(1)
        
        # Step 3: Launch PowerUP
        print("\n[4] Launching PowerUP for NVM STORE...")
        launch_powerup()
        
        print("\n" + "="*60)
        print("ACTION REQUIRED:")
        print("="*60)
        print("""
In PowerUP:
1. Wait for device to be detected
2. Navigate to the device at address 0x14
3. Click "Store to NVM" or "Burn" button
4. Wait for confirmation
5. Close PowerUP

Press Enter here when done...
""")
        input()
        
        # Step 4: Close PowerUP and verify
        print("\n[5] Closing PowerUP...")
        close_powerup()
        time.sleep(2)
        
        # Step 5: Reconnect and verify
        print("\n[6] Reconnecting and verifying...")
        if not self.connect():
            print("ERROR: Could not reconnect")
            return False
        
        # Restore from NVM and check
        self.restore(addr)
        final = self.read_reg(addr, 0x21)
        print(f"    Final VOUT (from NVM): 0x{final:04X} ({final/512:.3f}V)")
        
        if target_voltage:
            expected = int(target_voltage * 512)
            if final == expected:
                print("\n*** SUCCESS! NVM programmed correctly! ***")
                return True
            else:
                print(f"\nWARNING: Expected 0x{expected:04X}, got 0x{final:04X}")
                return False
        
        return True


if __name__ == "__main__":
    programmer = HybridVishayProgrammer()
    
    # Example: Program to 1.0V
    programmer.program_with_powerup(target_voltage=1.0)
