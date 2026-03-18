"""
Try reading full words using smbus2 library with I2C adapter
This library might have better SMBus support
"""
import subprocess
import sys

# Install smbus2 if not available
try:
    import smbus2
    print("smbus2 is installed")
except ImportError:
    print("Installing smbus2...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "smbus2", "-q"])
    import smbus2

# On Windows, smbus2 requires an I2C adapter that shows up as a Linux-style i2c device
# The DC1613A doesn't do that - it's a USB serial device

# Let's check if there are any I2C buses available
print("\nChecking for I2C buses...")
for i in range(10):
    try:
        bus = smbus2.SMBus(i)
        print(f"  Found I2C bus {i}")
        bus.close()
    except Exception as e:
        pass

print("\nNote: smbus2 requires a proper I2C host adapter driver (not USB-serial)")
print("DC1613A appears as a serial device, not a proper I2C host.")
print("")
print("Alternative approaches to consider:")
print("1. Use pyftdi with Zadig/WinUSB driver (replaces FTDI driver)")
print("2. Use Linux with native I2C support")
print("3. Find DC1613A protocol documentation")
print("4. Use LTpowerPlay API/DLL if available")
