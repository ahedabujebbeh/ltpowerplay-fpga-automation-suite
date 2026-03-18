#!/usr/bin/env python3
"""
FPGA Automation Project - Unified Launcher
===========================================
This is the MAIN ENTRY POINT for the entire project.

Run:  python main.py          (interactive menu)
      python main.py --run    (launch GUI directly)
"""

import os
import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.absolute()
MAIN_SUITE   = PROJECT_ROOT / "main" / "fpga_test_suite_v9.py"


def main():
    # Quick-launch flag: python main.py --run
    if len(sys.argv) > 1 and sys.argv[1] in ("--run", "-r"):
        launch_gui()
        return

    print("\n" + "="*70)
    print("  FPGA AUTOMATION PROJECT - LAUNCHER")
    print("="*70)
    print(f"\n  Project Root : {PROJECT_ROOT}")
    print(f"  Main GUI App : main/fpga_test_suite_v9.py")
    print("\n" + "="*70)
    print("  OPTIONS:")
    print("="*70)
    print("  1. Run Main Test Suite GUI  (fpga_test_suite_v9.py)")
    print("  2. View Project Structure")
    print("  3. List Available Tests")
    print("  4. Browse Device-Specific Modules")
    print("  0. Exit")
    print("-"*70)

    choice = input("\n  Select option (0-4): ").strip()

    if choice == "1":
        launch_gui()
    elif choice == "2":
        print_structure()
    elif choice == "3":
        list_tests()
    elif choice == "4":
        list_devices()
    elif choice == "0":
        print("\nGoodbye!")
        sys.exit(0)
    else:
        print("Invalid option")
        sys.exit(1)


def launch_gui():
    """Launch the main FPGA test-suite GUI."""
    if not MAIN_SUITE.exists():
        print(f"\nERROR: Main test suite not found at {MAIN_SUITE}")
        sys.exit(1)
    print(f"\nLaunching fpga_test_suite_v9.py ...")
    os.chdir(PROJECT_ROOT)
    subprocess.run([sys.executable, str(MAIN_SUITE)])


def print_structure():
    """Display project structure."""
    structure = """
PROJECT STRUCTURE
=================

main.py                        << YOU ARE HERE - project launcher
README.md                      Project documentation

main/
  fpga_test_suite_v9.py        MAIN GUI APPLICATION (Tkinter)

device_specific/
  vishay_sic450/               SiC450 Power Supply (14 files)
  ltc3888/                     LTC3888 Core Controller (12 files)
  ltc2937/                     LTC2937 Sequencer (25 files)

test_suites/                   Unit & integration tests (~80 files)
exploratory/                   Analysis & investigation scripts (~60 files)
debug_tools/                   Debug & diagnostic utilities (~20 files)
utilities/                     Helper scripts (~40 files)

scripts/                       Batch files (.bat)
config/                        Configuration data
docs/                          Documentation & datasheets
drivers/                       Hardware driver files
core_modules/                  Shared reusable libraries (future)

ltpowerplay_automation/        LTpowerPlay automation sub-project
archive/legacy_versions/       Previous test-suite versions (v1-v8)
"""
    print(structure)

def list_tests():
    """List available test files."""
    test_dir = PROJECT_ROOT / "test_suites"
    if test_dir.exists():
        tests = sorted([f.name for f in test_dir.glob("*.py")])
        print(f"\nAvailable Tests ({len(tests)} total):")
        print("-" * 50)
        for i, test in enumerate(tests[:25], 1):
            print(f"  {i:2}. {test}")
        if len(tests) > 25:
            print(f"  ... and {len(tests)-25} more")
    else:
        print("Test suite directory not found")


def list_devices():
    """List device-specific modules."""
    device_dir = PROJECT_ROOT / "device_specific"
    if device_dir.exists():
        print("\nDevice-Specific Modules:")
        print("-" * 50)
        for device in sorted(device_dir.iterdir()):
            if device.is_dir() and not device.name.startswith("_"):
                files = list(device.glob("*.py"))
                print(f"  {device.name:20} ({len(files)} files)")
    else:
        print("Device specific directory not found")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
