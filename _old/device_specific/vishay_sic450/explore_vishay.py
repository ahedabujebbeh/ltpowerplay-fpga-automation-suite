"""
Vishay Com Bridge Protocol Explorer
Try different communication protocols to find the correct one.
"""

import ctypes
import libusb
import time

VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02

def explore_protocol():
    # Initialize
    ctx = ctypes.POINTER(libusb.context)()
    libusb.init(ctypes.byref(ctx))
    
    handle = libusb.open_device_with_vid_pid(ctx, VISHAY_VID, VISHAY_PID)
    if not handle:
        print("Device not found!")
        return
    
    print("Device opened!")
    
    # Claim interface
    result = libusb.claim_interface(handle, 0)
    print(f"Claim interface: {result}")
    
    # Try different alt settings
    for alt in [1, 2]:
        print(f"\n--- Testing Alt Setting {alt} ---")
        result = libusb.set_interface_alt_setting(handle, 0, alt)
        print(f"Set alt {alt}: {result}")
        
        if result == 0:
            # Try control transfers (USB standard requests)
            print("\nTrying control transfers...")
            
            # Get device descriptor via control
            buf = (ctypes.c_ubyte * 256)()
            
            # Try vendor-specific control requests
            for request in [0x00, 0x01, 0x02, 0x03, 0x10, 0x20, 0x80, 0x81, 0x82]:
                try:
                    result = libusb.control_transfer(
                        handle,
                        0xC0,  # bmRequestType: Device-to-host, Vendor, Device
                        request,  # bRequest
                        0x0000,  # wValue
                        0x0000,  # wIndex
                        buf,
                        256,
                        1000
                    )
                    if result > 0:
                        print(f"  Control 0x{request:02X} returned {result} bytes: {bytes(buf[:result]).hex()}")
                except Exception as e:
                    pass
            
            # Try bulk transfers with different packet formats
            print("\nTrying bulk transfers...")
            
            test_packets = [
                # Common I2C bridge protocols
                [0x00],  # Status request
                [0x01],  # Version request
                [0x02],  # Info request
                [0x55],  # Sync byte
                [0xAA],  # Another sync
                [0xFF],  # Reset?
                
                # I2C operations (various formats)
                [0x00, 0x14],  # Address only
                [0x01, 0x14, 0x01, 0x78],  # Write addr, len, reg
                [0x02, 0x14, 0x78, 0x01],  # Read addr, reg, len
                [0x53, 0x14],  # S + addr (start condition)
                [0x50, 0x14],  # P + addr (stop condition)
                
                # PMBus-specific
                [0x14, 0x78],  # Address + status byte command
                [0x28, 0x78],  # Address<<1 + status byte
                [0x29, 0x78],  # Address<<1|1 + status byte (read)
                
                # Aardvark-like protocol
                [0x00, 0x00, 0x14, 0x00, 0x01, 0x78],  # Mode, flags, addr, reserved, len, data
                
                # FTDI-like protocol  
                [0x80, 0x14, 0x78],  # MPSSE-style
            ]
            
            for packet in test_packets:
                try:
                    buf_out = (ctypes.c_ubyte * len(packet))(*packet)
                    transferred = ctypes.c_int()
                    
                    result = libusb.bulk_transfer(
                        handle, EP_OUT, buf_out, len(packet),
                        ctypes.byref(transferred), 500
                    )
                    
                    if result == 0:
                        # Try to read response
                        buf_in = (ctypes.c_ubyte * 64)()
                        result_in = libusb.bulk_transfer(
                            handle, EP_IN, buf_in, 64,
                            ctypes.byref(transferred), 500
                        )
                        
                        if result_in == 0 and transferred.value > 0:
                            print(f"  Sent {[hex(x) for x in packet]} -> Got {transferred.value} bytes: {bytes(buf_in[:transferred.value]).hex()}")
                        elif result_in == 0:
                            print(f"  Sent {[hex(x) for x in packet]} -> Empty response")
                        else:
                            err = libusb.strerror(result_in).decode() if hasattr(libusb.strerror(result_in), 'decode') else str(libusb.strerror(result_in))
                            print(f"  Sent {[hex(x) for x in packet]} -> Read error: {err}")
                    else:
                        err = libusb.strerror(result).decode() if hasattr(libusb.strerror(result), 'decode') else str(libusb.strerror(result))
                        print(f"  Send {[hex(x) for x in packet]} failed: {err}")
                        
                except Exception as e:
                    print(f"  Exception with {[hex(x) for x in packet]}: {e}")
                
                time.sleep(0.1)
    
    # Cleanup
    libusb.release_interface(handle, 0)
    libusb.close(handle)
    libusb.exit(ctx)
    print("\nDone!")


if __name__ == "__main__":
    explore_protocol()
