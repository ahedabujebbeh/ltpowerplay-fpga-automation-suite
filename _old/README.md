# FPGA Automation Project

## Quick Start

```bash
# Launch the interactive menu
python main.py

# Or launch the GUI directly
python main.py --run

# Or run the GUI app directly
python main/fpga_test_suite_v9.py
```

## Project Structure

```
fpga_automation/
│
├── main.py                        ← ENTRY POINT (launcher menu)
├── README.md                      ← This file
│
├── main/                          ← MAIN APPLICATION
│   └── fpga_test_suite_v9.py      ← GUI test suite (Tkinter)
│                                     Tab 1: Vishay SiC450 Power Supply
│                                     Tab 2: LTC3888 Core Controller
│                                     Tab 3: LTC2937 Sequencer
│                                     Tab 4: QSPI Programming
│
├── device_specific/               ← Device implementations
│   ├── vishay_sic450/             Direct USB via WinUSB (14 files)
│   ├── ltc3888/                   Direct USB via DC1613A (12 files)
│   └── ltc2937/                   Sequencer via DC1613A (25 files)
│
├── test_suites/                   ← Unit & integration tests (~80 files)
├── exploratory/                   ← Analysis & investigation scripts (~60 files)
├── debug_tools/                   ← Debug & diagnostic utilities (~20 files)
├── utilities/                     ← Helper / extraction scripts (~40 files)
│
├── scripts/                       ← Batch files (.bat)
├── config/                        ← Configuration data
├── docs/                          ← Documentation & datasheets
├── drivers/                       ← Hardware driver files
├── core_modules/                  ← Shared reusable libraries (future)
│
├── ltpowerplay_automation/        ← LTpowerPlay automation sub-project
└── archive/legacy_versions/       ← Previous test-suite versions (v1-v8)
```

## Device-Specific Features

### Vishay SiC450 (`device_specific/vishay_sic450/`)
- Direct USB control via WinUSB
- PMBUS register access, multi-channel support

### LTC3888 (`device_specific/ltc3888/`)
- Direct USB via DC1613A programmer
- Core voltage/frequency control, EEPROM programming

### LTC2937 (`device_specific/ltc2937/`)
- Write protection handling, sequential ramp control
- EEPROM storage verification, reprogramming sequences

## Development Workflow

1. **Analyze** - Use `exploratory/` scripts
2. **Implement** - Add code to `device_specific/`
3. **Test** - Run scripts from `test_suites/`
4. **Debug** - Use `debug_tools/` utilities
5. **Deploy** - Launch via `python main.py --run`

## Dependencies

- Python 3.8+
- `ftd2xx` - FTDI D2XX Python bindings (DC1613A communication)
- FTDI D2XX driver (from [ftdichip.com](https://ftdichip.com/drivers/d2xx-drivers/))
- `serial` / `pyserial` - Serial communication
- `tkinter` - GUI (bundled with Python)

---
*Last Updated: March 2026*
