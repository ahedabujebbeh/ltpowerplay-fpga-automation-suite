"""
Core modules for LTpowerPlay automation.

This package contains the main functionality for interfacing with
LTpowerPlay CLI as recommended in AN145 Option 1C.
"""

from .ltpowerplay_cli import LTpowerPlayCLI
from .project_manager import ProjectManager
from .device_info import DeviceInfo, SUPPORTED_DEVICES

__all__ = [
    'LTpowerPlayCLI',
    'ProjectManager', 
    'DeviceInfo',
    'SUPPORTED_DEVICES'
]
