"""
Try using libusb directly for SMBus word reads
"""
import sys

try:
    import libusb as usb
    print("libusb module loaded successfully")
except ImportError as e:
    print(f"Failed to import libusb: {e}")
    sys.exit(1)

# Try to initialize
try:
    # Initialize libusb
    result = usb.init(None)
    print(f"libusb.init() returned: {result}")
    
    # List devices
    print("\nListing USB devices...")
    
    # Get device list
    ctx = usb.ffi.new("libusb_context **")
    usb.init(ctx)
    
    devs = usb.ffi.new("libusb_device ***")
    cnt = usb.get_device_list(ctx[0], devs)
    
    print(f"Found {cnt} USB devices")
    
    if cnt > 0:
        for i in range(cnt):
            dev = devs[0][i]
            desc = usb.ffi.new("struct libusb_device_descriptor *")
            usb.get_device_descriptor(dev, desc)
            
            vid = desc.idVendor
            pid = desc.idProduct
            
            # Look for FTDI devices (VID 0x0403)
            if vid == 0x0403:
                print(f"  Found FTDI device: VID={vid:04X} PID={pid:04X}")
        
        usb.free_device_list(devs[0], 1)
    
    usb.exit(ctx[0])
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

print("\nNote: This libusb package is a pure Python binding.")
print("To use FTDI directly with libusb, you need to:")
print("1. Install Zadig (https://zadig.akeo.ie/)")
print("2. Run Zadig, select 'LTC DC1613A' device")
print("3. Replace driver with WinUSB or libusb-win32")
print("")
print("WARNING: This will make the device unusable with LTpowerPlay!")
print("To restore: Use Device Manager to update driver back to FTDI")
