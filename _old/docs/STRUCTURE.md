# Project Structure - Detailed Reference

## Organization Summary

```
fpga_automation/                          # Root directory (50,000+ lines organized!)
│
├── 📄 README.md                         # Quick overview & structure
├── 📄 main.py                           # Unified launcher/menu
│
├── 📁 main/                             # ⭐ ACTIVE PRODUCTION CODE
│   └── fpga_test_suite_v9.py           # Main entry point with GUI
│
├── 📁 core_modules/                     # Reusable libraries (if needed)
│
├── 📁 device_specific/                  # Device-specific implementations
│   │
│   ├── 📁 vishay_sic450/               # Vishay SiC450 Power Supply
│   │   ├── vishay_programmer_v6.py     # Latest (stable)
│   │   ├── vishay_programmer_v5.py     # Previous version
│   │   ├── vishay_programmer_v4.py     # Earlier version
│   │   ├── vishay_programmer_v3.py     # Previous
│   │   ├── vishay_programmer_v2.py     # Earlier
│   │   ├── vishay_programmer.py        # Original
│   │   ├── vishay_com_bridge.py        # COM interface
│   │   ├── vishay_decoded.py           # Decoder utility
│   │   ├── vishay_programmer_final.py  # Final version
│   │   ├── analyze_vishay.py           # Analysis tool
│   │   ├── explore_vishay.py           # Exploration tool
│   │   ├── poll_sic450.py              # Polling utility
│   │   ├── read_sic450.py              # Read utility
│   │   └── read_sic450_v2.py           # Read utility v2
│   │
│   ├── 📁 ltc3888/                     # LTC3888 Core Controller
│   │   ├── ltc3888_final.py            # Final/stable version
│   │   ├── ltc3888_working.py          # Working version
│   │   ├── ltc3888_v2.py               # Version 2
│   │   ├── ltc3888_gui.py              # GUI interface
│   │   ├── ltc3888_automation.py       # Automation script
│   │   ├── ltc3888_d2xx.py             # D2XX interface
│   │   ├── ltc3888_direct_usb.py       # Direct USB control
│   │   ├── ltc3888_eeprom.py           # EEPROM control
│   │   ├── ltc3888_inspect_ui.py       # UI inspection
│   │   ├── ltc3888_pmbus.py            # PMBUS interface
│   │   ├── ltc3888_programmer.py       # Programmer utility
│   │   └── ltc3888_reader.py           # Reader utility
│   │
│   └── 📁 ltc2937/                     # LTC2937 Sequencer (25 files)
│       ├── ltc2937_full_program.py     # Complete sequence
│       ├── ltc2937_verify.py           # Verification
│       ├── ltc2937_status.py           # Status check
│       ├── ltc2937_program.py          # Programming
│       ├── ltc2937_program_on.py       # Program enable
│       ├── ltc2937_quick_store.py      # Quick storage
│       ├── ltc2937_store_test.py       # Store test
│       ├── ltc2937_store_on.py         # Store control
│       ├── ltc2937_exact_store.py      # Exact store
│       ├── ltc2937_break_store.py      # Break store
│       ├── ltc2937_investigate.py      # Investigation
│       ├── ltc2937_long_wait.py        # Wait control
│       ├── ltc2937_compare.py          # Comparison tool
│       ├── ltc2937_decode_status.py    # Status decoder
│       ├── ltc2937_delayed_enable.py   # Delayed enable
│       ├── ltc2937_eebusy_test.py      # EEPROM busy test
│       ├── ltc2937_eeprom_debug.py     # EEPROM debug
│       ├── ltc2937_eeprom_diag.py      # EEPROM diagnostic
│       ├── ltc2937_eeprom_recover.py   # EEPROM recovery
│       ├── ltc2937_part6_store.py      # Part 6 storage
│       ├── ltc2937_part6_store2.py     # Part 6 storage v2
│       ├── ltc2937_ltpowerplay_style.py# Power play style
│       ├── ltc2937_store_all_methods.py# All methods
│       ├── ltc2937_store_sendbyte.py   # Send byte
│       └── ltc2937_undoc_store.py      # Undocumented store
│
├── 📁 test_suites/                      # Test & validation scripts (~60 files)
│   ├── test_*.py                       # Unit/integration tests
│   ├── comprehensive_*.py              # Full system tests
│   ├── final_*.py                      # Pre-deployment tests
│   ├── focused_*.py                    # Specific feature tests
│   ├── quick_*.py                      # Quick sanity checks
│   ├── test_protocols.py               # Protocol testing
│   ├── test_store_*.py                 # Storage tests
│   ├── test_read_*.py                  # Read tests
│   ├── test_board.py                   # Board testing
│   ├── test_usb_*.py                   # USB tests
│   ├── clean_*.py                      # Cleanup scripts
│   ├── full_*.py                       # Full sequences
│   ├── [60+ more test files]
│   └── ...
│
├── 📁 exploratory/                      # Analysis & investigation (~50 files)
│   ├── analyze_*.py                    # Analysis tools
│   │   ├── analyze_570xps_*.py        # 570XPS analysis
│   │   ├── analyze_ltpower_*.py       # Power analysis
│   │   ├── analyze_cap.py             # Capture analysis
│   │   └── analyze_vishay.py          # Vishay analysis
│   │
│   ├── investigate_*.py                # Investigation tools
│   │   ├── investigate_570xps.py
│   │   ├── investigate_c.py
│   │   ├── investigate_usb_cmds.py
│   │   └── ...
│   │
│   ├── parse_*.py                      # Data parsing
│   │   ├── parse_pcap*.py             # PCAP parsing
│   │   ├── parse_init.py              # Init parsing
│   │   ├── parse_part*.py             # Part parsing
│   │   ├── parse_writes.py            # Write parsing
│   │   ├── raw_parse.py               # Raw parsing
│   │   └── ...
│   │
│   ├── find_*.py                       # Search/find tools
│   ├── extract_*.py                    # Extract utilities
│   ├── dc1613a_*.py                    # DC1613A analysis (23 files)
│   ├── cmd_*.py                        # Command exploration
│   ├── exact_*.py                      # Exact sequence tools
│   ├── explore_*.py                    # Explore utilities
│   ├── [50+ more exploratory files]
│   └── ...
│
├── 📁 debug_tools/                      # Debugging utilities (~10 files)
│   ├── debug_connection.py             # Connection debugging
│   ├── debug_i2c.py                    # I2C debugging
│   ├── debug_read.py                   # Read debugging
│   ├── debug_word*.py                  # Word debugging
│   ├── debug_store_test.py             # Storage debugging
│   ├── test_store_debug.py             # Store test debug
│   ├── test_deep_debug.py              # Deep debugging
│   ├── verify_comm.py                  # Communication verify
│   └── [More debug tools...]
│
├── 📁 utilities/                        # Helper utilities (~37 files)
│   ├── bus_config.py                   # Bus configuration
│   ├── bus_modes.py                    # Bus modes
│   ├── capture_*.py                    # Capture utilities
│   │   ├── capture_instructions.py
│   │   ├── capture_ltpp.py
│   │   └── capture_usb.py
│   │
│   ├── parse_*.py                      # Additional parsing
│   ├── extract_*.py                    # Extract utilities
│   ├── device_*.py                     # Device utilities
│   ├── i2c_scan.py                     # I2C scanner
│   ├── discover.py                     # Device discovery
│   ├── init_scan.py                    # Initialization scanner
│   ├── monitor.py                      # Monitor utility
│   ├── scan_*.py                       # Scan utilities
│   ├── raw_*.py                        # Raw operations
│   ├── search_modules.py               # Module search
│   ├── special_cmds.py                 # Special commands
│   ├── unlock.py                       # Unlock utility
│   ├── usb_cmd_explore.py              # USB command explorer
│   ├── use_powerup_dll.py              # PowerUp DLL usage
│   ├── [37+ more utility files]
│   └── ...
│
├── 📁 archive/                          # Historical versions
│   └── 📁 legacy_versions/             # v1-v8 test suites
│       ├── fpga_test_suite.py          # Original
│       ├── fpga_test_suite_v2.py       # Version 2
│       ├── fpga_test_suite_v3.py       # Version 3
│       ├── fpga_test_suite_v4.py       # Version 4
│       ├── fpga_test_suite_v5.py       # Version 5
│       ├── fpga_test_suite_v6.py       # Version 6
│       ├── fpga_test_suite_v7.py       # Version 7
│       └── fpga_test_suite_v8.py       # Version 8
│
├── 📁 config/                           # Configuration files
│   └── (Add XML, JSON, INI files as needed)
│
├── 📁 docs/                             # Documentation
│   ├── STRUCTURE.md                    # This file
│   ├── USAGE.md                        # Usage guide
│   ├── README.md                       # Project overview
│   └── (Add more docs as needed)
│
└── 📄 __pycache__/                      # Python cache (auto-generated)
```

