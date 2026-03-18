#!/usr/bin/env python3
"""
Batch Programming Script for Multiple Boards

This script demonstrates how to automate programming of multiple boards
in sequence using the LTpowerPlay CLI wrapper.

Use Case: Production environment where multiple boards need to be
programmed with the same configuration.

Based on AN145 Option 1C recommendation:
"This can be very useful in a low-volume production environment 
where all the programming is fully automated."
"""

import sys
import time
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from core.ltpowerplay_cli import LTpowerPlayCLI, ProgrammingResult
from core.project_manager import ProjectManager
from utils.installer_check import check_all_prerequisites
from utils.logger import setup_logging, ProgrammingLogHandler


class BatchProgrammer:
    """
    Batch programming handler for multiple boards.
    
    Features:
    - Program multiple boards in sequence
    - Detailed logging of each operation
    - Summary report generation
    - Pass/fail tracking
    """
    
    def __init__(self, project_file: str, timeout: int = 120):
        """
        Initialize the batch programmer.
        
        Args:
            project_file: Path to the .proj file
            timeout: Timeout per board in seconds
        """
        self.project_file = Path(project_file)
        self.timeout = timeout
        
        self.cli = LTpowerPlayCLI()
        self.cli.set_timeout(timeout)
        
        self.pm = ProjectManager()
        self.log_handler = ProgrammingLogHandler()
        
        # Statistics
        self.total_count = 0
        self.pass_count = 0
        self.fail_count = 0
        self.results = []
    
    def validate_setup(self) -> tuple[bool, str]:
        """
        Validate that everything is ready for batch programming.
        
        Returns:
            Tuple of (is_ready, message)
        """
        # Check LTpowerPlay
        if not self.cli.is_installed():
            return False, "LTpowerPlay is not installed"
        
        # Check project file
        if not self.project_file.exists():
            return False, f"Project file not found: {self.project_file}"
        
        # Validate project
        valid, msg = self.pm.validate_project(str(self.project_file))
        if not valid:
            return False, f"Invalid project file: {msg}"
        
        return True, "Ready for batch programming"
    
    def program_single_board(self, board_id: str) -> dict:
        """
        Program a single board.
        
        Args:
            board_id: Identifier for this board (serial number, etc.)
            
        Returns:
            Dict with result details
        """
        self.total_count += 1
        start_time = time.time()
        
        result_info = {
            "board_id": board_id,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "message": "",
            "duration": 0.0
        }
        
        print(f"\n{'='*50}")
        print(f"Programming Board: {board_id}")
        print(f"{'='*50}")
        
        # Log start
        self.log_handler.log_event("START", f"Programming board {board_id}")
        
        # Run programming
        result = self.cli.program_and_verify(str(self.project_file))
        
        duration = time.time() - start_time
        result_info["duration"] = duration
        result_info["message"] = result.message
        
        if result.result == ProgrammingResult.SUCCESS:
            result_info["success"] = True
            self.pass_count += 1
            print(f"✓ PASS - {result.message} ({duration:.2f}s)")
            self.log_handler.log_event("PASS", f"Board {board_id}: {result.message}")
        else:
            result_info["success"] = False
            self.fail_count += 1
            print(f"✗ FAIL - {result.message}")
            if result.details:
                result_info["details"] = result.details
                print(f"  Details: {result.details[:100]}...")
            self.log_handler.log_event("FAIL", f"Board {board_id}: {result.message}", result.details)
        
        self.results.append(result_info)
        return result_info
    
    def run_batch(self, count: int, board_id_prefix: str = "BOARD") -> dict:
        """
        Run batch programming for multiple boards.
        
        This waits for user confirmation between boards to allow
        board swapping.
        
        Args:
            count: Number of boards to program
            board_id_prefix: Prefix for board IDs
            
        Returns:
            Summary dict with statistics
        """
        # Reset statistics
        self.total_count = 0
        self.pass_count = 0
        self.fail_count = 0
        self.results = []
        
        # Start logging session
        self.log_handler.start_session(f"batch_{self.project_file.stem}")
        
        print("\n" + "=" * 60)
        print("BATCH PROGRAMMING SESSION")
        print("=" * 60)
        print(f"Project: {self.project_file}")
        print(f"Boards to program: {count}")
        print(f"Timeout per board: {self.timeout}s")
        print("=" * 60)
        
        for i in range(1, count + 1):
            board_id = f"{board_id_prefix}_{i:03d}"
            
            # Wait for user to connect board
            print(f"\n[{i}/{count}] Connect board and press ENTER to program...")
            print("        (or type 'skip' to skip, 'quit' to end batch)")
            
            user_input = input("> ").strip().lower()
            
            if user_input == "quit":
                print("Batch programming ended by user.")
                break
            elif user_input == "skip":
                print(f"Skipping board {board_id}")
                continue
            
            # Program the board
            self.program_single_board(board_id)
        
        # Generate summary
        summary = self.generate_summary()
        
        # End logging session
        success = self.fail_count == 0 and self.pass_count > 0
        self.log_handler.end_session(success, f"Pass: {self.pass_count}, Fail: {self.fail_count}")
        
        return summary
    
    def generate_summary(self) -> dict:
        """Generate a summary of the batch programming session."""
        summary = {
            "total": self.total_count,
            "passed": self.pass_count,
            "failed": self.fail_count,
            "pass_rate": (self.pass_count / self.total_count * 100) if self.total_count > 0 else 0,
            "results": self.results
        }
        
        print("\n" + "=" * 60)
        print("BATCH PROGRAMMING SUMMARY")
        print("=" * 60)
        print(f"Total programmed: {self.total_count}")
        print(f"Passed: {self.pass_count}")
        print(f"Failed: {self.fail_count}")
        print(f"Pass rate: {summary['pass_rate']:.1f}%")
        print("=" * 60)
        
        if self.fail_count > 0:
            print("\nFailed boards:")
            for r in self.results:
                if not r["success"]:
                    print(f"  - {r['board_id']}: {r['message']}")
        
        return summary


