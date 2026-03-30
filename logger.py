import logging
import logging.handlers
import os
from datetime import datetime

# =============================================================================
# LOGGER SETUP
# =============================================================================
# Provides a centralized logger used by all modules in the project.
# Logs are written to both the console (with color coding) and a rotating
# log file, so you can always review what happened in a previous run.
# =============================================================================

# Directory where log files will be stored.
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# Log file named by the current date so each day gets its own file.
LOG_FILE = os.path.join(LOG_DIR, f"optimus_{datetime.now().strftime('%Y-%m-%d')}.log")

# --- ANSI Color Codes for console output ---
COLORS = {
    "DEBUG":    "\033[36m",   # Cyan
    "INFO":     "\033[32m",   # Green
    "WARNING":  "\033[33m",   # Yellow
    "ERROR":    "\033[31m",   # Red
    "CRITICAL": "\033[1;31m", # Bold Red
    "RESET":    "\033[0m",
}

class ColorFormatter(logging.Formatter):
    """Custom formatter that adds color to console log levels."""
    def format(self, record):
        color = COLORS.get(record.levelname, COLORS["RESET"])
        reset = COLORS["RESET"]
        record.levelname = f"{color}{record.levelname:<8}{reset}"
        return super().format(record)

def get_logger(name: str) -> logging.Logger:
    """
    Returns a named logger for a given module.

    Usage:
        from logger import get_logger
        log = get_logger(__name__)
        log.info("Something happened")
        log.debug("Detailed debug info")
        log.error("Something went wrong")

    Args:
        name: Typically pass __name__ so the logger is named after the module.

    Returns:
        A configured logging.Logger instance.
    """
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if get_logger is called multiple times.
    if logger.handlers:
        return logger

    # Set the minimum log level. DEBUG captures everything.
    # Change to logging.INFO to suppress debug messages in production.
    logger.setLevel(logging.DEBUG)

    # --- CONSOLE HANDLER ---
    # Pretty, colored output to stdout for real-time monitoring.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)
    console_fmt = ColorFormatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(console_fmt)

    # --- FILE HANDLER ---
    # Rotating file log: keeps the last 5 log files, each up to 2MB.
    # This prevents disk space from being consumed by logs indefinitely.
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=2 * 1024 * 1024,  # 2 MB per file
        backupCount=5,              # Keep 5 rotated files
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_fmt)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
