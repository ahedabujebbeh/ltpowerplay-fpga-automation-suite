"""
Try using libusb directly for SMBus word reads
"""
import sys

try:
    import libusb
    print(f"libusb version: {libusb.__version__}")
    print(f"libusb module: {libusb}")
    print(f"Module attributes: {dir(libusb)}")
except ImportError as e:
    print(f"Failed to import libusb: {e}")
    sys.exit(1)

# Check what's available
print("\n" + "="*60)
print("Available libusb API:")
for attr in sorted(dir(libusb)):
    if not attr.startswith('_'):
        obj = getattr(libusb, attr)
        print(f"  {attr}: {type(obj).__name__}")
