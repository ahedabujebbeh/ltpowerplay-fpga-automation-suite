"""
LTpowerPlay Command Line Interface Wrapper

Implements Option 1C from AN145: Fully Automated Programming with LTpowerPlay CLI.

This module wraps the LTpowerPlay.Shell.exe command line interface to provide
automated programming and verification of LTC PSM devices.

Usage:
    cli = LTpowerPlayCLI()
    if cli.is_installed():
        success, message = cli.program_and_verify("config.proj")
"""

import subprocess
import os
import json
import time
from pathlib import Path
from typing import Optional, Tuple, List, Dict
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ProgrammingResult(Enum):
    """Result codes for programming operations."""
    SUCCESS = "success"
    FAILED = "failed"
    NOT_INSTALLED = "not_installed"
    PROJECT_NOT_FOUND = "project_not_found"
    DEVICE_NOT_FOUND = "device_not_found"
    VERIFICATION_FAILED = "verification_failed"
    TIMEOUT = "timeout"
    UNKNOWN_ERROR = "unknown_error"
    # New error types for better diagnostics
    USB_NOT_CONNECTED = "usb_not_connected"
    BOARD_NOT_POWERED = "board_not_powered"
    COMMUNICATION_ERROR = "communication_error"
    NACK_ERROR = "nack_error"
    ADDRESS_MISMATCH = "address_mismatch"
    EEPROM_WRITE_PROTECTED = "eeprom_write_protected"


@dataclass
class ProgrammingStatus:
    """Status of a programming operation."""
    result: ProgrammingResult
    message: str
    details: Optional[str] = None
    duration_seconds: float = 0.0
    device_info: Optional[Dict] = None


