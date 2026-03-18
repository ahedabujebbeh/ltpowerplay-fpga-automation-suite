"""
Prerequisites Checker for LTpowerPlay Automation.

Verifies all required components are installed:
- LTpowerPlay software
- FTDI D2XX driver
- DC1613A connection
- Python dependencies
"""

import os
import sys
import ctypes
import subprocess
import webbrowser
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, List, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class PrerequisiteStatus(Enum):
    """Status of a prerequisite check."""
    OK = "ok"
    MISSING = "missing"
    ERROR = "error"
    WARNING = "warning"


@dataclass
class CheckResult:
    """Result of a prerequisite check."""
    name: str
    status: PrerequisiteStatus
    message: str
    help_url: Optional[str] = None
    install_command: Optional[str] = None


class PrerequisitesChecker:
    """
    Checks all prerequisites for LTpowerPlay automation.
    """
    
    # URLs for downloads
    LTPOWERPLAY_URL = "https://www.analog.com/en/resources/evaluation-hardware-and-software/software/ltpowerplay.html"
    FTDI_DRIVER_URL = "https://ftdichip.com/drivers/d2xx-drivers/"
    
    # LTpowerPlay paths to check
    LTPOWERPLAY_PATHS = [
        r"C:\Program Files (x86)\Linear Technology\LTpowerPlay",
        r"C:\Program Files\Linear Technology\LTpowerPlay",
        r"C:\Program Files (x86)\Analog Devices\LTpowerPlay",
        r"C:\Program Files\Analog Devices\LTpowerPlay",
    ]
    
    def __init__(self):
        self.results: List[CheckResult] = []
    
    def check_all(self) -> List[CheckResult]:
        """
        Run all prerequisite checks.
        
        Returns:
            List of CheckResult objects
        """
        self.results = []
        
        # Core checks
        self.results.append(self._check_python())
        self.results.append(self._check_ltpowerplay())
        self.results.append(self._check_ftdi_driver())
        self.results.append(self._check_ftd2xx_python())
        self.results.append(self._check_dc1613a())
        
        return self.results
    
    def _check_python(self) -> CheckResult:
        """Check Python version."""
        version = sys.version_info
        if version.major >= 3 and version.minor >= 8:
            return CheckResult(
                name="Python",
                status=PrerequisiteStatus.OK,
                message=f"Python {version.major}.{version.minor}.{version.micro}"
            )
        else:
            return CheckResult(
                name="Python",
                status=PrerequisiteStatus.WARNING,
                message=f"Python {version.major}.{version.minor} (3.8+ recommended)",
                help_url="https://www.python.org/downloads/"
            )
    
    def _check_ltpowerplay(self) -> CheckResult:
        """Check if LTpowerPlay is installed."""
        for path_str in self.LTPOWERPLAY_PATHS:
            path = Path(path_str)
            exe_path = path / "LTpowerPlay.Shell.exe"
            if exe_path.exists():
                # Try to get version
                try:
                    result = subprocess.run(
                        [str(exe_path), "-Version"],
                        capture_output=True,
                        text=True,
                        timeout=10
                    )
                    version = result.stdout.strip() if result.stdout else "installed"
                except:
                    version = "installed"
                
                return CheckResult(
                    name="LTpowerPlay",
                    status=PrerequisiteStatus.OK,
                    message=f"Found at {path}"
                )
        
        return CheckResult(
            name="LTpowerPlay",
            status=PrerequisiteStatus.MISSING,
            message="LTpowerPlay not found",
            help_url=self.LTPOWERPLAY_URL
        )
    
    def _check_ftdi_driver(self) -> CheckResult:
        """Check if FTDI D2XX driver is installed."""
        # Note: LTpowerPlay bundles its own 32-bit ftd2xx.dll, so this is not critical
        # The 64-bit DLL is only needed for Python ftd2xx package
        system32 = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
        syswow64 = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'SysWOW64'
        
        dll_locations = [
            system32 / 'ftd2xx.dll',
            system32 / 'ftd2xx64.dll',
            syswow64 / 'ftd2xx.dll',
        ]
        
        for dll_path in dll_locations:
            if dll_path.exists():
                return CheckResult(
                    name="FTDI D2XX Driver",
                    status=PrerequisiteStatus.OK,
                    message=f"Driver found: {dll_path}"
                )
        
        # Check if LTpowerPlay has bundled DLL (this is sufficient)
        ltpp_paths = [
            Path(r"C:\Program Files (x86)\Analog Devices\LTpowerPlay\ftd2xx.dll"),
            Path(r"C:\Program Files (x86)\Linear Technology\LTpowerPlay\ftd2xx.dll"),
        ]
        
        for ltpp_dll in ltpp_paths:
            if ltpp_dll.exists():
                return CheckResult(
                    name="FTDI D2XX Driver",
                    status=PrerequisiteStatus.OK,
                    message=f"Using LTpowerPlay bundled driver (OK for programming)"
                )
        
        return CheckResult(
            name="FTDI D2XX Driver",
            status=PrerequisiteStatus.WARNING,
            message="System driver not installed (optional - LTpowerPlay may have its own)",
            help_url=self.FTDI_DRIVER_URL
        )
    
    def _check_ftd2xx_python(self) -> CheckResult:
        """Check if ftd2xx Python package is installed."""
        try:
            import ftd2xx
            return CheckResult(
                name="ftd2xx Python Package",
                status=PrerequisiteStatus.OK,
                message=f"Package installed"
            )
        except ImportError:
            return CheckResult(
                name="ftd2xx Python Package",
                status=PrerequisiteStatus.MISSING,
                message="ftd2xx package not installed",
                install_command="pip install ftd2xx"
            )
        except (OSError, FileNotFoundError) as e:
            # Package installed but D2XX driver DLL is missing
            return CheckResult(
                name="ftd2xx Python Package",
                status=PrerequisiteStatus.WARNING,
                message="Package installed but D2XX driver DLL missing",
                help_url=self.FTDI_DRIVER_URL
            )
    
    def _check_dc1613a(self) -> CheckResult:
        """Check if DC1613A is connected."""
        try:
            import ftd2xx
            devices = ftd2xx.listDevices()
            
            if devices is None or len(devices) == 0:
                return CheckResult(
                    name="DC1613A Connection",
                    status=PrerequisiteStatus.MISSING,
                    message="No FTDI devices found. Connect DC1613A.",
                    help_url="https://www.analog.com/DC1613A"
                )
            
            # Look for DC1613A
            for i, desc in enumerate(devices):
                if desc and b'DC1613' in desc:
                    return CheckResult(
                        name="DC1613A Connection",
                        status=PrerequisiteStatus.OK,
                        message=f"DC1613A found: {desc.decode()}"
                    )
            
            # FTDI device found but not clearly DC1613A
            return CheckResult(
                name="DC1613A Connection",
                status=PrerequisiteStatus.WARNING,
                message=f"FTDI device found ({devices[0]}), may be DC1613A"
            )
            
        except ImportError:
            return CheckResult(
                name="DC1613A Connection",
                status=PrerequisiteStatus.ERROR,
                message="Cannot check - ftd2xx package not installed",
                install_command="pip install ftd2xx"
            )
        except (OSError, FileNotFoundError):
            return CheckResult(
                name="DC1613A Connection",
                status=PrerequisiteStatus.WARNING,
                message="Cannot check - FTDI D2XX driver not installed",
                help_url=self.FTDI_DRIVER_URL
            )
        except Exception as e:
            return CheckResult(
                name="DC1613A Connection",
                status=PrerequisiteStatus.ERROR,
                message=f"Error checking device: {e}"
            )
    
    def get_summary(self) -> Tuple[bool, str]:
        """
        Get a summary of all checks.
        
        Returns:
            Tuple of (all_ok, summary_message)
        """
        if not self.results:
            self.check_all()
        
        ok_count = sum(1 for r in self.results if r.status == PrerequisiteStatus.OK)
        warning_count = sum(1 for r in self.results if r.status == PrerequisiteStatus.WARNING)
        missing_count = sum(1 for r in self.results if r.status == PrerequisiteStatus.MISSING)
        error_count = sum(1 for r in self.results if r.status == PrerequisiteStatus.ERROR)
        
        all_ok = missing_count == 0 and error_count == 0
        
        lines = [
            f"Prerequisites Check Summary:",
            f"  ✓ OK: {ok_count}",
            f"  ⚠ Warnings: {warning_count}",
            f"  ✗ Missing: {missing_count}",
            f"  ✗ Errors: {error_count}",
            ""
        ]
        
        # Add details for non-OK items
        for r in self.results:
            if r.status != PrerequisiteStatus.OK:
                lines.append(f"  [{r.status.value.upper()}] {r.name}: {r.message}")
                if r.help_url:
                    lines.append(f"       Download: {r.help_url}")
                if r.install_command:
                    lines.append(f"       Install: {r.install_command}")
        
        return all_ok, '\n'.join(lines)
    
    def print_report(self):
        """Print a formatted report to console."""
        if not self.results:
            self.check_all()
        
        print("\n" + "=" * 60)
        print("LTpowerPlay Automation - Prerequisites Check")
        print("=" * 60 + "\n")
        
        status_symbols = {
            PrerequisiteStatus.OK: "✓",
            PrerequisiteStatus.WARNING: "⚠",
            PrerequisiteStatus.MISSING: "✗",
            PrerequisiteStatus.ERROR: "✗",
        }
        
        for result in self.results:
            symbol = status_symbols[result.status]
            print(f"  {symbol} {result.name}: {result.message}")
            if result.status != PrerequisiteStatus.OK:
                if result.help_url:
                    print(f"      → Download: {result.help_url}")
                if result.install_command:
                    print(f"      → Run: {result.install_command}")
        
        print("\n" + "-" * 60)
        all_ok, summary = self.get_summary()
        if all_ok:
            print("All prerequisites satisfied! Ready to program devices.")
        else:
            print("Some prerequisites are missing. Please install before continuing.")
        print("=" * 60 + "\n")
    
    @staticmethod
    def open_download_page(url: str):
        """Open a download page in the default browser."""
        webbrowser.open(url)


def check_all_prerequisites() -> Tuple[bool, List[CheckResult]]:
    """
    Quick function to check all prerequisites.
    
    Returns:
        Tuple of (all_ok, list of CheckResult)
    """
    checker = PrerequisitesChecker()
    results = checker.check_all()
    all_ok, _ = checker.get_summary()
    return all_ok, results


def ensure_prerequisites(auto_install_pip: bool = True) -> bool:
    """
    Ensure all prerequisites are met, optionally installing pip packages.
    
    Args:
        auto_install_pip: If True, automatically install missing pip packages
        
    Returns:
        True if all prerequisites are now met
    """
    checker = PrerequisitesChecker()
    results = checker.check_all()
    
    # Try to auto-install pip packages
    if auto_install_pip:
        for result in results:
            if result.status == PrerequisiteStatus.MISSING and result.install_command:
                print(f"Installing: {result.install_command}")
                try:
                    subprocess.run(result.install_command.split(), check=True)
                except subprocess.CalledProcessError as e:
                    print(f"Failed to install: {e}")
    
    # Re-check
    results = checker.check_all()
    all_ok, _ = checker.get_summary()
    
    return all_ok


if __name__ == "__main__":
    checker = PrerequisitesChecker()
    checker.check_all()
    checker.print_report()
