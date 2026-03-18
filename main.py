#!/usr/bin/env python3
"""
Launcher for LTpowerPlay Automation Suite.

Primary entry point lives in app/main.py.
"""

import sys
from pathlib import Path

# Ensure app is importable
sys.path.insert(0, str(Path(__file__).parent))

from app.main import main


if __name__ == "__main__":
    main()
