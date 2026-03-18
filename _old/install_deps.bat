@echo off
setlocal EnableDelayedExpansion
title FPGA Automation - Dependency Installer
color 0A

echo.
echo ======================================================================
echo   FPGA AUTOMATION PROJECT - FULL DEPENDENCY INSTALLER
echo ======================================================================
echo.

:: -----------------------------------------------------------------------
:: 1. CHECK PYTHON
:: -----------------------------------------------------------------------
echo [1/6] Checking Python installation...
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo.
    echo   ERROR: Python is not installed or not in PATH.
    echo.
    echo   Download Python 3.8+ from: https://www.python.org/downloads/
    echo   IMPORTANT: Check "Add Python to PATH" during install.
    echo.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo   Found: %PY_VER%

:: Check Python version is 3.8+
python -c "import sys; exit(0 if sys.version_info >= (3, 8) else 1)" 2>nul
if %ERRORLEVEL% neq 0 (
    echo   WARNING: Python 3.8 or higher is recommended. You have %PY_VER%.
    echo.
)

:: -----------------------------------------------------------------------
:: 2. UPGRADE PIP
:: -----------------------------------------------------------------------
echo.
echo [2/6] Upgrading pip...
python -m pip install --upgrade pip --quiet
if %ERRORLEVEL% neq 0 (
    echo   WARNING: pip upgrade failed. Continuing anyway...
)
echo   pip is up to date.

:: -----------------------------------------------------------------------
:: 3. INSTALL CORE DEPENDENCIES (required for main GUI)
:: -----------------------------------------------------------------------
echo.
echo [3/6] Installing CORE dependencies (required for main GUI)...
echo   - pyserial    (serial port communication with DC1613A)
echo   - ftd2xx      (FTDI D2XX USB driver bindings)
echo.

python -m pip install pyserial ftd2xx --quiet
if %ERRORLEVEL% neq 0 (
    echo   ERROR: Core dependency install failed!
    echo   Try running this script as Administrator.
    pause
    exit /b 1
)
echo   Core dependencies installed successfully.

:: -----------------------------------------------------------------------
:: 4. INSTALL EXTENDED DEPENDENCIES (device-specific + utilities)
:: -----------------------------------------------------------------------
echo.
echo [4/6] Installing EXTENDED dependencies (device drivers, USB, YAML)...
echo   - pyusb       (generic USB device access)
echo   - libusb      (libusb Python bindings)
echo   - pyyaml      (YAML config file support)
echo   - pywinauto   (Windows GUI automation)
echo   - pyftdi      (pure-Python FTDI interface)
echo.

python -m pip install pyusb libusb pyyaml pywinauto pyftdi --quiet
if %ERRORLEVEL% neq 0 (
    echo   WARNING: Some extended dependencies may have failed.
    echo   These are optional - the main GUI will still work.
)
echo   Extended dependencies installed.

:: -----------------------------------------------------------------------
:: 5. INSTALL OPTIONAL DEPENDENCIES (analysis/exploratory tools)
:: -----------------------------------------------------------------------
echo.
echo [5/6] Installing OPTIONAL dependencies (packet analysis tools)...
echo   - pyshark     (Wireshark pcap parser - needs Wireshark installed)
echo   - dpkt        (packet parsing library)
echo   - scapy       (network packet manipulation)
echo   - tkinterdnd2 (drag-and-drop for tkinter)
echo.

python -m pip install pyshark dpkt scapy tkinterdnd2 --quiet
if %ERRORLEVEL% neq 0 (
    echo   WARNING: Some optional dependencies may have failed.
    echo   These are only needed for exploratory/analysis scripts.
)
echo   Optional dependencies installed.

:: -----------------------------------------------------------------------
:: 6. VERIFY INSTALLATION
:: -----------------------------------------------------------------------
echo.
echo [6/6] Verifying installation...
echo.
echo   Package              Status
echo   -------------------  ------

:: Check each package
for %%P in (serial ftd2xx usb libusb yaml pywinauto pyftdi pyshark dpkt scapy tkinterdnd2) do (
    python -c "import %%P" 2>nul
    if !ERRORLEVEL! equ 0 (
        echo   %%P                 OK
    ) else (
        echo   %%P                 MISSING
    )
)

:: -----------------------------------------------------------------------
:: SYSTEM DRIVER NOTES
:: -----------------------------------------------------------------------
echo.
echo ======================================================================
echo   SYSTEM-LEVEL DRIVERS (install manually if needed)
echo ======================================================================
echo.
echo   1. FTDI D2XX Driver (REQUIRED for DC1613A adapter)
echo      Download: https://ftdichip.com/drivers/d2xx-drivers/
echo      Status:
python -c "import ftd2xx; ftd2xx.listDevices(); print('      D2XX driver is working!')" 2>nul
if %ERRORLEVEL% neq 0 (
    echo       D2XX driver not detected or no devices connected.
    echo       Download from: https://ftdichip.com/drivers/d2xx-drivers/
)
echo.
echo   2. Wireshark / tshark (optional - for pyshark pcap analysis)
echo      Download: https://www.wireshark.org/download.html
echo.
echo   3. libusb DLL (optional - for pyusb backend)
echo      Download: https://libusb.info/
echo.
echo ======================================================================
echo   INSTALLATION COMPLETE
echo ======================================================================
echo.
echo   To run the main application:
echo     python main.py --run
echo.
echo   Or use the interactive launcher:
echo     python main.py
echo.
echo ======================================================================

endlocal
pause