def interactive_batch():
    """Interactive batch programming mode."""
    print("\n" + "=" * 60)
    print("LTpowerPlay Batch Programming")
    print("=" * 60 + "\n")
    
    # Check prerequisites
    all_ok, results = check_all_prerequisites()
    if not all_ok:
        print("ERROR: Prerequisites not met. Run 'python app/main.py --check' for details.")
        return
    
    # Get project file
    pm = ProjectManager()
    projects = pm.list_projects()
    
    if projects:
        print("Available projects:")
        for i, p in enumerate(projects, 1):
            print(f"  {i}. {p.name}")
        print(f"  {len(projects)+1}. Enter custom path")
        
        choice = input("\nSelect project (number): ").strip()
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                project_file = str(projects[idx].filepath)
            else:
                project_file = input("Enter project file path: ").strip()
        except:
            project_file = input("Enter project file path: ").strip()
    else:
        project_file = input("Enter project file path: ").strip()
    
    # Get count
    count_str = input("Number of boards to program: ").strip()
    try:
        count = int(count_str)
    except:
        print("Invalid number")
        return
    
    # Create batch programmer
    batch = BatchProgrammer(project_file)
    
    # Validate
    ready, msg = batch.validate_setup()
    if not ready:
        print(f"ERROR: {msg}")
        return
    
    # Run batch
    batch.run_batch(count)


if __name__ == "__main__":
    setup_logging()
    
    if len(sys.argv) > 1:
        # Command line mode
        if len(sys.argv) < 4:
            print("Usage: python batch_program.py <project.proj> <count> <board_prefix>")
            print("Example: python batch_program.py config.proj 10 SN")
            sys.exit(1)
        
        project = sys.argv[1]
        count = int(sys.argv[2])
        prefix = sys.argv[3] if len(sys.argv) > 3 else "BOARD"
        
        batch = BatchProgrammer(project)
        ready, msg = batch.validate_setup()
        
        if not ready:
            print(f"ERROR: {msg}")
            sys.exit(1)
        
        batch.run_batch(count, prefix)
    else:
        # Interactive mode
        interactive_batch()
