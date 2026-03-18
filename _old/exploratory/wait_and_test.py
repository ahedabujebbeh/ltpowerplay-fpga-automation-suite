"""Wait for Vishay Com Bridge and test I2C communication"""
import ctypes
import time

# Load libusb DLL directly
dll_path = r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"
libusb = ctypes.CDLL(dll_path)

# Define types
class libusb_context(ctypes.Structure):
    pass

class libusb_device_handle(ctypes.Structure):
    pass

# Function signatures
libusb.libusb_init.argtypes = [ctypes.POINTER(ctypes.POINTER(libusb_context))]
libusb.libusb_init.restype = ctypes.c_int

libusb.libusb_exit.argtypes = [ctypes.POINTER(libusb_context)]
libusb.libusb_exit.restype = None

libusb.libusb_open_device_with_vid_pid.argtypes = [ctypes.POINTER(libusb_context), ctypes.c_uint16, ctypes.c_uint16]
libusb.libusb_open_device_with_vid_pid.restype = ctypes.POINTER(libusb_device_handle)

libusb.libusb_claim_interface.argtypes = [ctypes.POINTER(libusb_device_handle), ctypes.c_int]
libusb.libusb_claim_interface.restype = ctypes.c_int

libusb.libusb_release_interface.argtypes = [ctypes.POINTER(libusb_device_handle), ctypes.c_int]
libusb.libusb_release_interface.restype = ctypes.c_int

libusb.libusb_set_interface_alt_setting.argtypes = [ctypes.POINTER(libusb_device_handle), ctypes.c_int, ctypes.c_int]
libusb.libusb_set_interface_alt_setting.restype = ctypes.c_int

libusb.libusb_bulk_transfer.argtypes = [
    ctypes.POINTER(libusb_device_handle),
    ctypes.c_uint8,
    ctypes.POINTER(ctypes.c_uint8),
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_int),
    ctypes.c_uint
]
libusb.libusb_bulk_transfer.restype = ctypes.c_int

libusb.libusb_close.argtypes = [ctypes.POINTER(libusb_device_handle)]
libusb.libusb_close.restype = None

VID = 0x205F
PID = 0x0001
EP_OUT = 0x02
EP_IN = 0x81

def bulk_write(handle, data):
    buf = (ctypes.c_uint8 * len(data))(*data)
    transferred = ctypes.c_int()
    ret = libusb.libusb_bulk_transfer(handle, EP_OUT, buf, len(data), ctypes.byref(transferred), 1000)
    return ret, transferred.value

def bulk_read(handle, size=64):
    buf = (ctypes.c_uint8 * size)()
    transferred = ctypes.c_int()
    ret = libusb.libusb_bulk_transfer(handle, EP_IN, buf, size, ctypes.byref(transferred), 1000)
    return ret, bytes(buf[:transferred.value])

def pmbus_read_byte(handle, addr, cmd):
    """Read single byte from PMBus device"""
    # Format: [0x11, addr, write_len, read_len, cmd_byte]
    packet = [0x11, addr, 0x01, 0x01, cmd]
    ret, _ = bulk_write(handle, packet)
    if ret == 0:
        ret, data = bulk_read(handle)
        if ret == 0 and len(data) >= 3:
            # Response: [0x11, status, data...]
            return data[2] if len(data) > 2 else None
    return None

def pmbus_read_word(handle, addr, cmd):
    """Read 2 bytes from PMBus device"""
    packet = [0x11, addr, 0x01, 0x02, cmd]
    ret, _ = bulk_write(handle, packet)
    if ret == 0:
        ret, data = bulk_read(handle)
        if ret == 0 and len(data) >= 4:
            return (data[3] << 8) | data[2]
    return None

print("=" * 50)
print("Vishay Com Bridge - Wait and Test")
print("=" * 50)
print()
print("Waiting for device to become available...")
print("(Close PowerUP or unplug/replug the device)")
print()

# Initialize libusb
ctx = ctypes.POINTER(libusb_context)()
ret = libusb.libusb_init(ctypes.byref(ctx))
if ret != 0:
    print(f"Failed to init libusb: {ret}")
    exit(1)

handle = None
for i in range(120):  # Wait up to 2 minutes
    handle = libusb.libusb_open_device_with_vid_pid(ctx, VID, PID)
    if handle:
        print(f"\n*** DEVICE FOUND! ***\n")
        break
    print(f"Waiting... {i+1}s", end='\r')
    time.sleep(1)
else:
    print("\nTimeout - device not found")
    libusb.libusb_exit(ctx)
    exit(1)

# Claim interface
ret = libusb.libusb_claim_interface(handle, 0)
print(f"Claim interface: {'OK' if ret == 0 else f'FAILED ({ret})'}")

# Set alt setting 2 (required for communication)
ret = libusb.libusb_set_interface_alt_setting(handle, 0, 2)
print(f"Set alt setting 2: {'OK' if ret == 0 else f'FAILED ({ret})'}")
print()

# Test I2C communication
I2C_ADDR = 0x14  # SiC450 address

print("Testing PMBus reads from SiC450 (addr 0x14):")
print("-" * 40)

# Test various PMBus commands
tests = [
    (0x78, "STATUS_BYTE", "byte"),
    (0x79, "STATUS_WORD", "word"),
    (0x20, "VOUT_MODE", "byte"),
    (0x21, "VOUT_COMMAND", "word"),
    (0x8B, "READ_VOUT", "word"),
    (0x8C, "READ_IOUT", "word"),
    (0x99, "MFR_ID", "byte"),
]

for cmd, name, size in tests:
    if size == "byte":
        val = pmbus_read_byte(handle, I2C_ADDR, cmd)
    else:
        val = pmbus_read_word(handle, I2C_ADDR, cmd)
    
    if val is not None:
        if size == "word":
            print(f"  {name} (0x{cmd:02X}): 0x{val:04X} ({val})")
        else:
            print(f"  {name} (0x{cmd:02X}): 0x{val:02X} ({val})")
    else:
        print(f"  {name} (0x{cmd:02X}): FAILED")

print()

# Raw packet test to see actual response
print("Raw packet test:")
print("-" * 40)
packet = [0x11, 0x14, 0x01, 0x01, 0x78]
print(f"  TX: {bytes(packet).hex()}")
ret, _ = bulk_write(handle, packet)
ret, data = bulk_read(handle)
print(f"  RX: {data.hex()} (len={len(data)})")

# Cleanup
libusb.libusb_release_interface(handle, 0)
libusb.libusb_close(handle)
libusb.libusb_exit(ctx)

print()
print("Done!")
