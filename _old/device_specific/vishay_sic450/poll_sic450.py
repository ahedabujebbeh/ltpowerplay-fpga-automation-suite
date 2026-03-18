"""Continuously poll SiC450 at address 0x14 to catch it responding"""
import ctypes
import time

dll = r'C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll'
lib = ctypes.CDLL(dll)

class ctx_t(ctypes.Structure): pass
class handle_t(ctypes.Structure): pass

lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.POINTER(ctx_t))]
lib.libusb_open_device_with_vid_pid.argtypes = [ctypes.POINTER(ctx_t), ctypes.c_uint16, ctypes.c_uint16]
lib.libusb_open_device_with_vid_pid.restype = ctypes.POINTER(handle_t)
lib.libusb_claim_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
lib.libusb_set_interface_alt_setting.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int, ctypes.c_int]
lib.libusb_bulk_transfer.argtypes = [ctypes.POINTER(handle_t), ctypes.c_uint8, ctypes.POINTER(ctypes.c_uint8), ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.c_uint]
lib.libusb_release_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
lib.libusb_close.argtypes = [ctypes.POINTER(handle_t)]
lib.libusb_exit.argtypes = [ctypes.POINTER(ctx_t)]

ctx = ctypes.POINTER(ctx_t)()
lib.libusb_init(ctypes.byref(ctx))

print("=" * 50)
print("Polling SiC450 @ 0x14 - Press Ctrl+C to stop")
print("=" * 50)
print()

h = None
poll_count = 0
last_response = None

try:
    while True:
        # Try to open device
        if not h:
            h = lib.libusb_open_device_with_vid_pid(ctx, 0x205F, 0x0001)
            if h:
                lib.libusb_claim_interface(h, 0)
                lib.libusb_set_interface_alt_setting(h, 0, 2)
                print("Bridge connected!")
            else:
                print("Waiting for bridge...", end='\r')
                time.sleep(0.5)
                continue
        
        # Poll SiC450 at 0x14
        def xfer(data):
            buf = (ctypes.c_uint8 * len(data))(*data)
            t = ctypes.c_int()
            ret = lib.libusb_bulk_transfer(h, 0x02, buf, len(data), ctypes.byref(t), 500)
            if ret != 0:
                return None
            rbuf = (ctypes.c_uint8 * 64)()
            ret = lib.libusb_bulk_transfer(h, 0x81, rbuf, 64, ctypes.byref(t), 500)
            if ret != 0:
                return None
            return bytes(rbuf[:t.value])
        
        # Read STATUS_BYTE (0x78) from address 0x14
        resp = xfer([0x11, 0x14, 0x01, 0x01, 0x78])
        poll_count += 1
        
        if resp != last_response:
            print(f"\n[{poll_count}] Response CHANGED: {resp.hex() if resp else 'None'}")
            last_response = resp
            
            # If we got something other than 0x04, try more reads!
            if resp and len(resp) >= 3 and resp[2] != 0x04:
                print("*** DEVICE RESPONDING! ***")
                print("Reading more registers:")
                
                # Try reading various PMBus registers
                regs = [
                    (0x78, "STATUS_BYTE"),
                    (0x20, "VOUT_MODE"),
                    (0x21, "VOUT_COMMAND"),
                    (0x8B, "READ_VOUT"),
                    (0x99, "MFR_ID"),
                ]
                for reg, name in regs:
                    r = xfer([0x11, 0x14, 0x01, 0x01, reg])
                    print(f"  {name}: {r.hex() if r else 'None'}")
        else:
            print(f"[{poll_count}] Polling... {resp.hex() if resp else 'None'}    ", end='\r')
        
        time.sleep(0.1)  # Poll every 100ms

except KeyboardInterrupt:
    print("\n\nStopped by user")
except Exception as e:
    print(f"\nError: {e}")
finally:
    if h:
        lib.libusb_release_interface(h, 0)
        lib.libusb_close(h)
    lib.libusb_exit(ctx)
    print("Done")
