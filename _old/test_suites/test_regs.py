"""Quick test of multiple PMBus registers"""
import ctypes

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

h = lib.libusb_open_device_with_vid_pid(ctx, 0x205F, 0x0001)
if not h:
    print("Device not found!")
    exit()

print("Device connected!")
lib.libusb_claim_interface(h, 0)
lib.libusb_set_interface_alt_setting(h, 0, 2)

def xfer(data):
    buf = (ctypes.c_uint8 * len(data))(*data)
    t = ctypes.c_int()
    lib.libusb_bulk_transfer(h, 0x02, buf, len(data), ctypes.byref(t), 1000)
    rbuf = (ctypes.c_uint8 * 64)()
    lib.libusb_bulk_transfer(h, 0x81, rbuf, 64, ctypes.byref(t), 1000)
    return bytes(rbuf[:t.value])

print("\nReading multiple registers from SiC450 @ 0x14:")
print("=" * 50)

regs = [
    (0x00, "PAGE"),
    (0x01, "OPERATION"),
    (0x02, "ON_OFF_CONFIG"),
    (0x20, "VOUT_MODE"),
    (0x21, "VOUT_COMMAND"),
    (0x78, "STATUS_BYTE"),
    (0x99, "MFR_ID"),
    (0x9A, "MFR_MODEL"),
]

values = []
for reg, name in regs:
    resp = xfer([0x11, 0x14, 0x01, 0x01, reg])
    if len(resp) >= 3:
        val = resp[2]
        values.append(val)
        print(f"  0x{reg:02X} {name:15}: 0x{val:02X} ({val})")
    else:
        print(f"  0x{reg:02X} {name:15}: FAILED ({resp.hex()})")

print()
unique = set(values)
print(f"Unique data values: {[hex(v) for v in unique]}")

if len(unique) == 1:
    print("\n*** ALL REGISTERS RETURN SAME VALUE ***")
    print("This means I2C device is NOT responding (NAK)")
else:
    print("\n*** DIFFERENT VALUES - DEVICE IS RESPONDING! ***")

lib.libusb_release_interface(h, 0)
lib.libusb_close(h)
lib.libusb_exit(ctx)
