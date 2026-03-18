"""Test different write command formats to find the correct one"""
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

ctx = ctypes.POINTER(ctx_t)()
lib.libusb_init(ctypes.byref(ctx))
h = lib.libusb_open_device_with_vid_pid(ctx, 0x205F, 0x0001)

if not h:
    print("Device not found!")
    exit(1)

lib.libusb_claim_interface(h, 0)
lib.libusb_set_interface_alt_setting(h, 0, 2)
print("Connected to Vishay Com Bridge")

def xfer(data):
    buf = (ctypes.c_uint8 * len(data))(*data)
    t = ctypes.c_int()
    lib.libusb_bulk_transfer(h, 0x02, buf, len(data), ctypes.byref(t), 1000)
    rbuf = (ctypes.c_uint8 * 64)()
    lib.libusb_bulk_transfer(h, 0x81, rbuf, 64, ctypes.byref(t), 1000)
    return bytes(rbuf[:t.value])

def read_vout_cmd():
    r = xfer([0x10, 0x14, 0x01, 0x02, 0x21])
    if len(r) >= 4:
        return (r[3] << 8) | r[2]
    return None

# Read current value
print(f"\nCurrent VOUT_COMMAND: 0x{read_vout_cmd():04X}")

# Test different command byte values for write
print("\n" + "="*60)
print("Testing different write command formats")
print("="*60)

# The read uses 0x10, maybe write uses 0x11?
# Format: [cmd, i2c_addr, write_len, read_len, pmbus_reg, data_low, data_high]

test_cmds = [
    (0x11, "0x11 - Alternative read/write"),
    (0x12, "0x12"),
    (0x13, "0x13"),
    (0x14, "0x14"),
    (0x18, "0x18"),
    (0x20, "0x20 - Current guess"),
    (0x21, "0x21"),
    (0x30, "0x30"),
]

for cmd, desc in test_cmds:
    # Try write format: [cmd, addr, write_len, read_len, reg, low, high]
    r = xfer([cmd, 0x14, 0x03, 0x00, 0x21, 0x9F, 0x01])
    val = read_vout_cmd()
    print(f"  {desc}: resp={r.hex():16s} readback=0x{val if val else 0:04X}")

# Try same command as read (0x10) but with write parameters
print("\n" + "="*60)
print("Testing 0x10 with write-style payload")
print("="*60)

# Maybe 0x10 is bidirectional and write_len > 1 means write?
formats = [
    # [cmd, addr, write_len, read_len, reg, low, high]
    ([0x10, 0x14, 0x03, 0x00, 0x21, 0x9F, 0x01], "0x10 w/ wr_len=3, rd_len=0"),
    ([0x10, 0x14, 0x03, 0x02, 0x21, 0x9F, 0x01], "0x10 w/ wr_len=3, rd_len=2"),
    # Maybe write_len includes the reg byte?
    ([0x10, 0x14, 0x02, 0x00, 0x21, 0x9F, 0x01], "0x10 w/ wr_len=2, rd_len=0"),
    # Different payload ordering
    ([0x10, 0x14, 0x01, 0x00, 0x21, 0x9F, 0x01], "0x10 w/ wr_len=1, extra bytes"),
]

for payload, desc in formats:
    r = xfer(payload)
    val = read_vout_cmd()
    print(f"  {desc}: resp={r.hex():16s} readback=0x{val if val else 0:04X}")

# Try with I2C write bit (addr << 1)
print("\n" + "="*60)
print("Testing with I2C write address (0x28 = 0x14 << 1)")
print("="*60)

formats = [
    ([0x10, 0x28, 0x03, 0x00, 0x21, 0x9F, 0x01], "0x10, addr=0x28"),
    ([0x20, 0x28, 0x03, 0x00, 0x21, 0x9F, 0x01], "0x20, addr=0x28"),
    ([0x10, 0x29, 0x03, 0x00, 0x21, 0x9F, 0x01], "0x10, addr=0x29 (write|1)"),
]

for payload, desc in formats:
    r = xfer(payload)
    val = read_vout_cmd()
    print(f"  {desc}: resp={r.hex():16s} readback=0x{val if val else 0:04X}")

print("\n" + "="*60)
print(f"Final VOUT_COMMAND: 0x{read_vout_cmd():04X}")
print("="*60)