class LTpowerPlayCLI:
    """
    Wrapper for LTpowerPlay.Shell.exe Command Line Interface.
    
    Implements AN145 Option 1C for automated programming of LTC PSM devices.
    
    Attributes:
        install_path: Path to LTpowerPlay installation directory
        executable_path: Full path to LTpowerPlay.Shell.exe
    """
    
    # Default installation paths to search
    DEFAULT_INSTALL_PATHS = [
        r"C:\Program Files (x86)\Linear Technology\LTpowerPlay",
        r"C:\Program Files\Linear Technology\LTpowerPlay",
        r"C:\Program Files (x86)\Analog Devices\LTpowerPlay",
        r"C:\Program Files\Analog Devices\LTpowerPlay",
    ]
    
    EXECUTABLE_NAME = "LTpowerPlay.Shell.exe"
    
    def __init__(self, install_path: Optional[str] = None):
        """
        Initialize the LTpowerPlay CLI wrapper.
        
        Args:
            install_path: Optional custom installation path. If not provided,
                         searches default locations.
        """
        self.install_path: Optional[Path] = None
        self.executable_path: Optional[Path] = None
        self._timeout = 120  # Default timeout in seconds
        
        if install_path:
            self._set_install_path(Path(install_path))
        else:
            self._find_installation()
    
    def _set_install_path(self, path: Path) -> bool:
        """Set and validate the installation path."""
        exe_path = path / self.EXECUTABLE_NAME
        if exe_path.exists():
            self.install_path = path
            self.executable_path = exe_path
            logger.info(f"LTpowerPlay found at: {self.install_path}")
            return True
        return False
    
    def _find_installation(self) -> bool:
        """Search for LTpowerPlay in default locations."""
        for path_str in self.DEFAULT_INSTALL_PATHS:
            path = Path(path_str)
            if self._set_install_path(path):
                return True
        
        logger.warning("LTpowerPlay not found in default locations")
        return False
    
    def is_installed(self) -> bool:
        """Check if LTpowerPlay is installed and accessible."""
        return self.executable_path is not None and self.executable_path.exists()
    
    def get_version(self) -> Optional[str]:
        """Get the installed LTpowerPlay version."""
        if not self.is_installed():
            return None
        
        try:
            result = subprocess.run(
                [str(self.executable_path), "-Version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            # Parse version from output
            for line in result.stdout.split('\n'):
                if 'version' in line.lower():
                    return line.strip()
            return result.stdout.strip() if result.stdout else None
        except Exception as e:
            logger.error(f"Failed to get version: {e}")
            return None
    
    def set_timeout(self, seconds: int):
        """Set the timeout for programming operations."""
        self._timeout = seconds
    
    def _parse_error_message(self, error_msg: str) -> Dict:
        """
        Parse error message from LTpowerPlay to identify specific issues.
        
        Returns dict with 'result' (ProgrammingResult) and 'message' (user-friendly string)
        """
        error_lower = error_msg.lower()
        
        # USB/DC1613A not connected
        usb_errors = [
            "no dongle", "dongle not found", "dc1613", "ftdi", 
            "usb device", "cannot open", "device not found",
            "failed to open", "no devices found", "unable to find"
        ]
        if any(err in error_lower for err in usb_errors):
            return {
                'result': ProgrammingResult.USB_NOT_CONNECTED,
                'message': "USB Programmer Not Connected!\n\n"
                          "Please check:\n"
                          "1. DC1613A/USB-SMBus adapter is plugged in\n"
                          "2. USB cable is securely connected\n"
                          "3. Try a different USB port\n"
                          "4. Reinstall FTDI D2XX driver if needed"
            }
        
        # Board not powered
        power_errors = [
            "no response", "timeout", "target not powered",
            "vcc not detected", "no vdd", "power supply",
            "communication timeout", "bus not responding"
        ]
        if any(err in error_lower for err in power_errors):
            return {
                'result': ProgrammingResult.BOARD_NOT_POWERED,
                'message': "Board Not Powered or Not Responding!\n\n"
                          "Please check:\n"
                          "1. Board power supply is ON\n"
                          "2. Power LED on the board is lit\n"
                          "3. VIN voltage is within operating range\n"
                          "4. I2C/SMBus wiring (SDA, SCL, GND)"
            }
        
        # NACK - device not responding at address
        nack_errors = ["nack", "no acknowledge", "no ack", "address not acknowledged"]
        if any(err in error_lower for err in nack_errors):
            return {
                'result': ProgrammingResult.NACK_ERROR,
                'message': "Device Not Responding (NACK)!\n\n"
                          "Please check:\n"
                          "1. Correct I2C address in project file\n"
                          "2. Device is present on the board\n"
                          "3. I2C pull-up resistors are installed\n"
                          "4. No address conflicts on the bus"
            }
        
        # Wrong device/address mismatch
        address_errors = ["address mismatch", "wrong device", "unexpected device", "device id"]
        if any(err in error_lower for err in address_errors):
            return {
                'result': ProgrammingResult.ADDRESS_MISMATCH,
                'message': "Device Address Mismatch!\n\n"
                          "The device at the configured address is different\n"
                          "than expected. Please verify:\n"
                          "1. Correct I2C address (0x55, 0x5C, etc.)\n"
                          "2. Project file matches the actual device"
            }
        
        # EEPROM write protected
        wp_errors = ["write protect", "write-protect", "wp pin", "read only", "protected"]
        if any(err in error_lower for err in wp_errors):
            return {
                'result': ProgrammingResult.EEPROM_WRITE_PROTECTED,
                'message': "EEPROM Write Protected!\n\n"
                          "The device EEPROM is write-protected.\n"
                          "Please check:\n"
                          "1. WP (Write Protect) pin should be LOW\n"
                          "2. Check board schematic for WP connection"
            }
        
        # Verification failed
        if "verification failed" in error_lower or "verify failed" in error_lower:
            return {
                'result': ProgrammingResult.VERIFICATION_FAILED,
                'message': "Verification Failed!\n\n"
                          "Programming completed but verification failed.\n"
                          "Please check:\n"
                          "1. Stable power during programming\n"
                          "2. No noise on I2C bus\n"
                          "3. Try programming again"
            }
        
        # Communication error
        comm_errors = ["communication", "i2c error", "smbus error", "bus error"]
        if any(err in error_lower for err in comm_errors):
            return {
                'result': ProgrammingResult.COMMUNICATION_ERROR,
                'message': "I2C/SMBus Communication Error!\n\n"
                          "Please check:\n"
                          "1. SDA and SCL connections\n"
                          "2. Pull-up resistors (typically 4.7k-10k)\n"
                          "3. Bus capacitance not too high\n"
                          "4. No shorts on the I2C bus"
            }
        
        # Generic failure
        return {
            'result': ProgrammingResult.FAILED,
            'message': "Programming Failed!\n\n"
                      "Check the output log for details."
        }
    
    def check_connection(self) -> ProgrammingStatus:
        """
        Check if DC1613A is connected by checking FTDI devices.
        Forces a fresh device enumeration each time.
        
        Returns:
            ProgrammingStatus indicating connection state
        """
        if not self.is_installed():
            return ProgrammingStatus(
                result=ProgrammingResult.NOT_INSTALLED,
                message="LTpowerPlay not installed"
            )
        
        # Check for FTDI/DC1613A using ftd2xx library
        try:
            import ftd2xx
            
            # Force fresh enumeration by closing any cached handles
            try:
                # This forces Windows to re-enumerate USB devices
                num_devices = ftd2xx.createDeviceInfoList()
            except:
                num_devices = 0
            
            if num_devices == 0:
                return ProgrammingStatus(
                    result=ProgrammingResult.USB_NOT_CONNECTED,
                    message="DC1613A USB adapter not detected.\nNo FTDI devices found."
                )
            
            # Check for DC1613A specifically and try to open it
            dc1613a_found = False
            device_info = ""
            device_serial = ""
            
            for i in range(num_devices):
                try:
                    info = ftd2xx.getDeviceInfoDetail(i)
                    desc = info.get('description', b'').decode('utf-8', errors='ignore')
                    serial = info.get('serial', b'').decode('utf-8', errors='ignore')
                    flags = info.get('flags', 0)
                    
                    device_info += f"Device {i}: {desc} (S/N: {serial})\n"
                    
                    # DC1613A typically has serial starting with "LT" 
                    if serial.startswith('LT') or 'linear' in desc.lower() or 'dc1613' in desc.lower():
                        dc1613a_found = True
                        device_serial = serial
                        
                        # Try to actually open the device to verify it's really there
                        try:
                            dev = ftd2xx.openEx(serial.encode(), ftd2xx.OPEN_BY_SERIAL_NUMBER)
                            dev.close()
                            # Device opened successfully - it's really connected
                        except Exception as open_err:
                            # Device couldn't be opened - might be in use or disconnected
                            if "device not found" in str(open_err).lower():
                                dc1613a_found = False
                except Exception as e:
                    logger.debug(f"Error getting device {i} info: {e}")
            
            if dc1613a_found:
                return ProgrammingStatus(
                    result=ProgrammingResult.SUCCESS,
                    message=f"DC1613A Connected (S/N: {device_serial})",
                    details=device_info.strip()
                )
            elif num_devices > 0:
                # FTDI devices found but not DC1613A
                return ProgrammingStatus(
                    result=ProgrammingResult.USB_NOT_CONNECTED,
                    message=f"FTDI device(s) found but DC1613A not detected.\n{num_devices} device(s) on USB.",
                    details=device_info.strip()
                )
            else:
                return ProgrammingStatus(
                    result=ProgrammingResult.USB_NOT_CONNECTED,
                    message="No FTDI devices detected.\nCheck USB connection.",
                    details=""
                )
                
        except ImportError:
            return ProgrammingStatus(
                result=ProgrammingResult.UNKNOWN_ERROR,
                message="ftd2xx package not installed.\nCannot check USB connection."
            )
                
        except Exception as e:
            logger.exception("Error checking connection")
            return ProgrammingStatus(
                result=ProgrammingResult.UNKNOWN_ERROR,
                message=f"Connection check error: {str(e)}"
            )

    def program_and_verify(self, project_file: str) -> ProgrammingStatus:
        """
        Program and verify a device using LTpowerPlay CLI.
        
        This is the primary method implementing AN145 Option 1C.
        
        Args:
            project_file: Path to the .proj file containing device configuration
            
        Returns:
            ProgrammingStatus with result and details
        """
        start_time = time.time()
        
        # Validate prerequisites
        if not self.is_installed():
            return ProgrammingStatus(
                result=ProgrammingResult.NOT_INSTALLED,
                message="LTpowerPlay is not installed",
                details=f"Please install from: https://www.analog.com/LTpowerPlay"
            )
        
        project_path = Path(project_file)
        if not project_path.exists():
            return ProgrammingStatus(
                result=ProgrammingResult.PROJECT_NOT_FOUND,
                message=f"Project file not found: {project_file}"
            )
        
        # Build command per AN145 Option 1C
        # LTpowerPlay.Shell.exe –Program –Verify –ProjectFile="path\to\file.proj"
        cmd = [
            str(self.executable_path),
            "-Program",
            "-Verify",
            f'-ProjectFile="{project_path.absolute()}"'
        ]
        
        logger.info(f"Executing: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                cwd=str(self.install_path)
            )
            
            duration = time.time() - start_time
            
            # Parse result
            if result.returncode == 0:
                # Check for success indicators in output
                output = result.stdout + result.stderr
                if "successfully" in output.lower() or result.returncode == 0:
                    return ProgrammingStatus(
                        result=ProgrammingResult.SUCCESS,
                        message="Successfully Programmed and Verified Device",
                        details=result.stdout,
                        duration_seconds=duration
                    )
            
            # Handle failure
            error_msg = result.stderr or result.stdout or "Unknown error"
            error_lower = error_msg.lower()
            
            # Parse specific error conditions
            parsed_error = self._parse_error_message(error_msg)
            
            return ProgrammingStatus(
                result=parsed_error['result'],
                message=parsed_error['message'],
                details=error_msg,
                duration_seconds=duration
            )
            
        except subprocess.TimeoutExpired:
            return ProgrammingStatus(
                result=ProgrammingResult.TIMEOUT,
                message=f"Operation timed out after {self._timeout} seconds",
                duration_seconds=self._timeout
            )
        except Exception as e:
            logger.exception("Unexpected error during programming")
            return ProgrammingStatus(
                result=ProgrammingResult.UNKNOWN_ERROR,
                message=f"Unexpected error: {str(e)}",
                duration_seconds=time.time() - start_time
            )
    
    def program_only(self, project_file: str) -> ProgrammingStatus:
        """
        Program a device without verification.
        
        Args:
            project_file: Path to the .proj file
            
        Returns:
            ProgrammingStatus with result
        """
        start_time = time.time()
        
        if not self.is_installed():
            return ProgrammingStatus(
                result=ProgrammingResult.NOT_INSTALLED,
                message="LTpowerPlay is not installed"
            )
        
        project_path = Path(project_file)
        if not project_path.exists():
            return ProgrammingStatus(
                result=ProgrammingResult.PROJECT_NOT_FOUND,
                message=f"Project file not found: {project_file}"
            )
        
        cmd = [
            str(self.executable_path),
            "-Program",
            f'-ProjectFile="{project_path.absolute()}"'
        ]
        
        logger.info(f"Executing: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                cwd=str(self.install_path)
            )
            
            duration = time.time() - start_time
            
            if result.returncode == 0:
                return ProgrammingStatus(
                    result=ProgrammingResult.SUCCESS,
                    message="Successfully Programmed Device (not verified)",
                    details=result.stdout,
                    duration_seconds=duration
                )
            
            return ProgrammingStatus(
                result=ProgrammingResult.FAILED,
                message="Programming failed",
                details=result.stderr or result.stdout,
                duration_seconds=duration
            )
            
        except subprocess.TimeoutExpired:
            return ProgrammingStatus(
                result=ProgrammingResult.TIMEOUT,
                message=f"Operation timed out after {self._timeout} seconds"
            )
        except Exception as e:
            return ProgrammingStatus(
                result=ProgrammingResult.UNKNOWN_ERROR,
                message=f"Unexpected error: {str(e)}"
            )
    
    def verify_only(self, project_file: str) -> ProgrammingStatus:
        """
        Verify device NVM contents against project file without programming.
        
        Useful for verifying pre-programmed parts or checking device state.
        
        Args:
            project_file: Path to the .proj file to verify against
            
        Returns:
            ProgrammingStatus with verification result
        """
        start_time = time.time()
        
        if not self.is_installed():
            return ProgrammingStatus(
                result=ProgrammingResult.NOT_INSTALLED,
                message="LTpowerPlay is not installed"
            )
        
        project_path = Path(project_file)
        if not project_path.exists():
            return ProgrammingStatus(
                result=ProgrammingResult.PROJECT_NOT_FOUND,
                message=f"Project file not found: {project_file}"
            )
        
        cmd = [
            str(self.executable_path),
            "-Verify",
            f'-ProjectFile="{project_path.absolute()}"'
        ]
        
        logger.info(f"Executing: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                cwd=str(self.install_path)
            )
            
            duration = time.time() - start_time
            
            if result.returncode == 0:
                return ProgrammingStatus(
                    result=ProgrammingResult.SUCCESS,
                    message="Successfully Verified Device",
                    details=result.stdout,
                    duration_seconds=duration
                )
            
            return ProgrammingStatus(
                result=ProgrammingResult.VERIFICATION_FAILED,
                message="Verification failed - device does not match project",
                details=result.stderr or result.stdout,
                duration_seconds=duration
            )
            
        except subprocess.TimeoutExpired:
            return ProgrammingStatus(
                result=ProgrammingResult.TIMEOUT,
                message=f"Verification timed out after {self._timeout} seconds"
            )
        except Exception as e:
            return ProgrammingStatus(
                result=ProgrammingResult.UNKNOWN_ERROR,
                message=f"Unexpected error: {str(e)}"
            )
    
    def get_installation_info(self) -> Dict:
        """Get information about the LTpowerPlay installation."""
        return {
            "installed": self.is_installed(),
            "install_path": str(self.install_path) if self.install_path else None,
            "executable_path": str(self.executable_path) if self.executable_path else None,
            "version": self.get_version(),
            "download_url": "https://www.analog.com/LTpowerPlay"
        }


def check_ltpowerplay() -> Tuple[bool, str]:
    """
    Quick check if LTpowerPlay is available.
    
    Returns:
        Tuple of (is_installed, message)
    """
    cli = LTpowerPlayCLI()
    if cli.is_installed():
        version = cli.get_version() or "unknown"
        return True, f"LTpowerPlay found at {cli.install_path} (version: {version})"
    return False, "LTpowerPlay not found. Please install from https://www.analog.com/LTpowerPlay"


if __name__ == "__main__":
    # Quick test
    logging.basicConfig(level=logging.INFO)
    
    installed, msg = check_ltpowerplay()
    print(msg)
    
    if installed:
        cli = LTpowerPlayCLI()
        print(f"Installation info: {cli.get_installation_info()}")
