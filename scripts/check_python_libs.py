#!/usr/bin/env python3
"""
Checks required Python libraries for LTpowerPlay Automation.
"""

import importlib
import sys

REQUIRED_LIBS = [
    "ftd2xx",
]


def check_libs():
    missing = []
    for lib in REQUIRED_LIBS:
        try:
            importlib.import_module(lib)
        except Exception:
            missing.append(lib)

    if missing:
        print("Missing Python libraries:")
        for lib in missing:
            print(f"  - {lib}")
        print("\nInstall with:")
        print("  pip install -r requirements.txt")
        return False

    print("All required Python libraries are installed.")
    return True


if __name__ == "__main__":
    ok = check_libs()
    sys.exit(0 if ok else 1)
