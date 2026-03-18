# FPGA Automation - Project Usage Guide

## Getting Started

### 1️⃣ Quick Start (5 minutes)

```bash
# Navigate to project root
cd c:\fpga_automation

# Option A: Run the unified launcher
python main.py

# Option B: Run main test suite directly
python main/fpga_test_suite_v9.py
```

### 2️⃣ Understanding the Layout

After organization, the project has this structure:

- **`main/`** - Active test suites (currently v9)
- **`device_specific/`** - Device control modules
  - `vishay_sic450/` - Vishay power supply (14 files)
  - `ltc3888/` - Core controller (12 files)
  - `ltc2937/` - Sequencer (25 files)
- **`test_suites/`** - All test scripts (~60 files)
- **`exploratory/`** - Analysis & investigation (~50 files)
- **`debug_tools/`** - Debugging utilities (~10 files)
- **`utilities/`** - Helper scripts (~37 files)
- **`archive/legacy_versions/`** - Previous versions (v1-v8)

---

## Device-Specific Testing

### Vishay SiC450 Power Supply

**Location:** `device_specific/vishay_sic450/`

**Main Components:**
- `vishay_programmer_v6.py` - Latest version
- Power supply monitoring
- PMBUS register access

**Usage:**
```python
from device_specific.vishay_sic450.vishay_programmer_v6 import VishayProgrammer

programmer = VishayProgrammer()
# Configure and control power supply
```

### LTC3888 Core Controller

**Location:** `device_specific/ltc3888/`

**Main Components:**
- `ltc3888_final.py` - Stable implementation
- `ltc3888_gui.py` - GUI interface
- `ltc3888_pmbus.py` - PMBUS interface

**Usage:**
```bash
python device_specific/ltc3888/ltc3888_gui.py
```

### LTC2937 Sequencer

**Location:** `device_specific/ltc2937/`

**Main Components:**
- `ltc2937_full_program.py` - Complete programming sequence
- `ltc2937_verify.py` - Verification scripts
- Write protection handling

**Usage:**
```bash
python device_specific/ltc2937/ltc2937_full_program.py
```

---

## Running Tests

### All Tests

```bash
# Run via launcher
python main.py
# Select option 1 from menu

# Or directly
python main/fpga_test_suite_v9.py
```

### Specific Test Categories

```bash
# Unit tests
python test_suites/test_*.py

# Comprehensive tests
python test_suites/comprehensive_*.py

# Final validation
python test_suites/final_*.py

# Quick checks
python test_suites/quick_*.py
```

### List Available Tests

```bash
python main.py
# Select option 3 from menu
```

---

## Development Workflow

### 1. Investigate/Analyze
Use exploratory scripts to understand device behavior:
```bash
python exploratory/analyze_*.py
python exploratory/investigate_*.py
```

### 2. Implement
Add new functionality to device-specific modules:
```
device_specific/[device_name]/[new_module].py
```

### 3. Test
Create tests in the appropriate location:
```bash
# New device test
test_suites/test_[device_name].py

# Or add to main suite
main/fpga_test_suite_v9.py
```

### 4. Debug
Use debug tools when issues arise:
```bash
python debug_tools/debug_*.py
python debug_tools/verify_*.py
```

### 5. Deploy
Everything runs from the main entry point:
```bash
python main/fpga_test_suite_v9.py
```

---

## Configuration

Configuration files should be placed in the `config/` folder:

```
config/
├── device_config.xml
├── test_config.json
└── [other configs]
```

Example usage:
```python
import xml.etree.ElementTree as ET
config = ET.parse('config/device_config.xml')
```

---

## Documentation

Additional documentation in `docs/`:
- `STRUCTURE.md` - Detailed structure guide
- `USAGE.md` - This file
- Add your own documentation as needed

---

## Common Tasks

### Find Tests for a Device

```bash
# Search in test_suites
Get-ChildItem test_suites -Filter "*ltc2937*" -Recurse

# List all test files
python main.py
# Select option 3
```

### Run a Quick Diagnostic

```bash
python debug_tools/verify_comm.py
python debug_tools/debug_i2c.py
```

### Analyze USB Communication

```bash
python exploratory/parse_*.py
python exploratory/analyze_*.py
```

### Import Modules

```python
# Device-specific modules
from device_specific.ltc2937 import *
from device_specific.ltc3888 import *
from device_specific.vishay_sic450 import *

# Utilities
from utilities import *
```

---

## Troubleshooting

### Module Import Errors

Ensure Python path is set correctly:
```python
import sys
sys.path.insert(0, 'c:\\fpga_automation')
```

### USB Connection Issues

Use debug tools:
```bash
python debug_tools/debug_connection.py
python exploratory/discover.py
```

### Test Failures

Check logs and use verbose output:
```bash
python test_suites/test_*.py -v
```

---

## Version Information

- **Current Main Suite:** fpga_test_suite_v9.py
- **Latest Device Support:** LTC2937 Sequencer
- **GUI Support:** Tab-based interface
- **USB Interface:** FTDI (ftd2xx) and WinUSB

---

## Next Steps

1. ✅ Project organized into logical folders
2. ✅ Main entry point identified (fpga_test_suite_v9.py)
3. ✅ Device modules categorized
4. 📋 **TODO**: Review specific device modules
5. 📋 **TODO**: Run test suite
6. 📋 **TODO**: Configure for your hardware

---

## Support

For issues or questions:
1. Check exploratory scripts for examples
2. Review debug_tools for diagnostics
3. Consult device-specific documentation
4. Review test_suites for usage patterns

---

*Last Updated: January 27, 2026*
*Clean, organized FPGA automation project ready for development*
