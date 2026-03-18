"""
Project File Manager for LTpowerPlay .proj files.

Handles loading, parsing, and managing LTpowerPlay project files
which contain device configurations for programming.
"""

import os
import json
import shutil
import zipfile
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging
import xml.etree.ElementTree as ET

logger = logging.getLogger(__name__)


@dataclass
class DeviceConfig:
    """Configuration for a single device in a project."""
    part_number: str
    i2c_address: int
    description: str
    checksum: Optional[str] = None
    config_data: Optional[Dict] = None


@dataclass
class ProjectInfo:
    """Information about an LTpowerPlay project file."""
    filepath: Path
    name: str
    created: Optional[datetime]
    modified: Optional[datetime]
    devices: List[DeviceConfig]
    is_valid: bool
    error_message: Optional[str] = None


class ProjectManager:
    """
    Manages LTpowerPlay project (.proj) files.
    
    Provides functionality to:
    - List available project files
    - Parse project file contents
    - Create backups before programming
    - Export for BPM Micro programmers (Option 3A)
    """
    
    def __init__(self, projects_folder: Optional[str] = None):
        """
        Initialize the project manager.
        
        Args:
            projects_folder: Folder to store/load project files.
                           Defaults to ./projects
        """
        if projects_folder:
            self.projects_folder = Path(projects_folder)
        else:
            self.projects_folder = Path(__file__).parent.parent / "projects"
        
        # Ensure projects folder exists
        self.projects_folder.mkdir(parents=True, exist_ok=True)
        
        # Backup folder
        self.backup_folder = self.projects_folder / "backups"
        self.backup_folder.mkdir(exist_ok=True)
    
    def list_projects(self) -> List[ProjectInfo]:
        """
        List all project files in the projects folder.
        
        Returns:
            List of ProjectInfo objects
        """
        projects = []
        
        for proj_file in self.projects_folder.glob("*.proj"):
            info = self.get_project_info(proj_file)
            projects.append(info)
        
        return projects
    
    def get_project_info(self, project_path: str | Path) -> ProjectInfo:
        """
        Get information about a project file.
        
        Args:
            project_path: Path to the .proj file
            
        Returns:
            ProjectInfo with parsed details
        """
        path = Path(project_path)
        
        if not path.exists():
            return ProjectInfo(
                filepath=path,
                name=path.stem,
                created=None,
                modified=None,
                devices=[],
                is_valid=False,
                error_message=f"File not found: {path}"
            )
        
        try:
            # Get file timestamps
            stat = path.stat()
            created = datetime.fromtimestamp(stat.st_ctime)
            modified = datetime.fromtimestamp(stat.st_mtime)
            
            # Try to parse project file (they're typically XML-based)
            devices = self._parse_project_devices(path)
            
            return ProjectInfo(
                filepath=path,
                name=path.stem,
                created=created,
                modified=modified,
                devices=devices,
                is_valid=True
            )
            
        except Exception as e:
            logger.error(f"Failed to parse project file {path}: {e}")
            return ProjectInfo(
                filepath=path,
                name=path.stem,
                created=None,
                modified=None,
                devices=[],
                is_valid=False,
                error_message=str(e)
            )
    
    def _parse_project_devices(self, project_path: Path) -> List[DeviceConfig]:
        """
        Parse device configurations from a project file.
        
        LTpowerPlay .proj files are XML-based.
        """
        devices = []
        
        try:
            tree = ET.parse(project_path)
            root = tree.getroot()
            
            # Look for device elements (structure varies by LTpowerPlay version)
            for device_elem in root.iter():
                if 'device' in device_elem.tag.lower() or 'chip' in device_elem.tag.lower():
                    part = device_elem.get('part', device_elem.get('partNumber', 'Unknown'))
                    addr_str = device_elem.get('address', device_elem.get('i2cAddress', '0'))
                    
                    try:
                        if addr_str.startswith('0x'):
                            addr = int(addr_str, 16)
                        else:
                            addr = int(addr_str)
                    except:
                        addr = 0
                    
                    devices.append(DeviceConfig(
                        part_number=part,
                        i2c_address=addr,
                        description=device_elem.get('description', ''),
                        checksum=device_elem.get('checksum', device_elem.get('crc', None))
                    ))
                    
        except ET.ParseError:
            # May not be XML, try as JSON
            try:
                with open(project_path, 'r') as f:
                    data = json.load(f)
                    if 'devices' in data:
                        for dev in data['devices']:
                            devices.append(DeviceConfig(
                                part_number=dev.get('part', 'Unknown'),
                                i2c_address=dev.get('address', 0),
                                description=dev.get('description', ''),
                                checksum=dev.get('checksum')
                            ))
            except:
                # Unable to parse, return empty
                logger.warning(f"Could not parse project file format: {project_path}")
        
        return devices
    
    def create_backup(self, project_path: str | Path) -> Optional[Path]:
        """
        Create a timestamped backup of a project file.
        
        Per AN145: "It is highly recommended that you save the project file
        to a separate version controlled repository"
        
        Args:
            project_path: Path to the project file
            
        Returns:
            Path to backup file, or None if failed
        """
        path = Path(project_path)
        
        if not path.exists():
            logger.error(f"Cannot backup non-existent file: {path}")
            return None
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{path.stem}_{timestamp}{path.suffix}"
        backup_path = self.backup_folder / backup_name
        
        try:
            shutil.copy2(path, backup_path)
            logger.info(f"Created backup: {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Failed to create backup: {e}")
            return None
    
    def import_project(self, source_path: str | Path) -> Tuple[bool, str]:
        """
        Import a project file into the projects folder.
        
        Args:
            source_path: Path to the .proj file to import
            
        Returns:
            Tuple of (success, message)
        """
        source = Path(source_path)
        
        if not source.exists():
            return False, f"Source file not found: {source}"
        
        if source.suffix.lower() != '.proj':
            return False, "File must be a .proj file"
        
        dest = self.projects_folder / source.name
        
        # Handle name collision
        counter = 1
        while dest.exists():
            dest = self.projects_folder / f"{source.stem}_{counter}{source.suffix}"
            counter += 1
        
        try:
            shutil.copy2(source, dest)
            logger.info(f"Imported project: {dest}")
            return True, f"Project imported to: {dest}"
        except Exception as e:
            return False, f"Failed to import: {e}"
    
    def validate_project(self, project_path: str | Path) -> Tuple[bool, str]:
        """
        Validate that a project file is usable.
        
        Args:
            project_path: Path to the .proj file
            
        Returns:
            Tuple of (is_valid, message)
        """
        path = Path(project_path)
        
        if not path.exists():
            return False, f"File not found: {path}"
        
        if path.suffix.lower() != '.proj':
            return False, "File must have .proj extension"
        
        # Check file size (should be reasonable)
        size = path.stat().st_size
        if size == 0:
            return False, "Project file is empty"
        if size > 100 * 1024 * 1024:  # 100MB seems excessive
            return False, "Project file is unusually large"
        
        # Try to parse
        info = self.get_project_info(path)
        if not info.is_valid:
            return False, info.error_message or "Invalid project file format"
        
        return True, f"Valid project file with {len(info.devices)} device(s)"
    
    def export_for_bpm(self, project_path: str | Path, output_folder: str | Path) -> Tuple[bool, str]:
        """
        Export project for BPM Micro programmer (Option 3A from AN145).
        
        Note: This creates a placeholder structure. The actual .oem files
        must be exported from LTpowerPlay GUI using:
        File -> Export -> To Programming File -> Package Project for BPM Micro Programmer
        
        Args:
            project_path: Path to the .proj file
            output_folder: Destination folder for BPM files
            
        Returns:
            Tuple of (success, message)
        """
        info = self.get_project_info(project_path)
        
        if not info.is_valid:
            return False, f"Invalid project: {info.error_message}"
        
        output_path = Path(output_folder)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Create instructions file per AN145
        instructions = [
            "BPM Micro Programming Instructions",
            "=" * 40,
            "",
            f"Project: {info.name}",
            f"Generated: {datetime.now().isoformat()}",
            "",
            "Devices in this project:",
            ""
        ]
        
        for i, device in enumerate(info.devices, 1):
            instructions.extend([
                f"Device {i}:",
                f"  Part Number: {device.part_number}",
                f"  I2C Address: 0x{device.i2c_address:02X}",
                f"  Data Pattern CRC-32: {device.checksum or 'N/A'}",
                ""
            ])
        
        instructions.extend([
            "",
            "To generate .oem files for BPM Micro programmer:",
            "1. Open LTpowerPlay GUI",
            "2. Load this project file",
            "3. Select: File -> Export -> To Programming File -> Package Project for BPM Micro Programmer",
            "4. Save the .zip file containing .oem hex files",
            "",
            "Contact BPM Micro for supported devices and socket modules:",
            "http://www.bpmicro.com"
        ])
        
        instructions_path = output_path / "ProgrammingInstructions.txt"
        with open(instructions_path, 'w') as f:
            f.write('\n'.join(instructions))
        
        return True, f"Instructions created at: {instructions_path}"


if __name__ == "__main__":
    # Test
    logging.basicConfig(level=logging.INFO)
    
    pm = ProjectManager()
    print(f"Projects folder: {pm.projects_folder}")
    
    projects = pm.list_projects()
    print(f"Found {len(projects)} project(s)")
    
    for proj in projects:
        print(f"  - {proj.name}: {len(proj.devices)} device(s), valid={proj.is_valid}")
