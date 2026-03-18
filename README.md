# LTpowerPlay Automation Suite

Automated programming solution for LTC PSM devices using LTpowerPlay Command Line Interface (Option 1C from AN145).

## Overview

This tool provides a Python-based automation wrapper around Analog Devices' LTpowerPlay GUI, enabling fully automated programming and verification of LTC Power System Management (PSM) devices.

**Based on:** Application Note AN145 - "Programming LTC PSM Devices"

## Why This Approach?

Per AN145, **Option 1C (LTpowerPlay CLI)** is the recommended method for:
- Pre-production prototyping
- Low-volume production environments
- Fully automated programming without human interaction

### Advantages over Custom I2C Code:
- ✅ Official, tested tool from Analog Devices
- ✅ Built-in verification
- ✅ Handles all protocol complexities
- ✅ Automatically updated with new device support
- ✅ Error handling and fault logging

## Prerequisites

### 1. LTpowerPlay Software
Download and install from: https://www.analog.com/en/resources/evaluation-hardware-and-software/software/ltpowerplay.html

Default installation path:
- x64: `C:\Program Files (x86)\Linear Technology\LTpowerPlay`
- x86: `C:\Program Files\Linear Technology\LTpowerPlay`

### 2. DC1613A USB-SMBus Controller
Connect the DC1613A dongle to your PC via USB and to the target board's I2C header.

### 3. FTDI D2XX Driver
Download from: https://ftdichip.com/drivers/d2xx-drivers/

### 4. Project File (.proj)
Create your device configuration using LTpowerPlay GUI and save as a .proj file.

### 5. Python Libraries
Install everything automatically:
```
install_deps.bat
```
Or manually: `pip install -r requirements.txt`

## Folder Structure

```
fpga_automation/
├── main.py                    ← ENTRY POINT (launcher)
├── README.md
├── install_deps.bat           ← Run this first to install dependencies
├── requirements.txt
├── batch_program.py           # Batch programming for production
├── ftd2xx.dll                 # FTDI driver DLL (bundled)
│
├── app/
│   └── main.py                # CLI + GUI dispatcher
├── core/
│   ├── ltpowerplay_cli.py     # LTpowerPlay.Shell.exe CLI wrapper
│   ├── project_manager.py     # .proj file handling
│   └── device_info.py         # Supported device definitions
├── gui/
│   └── main_window.py         # Tkinter GUI
├── utils/
│   ├── installer_check.py     # Prerequisites checker
│   └── logger.py              # Logging utilities
│
├── config/                    # Configuration files
├── projects/                  # Place .proj files here
├── scripts/                   # Helper scripts
├── logs/                      # Log files (auto-created)
└── _old/                      # Archived previous code (raw I2C approach)
```

## Repository Name (Recommended)

Use this GitHub repository name for clarity and easy discovery:

`ltpowerplay-fpga-automation-suite`

## GitHub Push Steps

From the project root, run:

```powershell
git add .
git commit -m "Initial organized FPGA automation suite"
git remote add origin https://github.com/<your-username>/ltpowerplay-fpga-automation-suite.git
git push -u origin main
```

If the repository already exists on GitHub under another name, replace only the URL in the `git remote add origin ...` command.

## Code Organization Policy

- Active, maintained code stays in top-level folders (`app`, `core`, `gui`, `utils`, `scripts`).
- Legacy or unused code should be moved into `_old/`.
- Keep `_old/` as read-only archive material unless you are intentionally recovering legacy logic.

## Usage

### Command Line

```bash
# Program and verify a device
python app/main.py --program --verify --project "path/to/config.proj"

# Verify only (no programming)
python app/main.py --verify --project "path/to/config.proj"

# Check prerequisites
python app/main.py --check

# Launch GUI
python app/main.py --gui
```

### Python API

```python
from core.ltpowerplay_cli import LTpowerPlayCLI

# Initialize
cli = LTpowerPlayCLI()

# Check if LTpowerPlay is installed
if cli.is_installed():
    # Program and verify
    success, message = cli.program_and_verify("path/to/config.proj")
    print(f"Result: {message}")
```

## Supported Devices

- LTC2977 (8-Channel PMBus Power System Manager)
- LTC2978 (8-Channel PMBus Power System Manager)
- LTC2937 (6-Channel Sequencer and Voltage Supervisor)
- LTC3880 (Dual Output PolyPhase Step-Down DC/DC Controller)
- LTC3883 (Single Phase Step-Down DC/DC Controller)
- LTC3888 (Dual Output PolyPhase Step-Down DC/DC Controller)
- And many more LTC PSM devices...

## Hardware Setup (from AN145)

Ensure your board has a header with:
- VCC lines of PSM devices
- I2C Clock (SCL)
- I2C Data (SDA)
- Ground (GND)

Connect DC1613A (or DC2086A with DC1613A) to this header.

## References

- [AN145 - Programming LTC PSM Devices](https://www.analog.com/media/en/technical-documentation/application-notes/an145f.pdf)
- [LTpowerPlay Download](https://www.analog.com/LTpowerPlay)
- [DC1613A Datasheet](https://www.analog.com/en/design-center/evaluation-hardware-and-software/evaluation-boards-kits/dc1613a.html)

## License

For internal use. LTpowerPlay is property of Analog Devices, Inc.
