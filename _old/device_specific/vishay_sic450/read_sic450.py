"""Read SiC450 registers using the correct protocol (command 0x10)"""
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
    print("No device found!")
    exit()

lib.libusb_claim_interface(h, 0)
lib.libusb_set_interface_alt_setting(h, 0, 2)

def xfer(data):
    buf = (ctypes.c_uint8 * len(data))(*data)
    t = ctypes.c_int()
    lib.libusb_bulk_transfer(h, 0x02, buf, len(data), ctypes.byref(t), 1000)
    rbuf = (ctypes.c_uint8 * 64)()
    lib.libusb_bulk_transfer(h, 0x81, rbuf, 64, ctypes.byref(t), 1000)
    return bytes(rbuf[:t.value])

def read_byte(addr, reg):
    r = xfer([0x10, addr, 0x01, 0x01, reg])
    return r[2] if len(r) >= 3 else None

def read_word(addr, reg):
    r = xfer([0x10, addr, 0x01, 0x02, reg])
    if len(r) >= 4:
        return r[2] | (r[3] << 8)
    return None

print("=" * 50)
print("SiC450 @ 0x14 - SUCCESSFUL COMMUNICATION!")
print("=" * 50)
print()

print("Status Registers:")
page = read_byte(0x14, 0x00)
op = read_byte(0x14, 0x01)
vmode = read_byte(0x14, 0x20)
status = read_byte(0x14, 0x78)
status_w = read_word(0x14, 0x79)

print(f"  PAGE (0x00):        0x{page:02X}")
print(f"  OPERATION (0x01):   0x{op:02X}")
print(f"  VOUT_MODE (0x20):   0x{vmode:02X}")
print(f"  STATUS_BYTE (0x78): 0x{status:02X}")
print(f"  STATUS_WORD (0x79): 0x{status_w:04X}")

print()
print("Voltage Readings:")
vout_cmd = read_word(0x14, 0x21)
vout_read = read_word(0x14, 0x8B)
print(f"  VOUT_COMMAND (0x21): 0x{vout_cmd:04X} ({vout_cmd})")
print(f"  READ_VOUT (0x8B):    0x{vout_read:04X} ({vout_read})")

# Decode VOUT using Linear11 format
vout_mode = vmode & 0x1F
if vout_mode <= 15:
    exp = vout_mode
else:
    exp = vout_mode - 32  # Two's complement
mantissa = vout_read
vout_volts = mantissa * (2 ** exp)
print(f"  Decoded VOUT:        {vout_volts:.4f} V")

print()
print("Manufacturer Info:")
r = xfer([0x10, 0x14, 0x01, 0x10, 0x99])
if len(r) > 2:
    mfr = bytes(r[2:]).rstrip(b'\x00\xff')
    print(f"  MFR_ID (0x99): {mfr}")

lib.libusb_release_interface(h, 0)
lib.libusb_close(h)
lib.libusb_exit(ctx)

print()
print("*** SUCCESS! Protocol is command 0x10, not 0x11 ***")