---

## File Statistics

| Category | Folder | Count |
|----------|--------|-------|
| Core | `main/` | 1 |
| Device-Specific | `device_specific/` | 51 |
| │ ├─ Vishay | `vishay_sic450/` | 14 |
| │ ├─ LTC3888 | `ltc3888/` | 12 |
| │ └─ LTC2937 | `ltc2937/` | 25 |
| Testing | `test_suites/` | ~60 |
| Exploratory | `exploratory/` | ~50 |
| Debugging | `debug_tools/` | ~10 |
| Utilities | `utilities/` | ~37 |
| Archive | `archive/legacy_versions/` | 8 |
| **TOTAL** | | **~180+** |

---

## Key Files

### Essential Files

| File | Purpose | Status |
|------|---------|--------|
| `main/fpga_test_suite_v9.py` | Main test GUI | ⭐ Active |
| `main.py` | Launcher menu | ✨ New |
| `README.md` | Project overview | 📄 Doc |
| `docs/USAGE.md` | Usage guide | 📄 Doc |
| `docs/STRUCTURE.md` | This guide | 📄 Doc |

### Device Priority

| Device | Location | Files | Priority |
|--------|----------|-------|----------|
| Vishay SiC450 | `device_specific/vishay_sic450/` | 14 | High |
| LTC3888 | `device_specific/ltc3888/` | 12 | High |
| LTC2937 | `device_specific/ltc2937/` | 25 | Critical |

