"""Test different address formats and protocols for SiC450"""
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
    print("No device - is PowerUP closed?")
    exit()

print("Bridge connected!")
lib.libusb_claim_interface(h, 0)
lib.libusb_set_interface_alt_setting(h, 0, 2)

def xfer(data):
    buf = (ctypes.c_uint8 * len(data))(*data)
    t = ctypes.c_int()
    lib.libusb_bulk_transfer(h, 0x02, buf, len(data), ctypes.byref(t), 1000)
    rbuf = (ctypes.c_uint8 * 64)()
    lib.libusb_bulk_transfer(h, 0x81, rbuf, 64, ctypes.byref(t), 1000)
    return bytes(rbuf[:t.value])

print("\nTesting different I2C address formats:")
print("=" * 50)

# 7-bit address 0x14 = 8-bit write 0x28, read 0x29
addrs = [
    (0x14, "0x14 (7-bit as shown in PowerUP)"),
    (0x28, "0x28 (8-bit write addr)"),
    (0x29, "0x29 (8-bit read addr)"),
]

for addr, desc in addrs:
    r = xfer([0x11, addr, 0x01, 0x01, 0x78])  # Read STATUS_BYTE
    data = r[2] if len(r) >= 3 else None
    status = "NAK" if data == 0x04 else "OK?"
    print(f"  {desc}: {r.hex()} [{status}]")

print("\nTrying different command bytes:")
print("=" * 50)

cmds = [0x10, 0x11, 0x12, 0x13, 0x20, 0x21, 0x30, 0x31]
for cmd in cmds:
    r = xfer([cmd, 0x14, 0x01, 0x01, 0x78])
    print(f"  Cmd 0x{cmd:02X}: {r.hex()}")

print("\nTrying raw I2C transactions:")
print("=" * 50)

# Maybe we need to do separate write then read?
# Write: send address + register
# Read: receive data

# Try write-only (no read)
r = xfer([0x11, 0x14, 0x01, 0x00, 0x78])  # Write 1 byte, read 0
print(f"  Write-only (reg 0x78): {r.hex()}")

# Try read-only (no write)
r = xfer([0x11, 0x14, 0x00, 0x01])  # Write 0, read 1
print(f"  Read-only: {r.hex()}")

# Try SMBus-style: write reg, then read
r = xfer([0x11, 0x14, 0x01, 0x00, 0x78])  # Write command
r2 = xfer([0x11, 0x14, 0x00, 0x01])  # Read response
print(f"  SMBus style: write={r.hex()}, read={r2.hex()}")

lib.libusb_release_interface(h, 0)
lib.libusb_close(h)
lib.libusb_exit(ctx)
print("\nDone")
