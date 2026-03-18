#!/usr/bin/env python3
"""
LTpowerPlay Automation Suite - Main Entry Point

Provides command-line and GUI interfaces for automated programming
of LTC PSM devices using LTpowerPlay CLI (AN145 Option 1C).

Usage:
    # Launch GUI
    python app/main.py
    python app/main.py --gui
    
    # Command line operations
    python app/main.py --program --verify --project "path/to/config.proj"
    python app/main.py --verify --project "path/to/config.proj"
    python app/main.py --check  # Check prerequisites
    
    # Help
    python app/main.py --help
"""

import argparse
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.ltpowerplay_cli import LTpowerPlayCLI, ProgrammingResult
from core.project_manager import ProjectManager
from utils.installer_check import PrerequisitesChecker
from utils.logger import setup_logging, get_logger


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="LTpowerPlay Automation Suite - Program LTC PSM devices via CLI",
        epilog="Based on Application Note AN145 - Option 1C"
    )
    
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch the graphical user interface"
    )
    
    parser.add_argument(
        "--project", "-p",
        type=str,
        help="Path to the LTpowerPlay project (.proj) file"
    )
    
    parser.add_argument(
        "--program",
        action="store_true",
        help="Program the device with the project configuration"
    )
    
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify the device NVM against the project file"
    )
    
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check all prerequisites (LTpowerPlay, drivers, etc.)"
    )
    
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Timeout in seconds for programming operations (default: 120)"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    
    parser.add_argument(
        "--list-projects",
        action="store_true",
        help="List available project files in the projects folder"
    )
    
    return parser.parse_args()


def check_prerequisites():
    """Run prerequisites check and print results."""
    print("\n" + "=" * 60)
    print("LTpowerPlay Automation - Prerequisites Check")
    print("=" * 60 + "\n")
    
    checker = PrerequisitesChecker()
    checker.check_all()
    checker.print_report()
    
    all_ok, _ = checker.get_summary()
    return all_ok


def list_projects():
    """List available project files."""
    pm = ProjectManager()
    projects = pm.list_projects()
    
    print("\n" + "=" * 60)
    print("Available Project Files")
    print("=" * 60 + "\n")
    
    if not projects:
        print(f"No project files found in: {pm.projects_folder}")
        print("Place .proj files in this folder or use --project to specify a path.")
    else:
        for proj in projects:
            status = "✓" if proj.is_valid else "✗"
            devices = len(proj.devices)
            print(f"  {status} {proj.name}")
            print(f"      Path: {proj.filepath}")
            print(f"      Devices: {devices}")
            print()
    
    return len(projects) > 0


def run_programming(project_file: str, program: bool, verify: bool, timeout: int, verbose: bool):
    """Run programming/verification operations."""
    logger = get_logger(__name__)
    
    # Initialize CLI
    cli = LTpowerPlayCLI()
    cli.set_timeout(timeout)
    
    # Check if LTpowerPlay is installed
    if not cli.is_installed():
        print("\n" + "=" * 60)
        print("ERROR: LTpowerPlay is not installed!")
        print("=" * 60)
        print("\nPlease download and install from:")
        print("  https://www.analog.com/LTpowerPlay")
        print("\nOr run 'python app/main.py --check' to see all prerequisites.")
        return False
    
    # Check project file
    if not Path(project_file).exists():
        print(f"\nERROR: Project file not found: {project_file}")
        return False
    
    # Validate project
    pm = ProjectManager()
    valid, msg = pm.validate_project(project_file)
    if not valid:
        print(f"\nERROR: Invalid project file: {msg}")
        return False
    
    # Create backup
    backup_path = pm.create_backup(project_file)
    if backup_path and verbose:
        print(f"Backup created: {backup_path}")
    
    print("\n" + "=" * 60)
    print("LTpowerPlay Automation - Programming")
    print("=" * 60)
    print(f"\nProject: {project_file}")
    print(f"Operation: {'Program and ' if program else ''}{'Verify' if verify else 'Program'}")
    print(f"Timeout: {timeout} seconds")
    print("-" * 60 + "\n")
    
    # Run operation
    if program and verify:
        print("Running: Program and Verify (AN145 Option 1C)...")
        result = cli.program_and_verify(project_file)
    elif verify:
        print("Running: Verify Only...")
        result = cli.verify_only(project_file)
    elif program:
        print("Running: Program Only...")
        result = cli.program_only(project_file)
    else:
        print("ERROR: Must specify --program and/or --verify")
        return False
    
    # Print result
    print("\n" + "-" * 60)
    
    if result.result == ProgrammingResult.SUCCESS:
        print(f"✓ SUCCESS: {result.message}")
        print(f"  Duration: {result.duration_seconds:.2f} seconds")
        if verbose and result.details:
            print(f"\nDetails:\n{result.details}")
        return True
    else:
        print(f"✗ FAILED: {result.message}")
        if result.details:
            print(f"\nDetails:\n{result.details}")
        return False


def launch_gui():
    """Launch the graphical user interface."""
    from gui.main_window import main as gui_main
    gui_main()


def main():
    """Main entry point."""
    args = parse_args()
    
    # Setup logging
    import logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(level=log_level, console_output=args.verbose)
    
    # Handle different modes
    if args.check:
        success = check_prerequisites()
        sys.exit(0 if success else 1)
    
    if args.list_projects:
        list_projects()
        sys.exit(0)
    
    if args.gui or (not args.project and not args.program and not args.verify):
        # Launch GUI if no command-line operation specified
        launch_gui()
        sys.exit(0)
    
    if args.project and (args.program or args.verify):
        # Run command-line programming
        success = run_programming(
            project_file=args.project,
            program=args.program,
            verify=args.verify,
            timeout=args.timeout,
            verbose=args.verbose
        )
        sys.exit(0 if success else 1)
    
    # If we get here, show help
    print("Usage: python app/main.py --project <file.proj> --program --verify")
    print("       python app/main.py --gui")
    print("       python app/main.py --check")
    print("\nRun 'python app/main.py --help' for more options.")
    sys.exit(1)


if __name__ == "__main__":
    main()