---

## Common Search Patterns

### Find Files

```powershell
# All Vishay files
Get-ChildItem device_specific/vishay_sic450/ -Filter "*.py"

# All LTC2937 tests
Get-ChildItem test_suites/ -Filter "*ltc2937*"

# All USB-related
Get-ChildItem -Recurse -Filter "*usb*"

# All store operations
Get-ChildItem -Recurse -Filter "*store*"
```

### File Naming Conventions

- `*_v*.py` = Versioned iterations
- `analyze_*.py` = Analysis tools
- `debug_*.py` = Debug utilities
- `test_*.py` = Test scripts
- `parse_*.py` = Parsing utilities
- `extract_*.py` = Extraction tools
- `investigate_*.py` = Investigation tools
- `explore_*.py` = Exploratory scripts
- `quick_*.py` = Quick operations

---

## Getting Started Path

1. **Review**: `README.md` (5 min)
2. **Launch**: `python main.py` (interactive menu)
3. **Study**: `docs/USAGE.md` (10 min)
4. **Explore**: Device-specific folder for your target device
5. **Run**: `main/fpga_test_suite_v9.py` (production GUI)
6. **Debug**: Use scripts in `debug_tools/` as needed
7. **Test**: Run appropriate tests from `test_suites/`

---

*Last Updated: January 27, 2026*
*Complete project structure - 180+ files organized into logical categories*
