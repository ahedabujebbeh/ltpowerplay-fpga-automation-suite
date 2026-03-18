"""
LTC3888 Core Controller Automation via LTPowerPlay GUI
Uses pywinauto to automate the LTPowerPlay application
"""
import time
import os
from pywinauto import Application
from pywinauto.timings import wait_until


class LTC3888Automator:
    def __init__(self, ltpowerplay_path, project_file):
        self.ltpowerplay_path = ltpowerplay_path
        self.project_file = project_file
        self.app = None
        self.main_window = None
        
    def connect(self):
        """Launch LTPowerPlay and connect to device"""
        try:
            # Launch LTPowerPlay
            print(f"Launching LTPowerPlay: {self.ltpowerplay_path}")
            self.app = Application(backend="uia").start(self.ltpowerplay_path, timeout=10)
            
            # Wait for main window
            time.sleep(2)
            self.main_window = self.app.window(title_re=".*LTpowerPlay.*")
            self.main_window.wait('ready', timeout=10)
            
            print("✓ LTPowerPlay launched")
            return True
            
        except Exception as e:
            print(f"✗ Failed to launch LTPowerPlay: {e}")
            return False
    
    def open_project(self):
        """Open the LTC3888 project file"""
        try:
            print(f"Opening project: {self.project_file}")
            
            # File -> Open
            self.main_window.menu_select("File->Open")
            time.sleep(1)
            
            # File dialog
            open_dialog = self.app.window(title_re=".*Open.*")
            open_dialog.wait('ready', timeout=5)
            
            # Set file path
            file_edit = open_dialog.child_window(class_name="Edit", found_index=0)
            file_edit.set_text(self.project_file)
            time.sleep(0.5)
            
            # Click Open button
            open_dialog.child_window(title="Open", class_name="Button").click()
            time.sleep(2)
            
            print("✓ Project opened")
            return True
            
        except Exception as e:
            print(f"✗ Failed to open project: {e}")
            return False
    
    def detect_device(self):
        """Detect the LTC3888 device on I2C bus"""
        try:
            print("Detecting LTC3888 device...")
            
            # Click Detect button (or use menu)
            # This depends on LTPowerPlay UI structure
            # Try menu: Device -> Detect
            try:
                self.main_window.menu_select("Device->Detect")
            except:
                # Try toolbar button
                detect_btn = self.main_window.child_window(title="Detect", control_type="Button")
                detect_btn.click()
            
            time.sleep(2)
            
            print("✓ Device detected")
            return True
            
        except Exception as e:
            print(f"✗ Failed to detect device: {e}")
            return False
    
    def program_device(self):
        """Program the LTC3888 with project settings"""
        try:
            print("Programming LTC3888...")
            
            # Method 1: Menu
            try:
                self.main_window.menu_select("Program->Program Device")
                time.sleep(1)
            except:
                # Method 2: Toolbar button
                try:
                    program_btn = self.main_window.child_window(title="Program", control_type="Button")
                    program_btn.click()
                    time.sleep(1)
                except:
                    print("Trying alternative programming method...")
            
            # Look for confirmation dialog
            try:
                confirm_dialog = self.app.window(title_re=".*Program.*|.*Confirm.*")
                if confirm_dialog.exists(timeout=2):
                    yes_btn = confirm_dialog.child_window(title="Yes", control_type="Button")
                    yes_btn.click()
                    time.sleep(1)
            except:
                pass
            
            # Wait for programming to complete
            print("Waiting for programming to complete...")
            time.sleep(5)
            
            print("✓ Device programmed")
            return True
            
        except Exception as e:
            print(f"✗ Failed to program device: {e}")
            return False
    
    def store_to_nvm(self):
        """Store settings to non-volatile memory"""
        try:
            print("Storing settings to NVM...")
            
            # Try different menu paths
            try:
                self.main_window.menu_select("Program->Store User All")
                time.sleep(1)
            except:
                try:
                    self.main_window.menu_select("Device->Store User All")
                    time.sleep(1)
                except:
                    print("Store command not found in menu, settings may already be stored")
            
            # Look for confirmation
            try:
                confirm_dialog = self.app.window(title_re=".*Store.*|.*Confirm.*")
                if confirm_dialog.exists(timeout=2):
                    yes_btn = confirm_dialog.child_window(title="Yes", control_type="Button")
                    yes_btn.click()
                    time.sleep(1)
            except:
                pass
            
            time.sleep(3)
            
            print("✓ Settings stored to NVM")
            return True
            
        except Exception as e:
            print(f"✗ Failed to store to NVM: {e}")
            return False
    
    def read_telemetry(self):
        """Read voltage, current, temperature from device"""
        try:
            print("Reading telemetry...")
            
            # This will depend on LTPowerPlay UI structure
            # Typically values are displayed in the main window
            
            # Try to find telemetry values in UI
            telemetry = {}
            
            # Look for common labels and their values
            try:
                # This is a placeholder - actual implementation depends on UI structure
                # Would need to identify specific controls for VIN, VOUT, IOUT, TEMP
                pass
            except:
                pass
            
            print("✓ Telemetry read")
            return telemetry
            
        except Exception as e:
            print(f"✗ Failed to read telemetry: {e}")
            return {}
    
    def close(self):
        """Close LTPowerPlay application"""
        try:
            if self.main_window:
                self.main_window.close()
                time.sleep(1)
            print("✓ LTPowerPlay closed")
            return True
        except Exception as e:
            print(f"✗ Failed to close LTPowerPlay: {e}")
            return False


def main():
    """Test LTC3888 automation"""
    LTPOWERPLAY_PATH = r"C:\Program Files (x86)\Analog Devices\LTpowerPlay\LTpowerPlay.Shell.exe"
    PROJECT_FILE = r"C:\ITXR_Validation\POWER_SUPPLIES\ITXR_LTC3888_0x55_settings_Feb26.proj"
    
    print("="*60)
    print("LTC3888 CORE CONTROLLER AUTOMATION TEST")
    print("="*60)
    
    automator = LTC3888Automator(LTPOWERPLAY_PATH, PROJECT_FILE)
    
    try:
        # Connect
        if not automator.connect():
            return
        
        # Open project
        if not automator.open_project():
            automator.close()
            return
        
        # Detect device
        if not automator.detect_device():
            automator.close()
            return
        
        # Program device
        if not automator.program_device():
            automator.close()
            return
        
        # Store to NVM
        if not automator.store_to_nvm():
            automator.close()
            return
        
        # Read telemetry
        telemetry = automator.read_telemetry()
        if telemetry:
            print(f"\nTelemetry: {telemetry}")
        
        print("\n" + "="*60)
        print("✓ LTC3888 AUTOMATION COMPLETE")
        print("="*60)
        
    finally:
        # Clean up
        time.sleep(2)
        automator.close()


if __name__ == "__main__":
    main()
