"""
Logging utilities for LTpowerPlay automation.
"""

import os
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_logging(
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    max_size_mb: int = 10,
    backup_count: int = 5,
    console_output: bool = True
) -> logging.Logger:
    """
    Set up logging for the application.
    
    Args:
        level: Logging level (default: INFO)
        log_file: Path to log file (default: logs/ltpowerplay_automation.log)
        max_size_mb: Max size of each log file in MB
        backup_count: Number of backup files to keep
        console_output: Whether to also log to console
        
    Returns:
        Configured root logger
    """
    # Create logs directory
    if log_file is None:
        log_dir = Path(__file__).parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        log_file = str(log_dir / "ltpowerplay_automation.log")
    else:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Clear any existing handlers
    root_logger.handlers.clear()
    
    # File handler with rotation
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=max_size_mb * 1024 * 1024,
        backupCount=backup_count
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    root_logger.addHandler(file_handler)
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        root_logger.addHandler(console_handler)
    
    # Log startup
    root_logger.info(f"Logging initialized - File: {log_file}")
    
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger with the specified name.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


class ProgrammingLogHandler:
    """
    Special handler for logging programming operations.
    
    Creates detailed logs of each programming session for audit/debug purposes.
    """
    
    def __init__(self, log_folder: Optional[str] = None):
        """
        Initialize the programming log handler.
        
        Args:
            log_folder: Folder to store programming logs
        """
        if log_folder:
            self.log_folder = Path(log_folder)
        else:
            self.log_folder = Path(__file__).parent.parent / "logs" / "programming"
        
        self.log_folder.mkdir(parents=True, exist_ok=True)
        self.current_log: Optional[Path] = None
        self.logger = get_logger(__name__)
    
    def start_session(self, project_name: str) -> Path:
        """
        Start a new programming session log.
        
        Args:
            project_name: Name of the project being programmed
            
        Returns:
            Path to the log file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c if c.isalnum() or c in '_-' else '_' for c in project_name)
        filename = f"prog_{safe_name}_{timestamp}.log"
        
        self.current_log = self.log_folder / filename
        
        with open(self.current_log, 'w') as f:
            f.write(f"Programming Session Log\n")
            f.write(f"=" * 50 + "\n")
            f.write(f"Project: {project_name}\n")
            f.write(f"Started: {datetime.now().isoformat()}\n")
            f.write(f"=" * 50 + "\n\n")
        
        self.logger.info(f"Programming session log started: {self.current_log}")
        return self.current_log
    
    def log_event(self, event_type: str, message: str, details: Optional[str] = None):
        """
        Log an event to the current session.
        
        Args:
            event_type: Type of event (INFO, WARNING, ERROR, etc.)
            message: Event message
            details: Optional detailed information
        """
        if not self.current_log:
            self.logger.warning("No active programming session")
            return
        
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        
        with open(self.current_log, 'a') as f:
            f.write(f"[{timestamp}] [{event_type}] {message}\n")
            if details:
                for line in details.split('\n'):
                    f.write(f"    {line}\n")
    
    def end_session(self, success: bool, summary: str):
        """
        End the current programming session.
        
        Args:
            success: Whether programming was successful
            summary: Summary message
        """
        if not self.current_log:
            return
        
        with open(self.current_log, 'a') as f:
            f.write(f"\n" + "=" * 50 + "\n")
            f.write(f"Session Ended: {datetime.now().isoformat()}\n")
            f.write(f"Result: {'SUCCESS' if success else 'FAILED'}\n")
            f.write(f"Summary: {summary}\n")
            f.write("=" * 50 + "\n")
        
        result = "SUCCESS" if success else "FAILED"
        self.logger.info(f"Programming session ended: {result} - {self.current_log}")
        self.current_log = None
    
    def get_recent_logs(self, count: int = 10) -> list:
        """
        Get the most recent programming logs.
        
        Args:
            count: Number of logs to return
            
        Returns:
            List of log file paths
        """
        logs = sorted(self.log_folder.glob("prog_*.log"), reverse=True)
        return logs[:count]


if __name__ == "__main__":
    # Test logging setup
    setup_logging(level=logging.DEBUG)
    logger = get_logger(__name__)
    
    logger.debug("Debug message")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error message")
    
    # Test programming log
    prog_log = ProgrammingLogHandler()
    prog_log.start_session("test_project")
    prog_log.log_event("INFO", "Starting programming")
    prog_log.log_event("INFO", "Device found at 0x30")
    prog_log.log_event("INFO", "Programming complete")
    prog_log.end_session(True, "Test completed successfully")
    
    print(f"\nRecent logs: {prog_log.get_recent_logs()}")
