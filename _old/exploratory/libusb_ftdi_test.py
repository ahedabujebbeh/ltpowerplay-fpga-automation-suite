"""
Try using libusb directly for FTDI I2C access
"""
import ctypes
import sys

import libusb

FTDI_VID = 0x0403
DC1613A_PID = 0x6001  # Common FTDI PID

print("="*70)
print("LIBUSB DIRECT FTDI ACCESS")
print("="*70)

# Initialize
ctx = ctypes.POINTER(libusb.context)()
ret = libusb.init(ctypes.byref(ctx))
print(f"libusb.init() returned: {ret}")

if ret != 0:
    print(f"Failed to initialize: {libusb.strerror(ret).decode()}")
    sys.exit(1)

# Get device list
devs = ctypes.POINTER(ctypes.POINTER(libusb.device))()
cnt = libusb.get_device_list(ctx, ctypes.byref(devs))
print(f"Found {cnt} USB devices")

ftdi_device = None
for i in range(cnt):
    dev = devs[i]
    desc = libusb.device_descriptor()
    ret = libusb.get_device_descriptor(dev, ctypes.byref(desc))
    
    if ret == 0:
        vid = desc.idVendor
        pid = desc.idProduct
        
        if vid == FTDI_VID:
            print(f"\nFound FTDI device:")
            print(f"  VID:PID = {vid:04X}:{pid:04X}")
            print(f"  Device class: {desc.bDeviceClass}")
            print(f"  Manufacturer index: {desc.iManufacturer}")
            print(f"  Product index: {desc.iProduct}")
            print(f"  Serial number index: {desc.iSerialNumber}")
            ftdi_device = dev
            break

if ftdi_device:
    print("\nTrying to open FTDI device...")
    handle = ctypes.POINTER(libusb.device_handle)()
    ret = libusb.open(ftdi_device, ctypes.byref(handle))
    
    if ret == 0:
        print("  Device opened successfully!")
        
        # Try to get manufacturer string
        buf = (ctypes.c_ubyte * 256)()
        desc = libusb.device_descriptor()
        libusb.get_device_descriptor(ftdi_device, ctypes.byref(desc))
        
        ret = libusb.get_string_descriptor_ascii(handle, desc.iProduct, buf, 256)
        if ret > 0:
            product = bytes(buf[:ret]).decode('ascii', errors='replace')
            print(f"  Product: {product}")
        
        ret = libusb.get_string_descriptor_ascii(handle, desc.iSerialNumber, buf, 256)
        if ret > 0:
            serial = bytes(buf[:ret]).decode('ascii', errors='replace')
            print(f"  Serial: {serial}")
        
        # Now try to access the device as a proper I2C controller
        # FTDI in MPSSE mode can do proper I2C
        
        # For this to work, we need to:
        # 1. Detach kernel driver (if using WinUSB/libusb)
        # 2. Claim interface
        # 3. Configure MPSSE mode
        # 4. Bit-bang I2C
        
        print("\n  Checking interface...")
        
        # Try to claim interface
        ret = libusb.claim_interface(handle, 0)
        if ret == 0:
            print("  Interface 0 claimed!")
            
            # At this point we could do MPSSE, but the FTDI driver
            # is still in control. We'd need WinUSB/Zadig.
            
            libusb.release_interface(handle, 0)
            print("  Interface released")
        else:
            err_name = libusb.strerror(ret)
            print(f"  Cannot claim interface: {err_name.decode() if err_name else ret}")
            print("  (This is expected - FTDI VCP driver is in control)")
            print("")
            print("  To use libusb with FTDI, you need to:")
            print("  1. Download Zadig: https://zadig.akeo.ie/")
            print("  2. Run Zadig, Options > List All Devices")
            print("  3. Select 'LTC DC1613A' from dropdown")
            print("  4. Install WinUSB driver")
            print("  WARNING: This will make device unusable with LTpowerPlay!")
        
        libusb.close(handle)
        print("\n  Device closed")
    else:
        err_name = libusb.strerror(ret)
        print(f"  Failed to open device: {err_name.decode() if err_name else ret}")
else:
    print("\nNo FTDI device found!")
    print("Make sure DC1613A is connected")

# Free device list
libusb.free_device_list(devs, 1)

# Exit
libusb.exit(ctx)

print("\n" + "="*70)
print("\nCONCLUSION:")
print("The DC1613A is controlled by FTDI's VCP (Virtual COM Port) driver.")
print("To use libusb/pyftdi for proper I2C/MPSSE, we need to replace the")
print("driver with WinUSB using Zadig. However, this would break LTpowerPlay.")
print("")
print("For now, the LSB verification is the best we can do without:")
print("1. Replacing the driver (breaks LTpowerPlay)")
print("2. Using a different I2C adapter")
print("3. Using LTpowerPlay itself to verify")
print("="*70)
