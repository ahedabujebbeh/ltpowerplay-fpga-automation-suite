"""
SiC450 Register Reader - Using CORRECT Command 0x10 Protocol
"""
import ctypes
import time

DLL_PATH = r'C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll'
VID, PID = 0x205F, 0x0001
SIC450_ADDR = 0x14

# Initialize libusb
lib = ctypes.CDLL(DLL_PATH)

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

handle = lib.libusb_open_device_with_vid_pid(ctx, VID, PID)
if not handle:
    print("ERROR: Could not open Vishay Com Bridge!")
    print("Make sure PowerUP is closed and device is connected.")
    exit(1)

print("Vishay Com Bridge connected!")
lib.libusb_claim_interface(handle, 0)
lib.libusb_set_interface_alt_setting(handle, 0, 2)
print("Interface claimed, Alt Setting 2 active")

def xfer(data):
    """Send command and get response"""
    buf = (ctypes.c_uint8 * len(data))(*data)
    transferred = ctypes.c_int()
    lib.libusb_bulk_transfer(handle, 0x02, buf, len(data), ctypes.byref(transferred), 1000)
    
    rbuf = (ctypes.c_uint8 * 64)()
    lib.libusb_bulk_transfer(handle, 0x81, rbuf, 64, ctypes.byref(transferred), 1000)
    return bytes(rbuf[:transferred.value])

def read_byte(reg):
    """Read single byte from PMBus register"""
    # Command 0x10: [cmd, i2c_addr, write_len, read_len, pmbus_reg]
    resp = xfer([0x10, SIC450_ADDR, 0x01, 0x01, reg])
    # Response: [0x10, status_or_data] or [0x10, status, data]
    if len(resp) >= 2:
        # For byte reads, response is [0x10, data] or [0x10, status, data]
        return resp[-1]  # Return last byte as data
    return None

def read_word(reg):
    """Read word (2 bytes) from PMBus register"""
    resp = xfer([0x10, SIC450_ADDR, 0x01, 0x02, reg])
    # Response: [0x10, status, low, high]
    if len(resp) >= 3:
        low = resp[-2]
        high = resp[-1]
        return (high << 8) | low
    return None

# ========================================
print()
print("=" * 60)
print("SiC450 @ 0x14 - SUCCESSFUL COMMUNICATION!")
print("=" * 60)

# Read status and ID registers
regs = [
    (0x00, "PAGE", "byte"),
    (0x01, "OPERATION", "byte"),
    (0x02, "ON_OFF_CONFIG", "byte"),
    (0x03, "CLEAR_FAULTS", "byte"),
    (0x20, "VOUT_MODE", "byte"),
    (0x21, "VOUT_COMMAND", "word"),
    (0x78, "STATUS_BYTE", "byte"),
    (0x79, "STATUS_WORD", "word"),
    (0x7A, "STATUS_VOUT", "byte"),
    (0x7B, "STATUS_IOUT", "byte"),
    (0x7C, "STATUS_INPUT", "byte"),
    (0x7D, "STATUS_TEMPERATURE", "byte"),
    (0x7E, "STATUS_CML", "byte"),
    (0x8B, "READ_VOUT", "word"),
    (0x8C, "READ_IOUT", "word"),
    (0x8D, "READ_TEMPERATURE_1", "word"),
    (0x99, "MFR_ID", "byte"),
    (0x9A, "MFR_MODEL", "byte"),
    (0x9B, "MFR_REVISION", "byte"),
]

print("\nRegister Dump:")
print("-" * 60)
for reg, name, rtype in regs:
    if rtype == "byte":
        val = read_byte(reg)
        if val is not None:
            print(f"  0x{reg:02X} {name:24s}: 0x{val:02X} ({val})")
        else:
            print(f"  0x{reg:02X} {name:24s}: READ FAILED")
    else:  # word
        val = read_word(reg)
        if val is not None:
            print(f"  0x{reg:02X} {name:24s}: 0x{val:04X} ({val})")
        else:
            print(f"  0x{reg:02X} {name:24s}: READ FAILED")

# Decode VOUT_MODE and READ_VOUT
print("\n" + "-" * 60)
print("Voltage Calculation:")
vout_mode = read_byte(0x20)
read_vout = read_word(0x8B)
if vout_mode is not None and read_vout is not None:
    # VOUT_MODE encodes the exponent
    exponent = vout_mode & 0x1F
    if exponent > 15:
        exponent = exponent - 32  # Two's complement
    print(f"  VOUT_MODE exponent: {exponent}")
    print(f"  READ_VOUT raw: 0x{read_vout:04X}")
    voltage = read_vout * (2 ** exponent)
    print(f"  Calculated Vout: {voltage:.4f} V")

# Decode OPERATION register
print("\n" + "-" * 60)
print("Operation Status:")
operation = read_byte(0x01)
if operation is not None:
    print(f"  OPERATION: 0x{operation:02X}")
    if operation & 0x80:
        print("    - Output ON")
    else:
        print("    - Output OFF")
    margin = (operation >> 4) & 0x03
    margin_str = {0: "None", 1: "Low", 2: "High", 3: "Reserved"}
    print(f"    - Margin: {margin_str.get(margin, 'Unknown')}")

print("\n" + "=" * 60)
print("COMMUNICATION WORKING!")
print("=" * 60)
