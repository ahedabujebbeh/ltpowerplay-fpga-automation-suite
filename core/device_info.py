"""
Device Information for LTC PSM Devices.

Contains definitions and specifications for supported LTC Power System
Management devices that can be programmed via LTpowerPlay.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional
from enum import Enum


class DeviceFamily(Enum):
    """LTC PSM device families."""
    POWER_MANAGER = "Power System Manager"
    SEQUENCER = "Sequencer/Supervisor"
    DC_DC_CONTROLLER = "DC/DC Controller"
    HOT_SWAP = "Hot Swap Controller"
    DIGITAL_POWER = "Digital Power"


@dataclass
class DeviceInfo:
    """Information about a supported LTC PSM device."""
    part_number: str
    family: DeviceFamily
    description: str
    channels: int
    default_address: int
    address_range: tuple  # (min, max)
    has_eeprom: bool
    eeprom_size_bytes: int
    supports_bulk_programming: bool
    demo_board: str
    socket_board: Optional[str]
    datasheet_url: str
    
    def get_address_list(self) -> List[int]:
        """Get list of valid I2C addresses for this device."""
        return list(range(self.address_range[0], self.address_range[1] + 1))


# Supported device definitions
SUPPORTED_DEVICES: Dict[str, DeviceInfo] = {
    "LTC2977": DeviceInfo(
        part_number="LTC2977",
        family=DeviceFamily.POWER_MANAGER,
        description="8-Channel PMBus Power System Manager",
        channels=8,
        default_address=0x5C,
        address_range=(0x40, 0x5F),
        has_eeprom=True,
        eeprom_size_bytes=8192,
        supports_bulk_programming=True,
        demo_board="DC1613A + DC1908A",
        socket_board="DC1509",
        datasheet_url="https://www.analog.com/LTC2977"
    ),
    
    "LTC2978": DeviceInfo(
        part_number="LTC2978",
        family=DeviceFamily.POWER_MANAGER,
        description="8-Channel PMBus Power System Manager with EEPROM",
        channels=8,
        default_address=0x32,
        address_range=(0x30, 0x3F),
        has_eeprom=True,
        eeprom_size_bytes=8192,
        supports_bulk_programming=True,
        demo_board="DC1540B",
        socket_board="DC1508",
        datasheet_url="https://www.analog.com/LTC2978"
    ),
    
    "LTC2937": DeviceInfo(
        part_number="LTC2937",
        family=DeviceFamily.SEQUENCER,
        description="6-Channel Sequencer and Voltage Supervisor",
        channels=6,
        default_address=0x37,
        address_range=(0x30, 0x3F),
        has_eeprom=True,
        eeprom_size_bytes=256,
        supports_bulk_programming=False,
        demo_board="DC2313A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTC2937"
    ),
    
    "LTC3880": DeviceInfo(
        part_number="LTC3880",
        family=DeviceFamily.DC_DC_CONTROLLER,
        description="Dual Output PolyPhase Step-Down DC/DC Controller",
        channels=2,
        default_address=0x30,
        address_range=(0x20, 0x3F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC1785A",
        socket_board="DC1836",
        datasheet_url="https://www.analog.com/LTC3880"
    ),
    
    "LTC3883": DeviceInfo(
        part_number="LTC3883",
        family=DeviceFamily.DC_DC_CONTROLLER,
        description="Single Phase Step-Down DC/DC Controller",
        channels=1,
        default_address=0x40,
        address_range=(0x40, 0x5F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC1696A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTC3883"
    ),
    
    "LTC3888": DeviceInfo(
        part_number="LTC3888",
        family=DeviceFamily.DC_DC_CONTROLLER,
        description="Dual Output PolyPhase Step-Down DC/DC Controller",
        channels=2,
        default_address=0x30,
        address_range=(0x20, 0x3F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC2468A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTC3888"
    ),
    
    "LTC3889": DeviceInfo(
        part_number="LTC3889",
        family=DeviceFamily.DC_DC_CONTROLLER,
        description="Dual Output PolyPhase Step-Down DC/DC Controller",
        channels=2,
        default_address=0x30,
        address_range=(0x20, 0x3F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC2797A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTC3889"
    ),
    
    "LTM4675": DeviceInfo(
        part_number="LTM4675",
        family=DeviceFamily.DIGITAL_POWER,
        description="Dual 9A or Single 18A µModule Regulator",
        channels=2,
        default_address=0x40,
        address_range=(0x40, 0x5F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC2165A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTM4675"
    ),
    
    "LTM4676": DeviceInfo(
        part_number="LTM4676",
        family=DeviceFamily.DIGITAL_POWER,
        description="Dual 13A or Single 26A µModule Regulator",
        channels=2,
        default_address=0x40,
        address_range=(0x40, 0x5F),
        has_eeprom=True,
        eeprom_size_bytes=512,
        supports_bulk_programming=True,
        demo_board="DC1878A",
        socket_board=None,
        datasheet_url="https://www.analog.com/LTM4676"
    ),
}


def get_device(part_number: str) -> Optional[DeviceInfo]:
    """
    Get device info by part number.
    
    Args:
        part_number: Device part number (e.g., "LTC2937")
        
    Returns:
        DeviceInfo if found, None otherwise
    """
    # Normalize part number
    normalized = part_number.upper().strip()
    
    # Try exact match
    if normalized in SUPPORTED_DEVICES:
        return SUPPORTED_DEVICES[normalized]
    
    # Try partial match
    for key, device in SUPPORTED_DEVICES.items():
        if normalized in key or key in normalized:
            return device
    
    return None


def get_devices_by_family(family: DeviceFamily) -> List[DeviceInfo]:
    """Get all devices in a specific family."""
    return [d for d in SUPPORTED_DEVICES.values() if d.family == family]


def get_all_part_numbers() -> List[str]:
    """Get list of all supported part numbers."""
    return list(SUPPORTED_DEVICES.keys())


def find_device_by_address(address: int) -> List[DeviceInfo]:
    """
    Find devices that could have the given I2C address.
    
    Args:
        address: I2C address (7-bit)
        
    Returns:
        List of possible devices
    """
    matches = []
    for device in SUPPORTED_DEVICES.values():
        if device.address_range[0] <= address <= device.address_range[1]:
            matches.append(device)
    return matches


if __name__ == "__main__":
    # Display supported devices
    print("Supported LTC PSM Devices")
    print("=" * 60)
    
    for family in DeviceFamily:
        devices = get_devices_by_family(family)
        if devices:
            print(f"\n{family.value}:")
            for d in devices:
                print(f"  {d.part_number}: {d.description}")
                print(f"    Default Address: 0x{d.default_address:02X}, EEPROM: {d.eeprom_size_bytes} bytes")
