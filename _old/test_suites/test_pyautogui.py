"""
Try using pyautogui to automate PowerUP GUI clicks
This way we can have full automation!
"""
import subprocess
import time
import sys

# First check if pyautogui is available
try:
    import pyautogui
    pyautogui.FAILSAFE = True  # Move mouse to corner to abort
    HAS_PYAUTOGUI = True
except ImportError:
    HAS_PYAUTOGUI = False
    print("pyautogui not installed. Installing...")
    subprocess.run([sys.executable, "-m", "pip", "install", "pyautogui"], check=True)
    import pyautogui
    pyautogui.FAILSAFE = True
    HAS_PYAUTOGUI = True

print("pyautogui ready!")
print("\nThis script will automate PowerUP GUI to do STORE operations.")
print("Move mouse to top-left corner to abort at any time.")
