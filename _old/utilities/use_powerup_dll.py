"""
Try to use PowerUP's libusb4java.dll or their libusb-1.0.dll directly
"""
import ctypes
import os

# Path to PowerUP's libs
VUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb"

# Try loading their libusb
libusb_path = os.path.join(VUSB_PATH, "libusb-1.0.dll")
print(f"Loading: {libusb_path}")
print(f"Exists: {os.path.exists(libusb_path)}")

# Let's just test that it loads
try:
    lib = ctypes.CDLL(libusb_path)
    print(f"Loaded successfully!")
    
    # Check version
    libusb_get_version = lib.libusb_get_version
    libusb_get_version.restype = ctypes.POINTER(ctypes.c_char * 100)
    
    print("Library functions available")
except Exception as e:
    print(f"Error: {e}")

# The key insight: PowerUP uses libusb4java which is a JNI wrapper
# We should try using their exact libusb-1.0.dll with pyusb

print("\n=== Testing with PowerUP's libusb ===")

import usb.core
import usb.backend.libusb1

backend = usb.backend.libusb1.get_backend(find_library=lambda x: libusb_path)
if backend:
    print("Backend created!")
    dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)
    if dev:
        print(f"Found device: {hex(dev.idVendor)}:{hex(dev.idProduct)}")
    else:
        print("Device not found with this backend")
else:
    print("Could not create backend")
