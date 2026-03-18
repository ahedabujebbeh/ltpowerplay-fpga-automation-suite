"""
Check all USB alt settings and interfaces for NVM operations
The bridge might use a different interface for NVM writes
"""
import ctypes
import time

DLL_PATH = r'C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll'
VID = 0x205F
PID = 0x0001

lib = ctypes.CDLL(DLL_PATH)

class ctx_t(ctypes.Structure): pass
class handle_t(ctypes.Structure): pass

lib.libusb_init.argtypes = [ctypes.POINTER(ctypes.POINTER(ctx_t))]
lib.libusb_init.restype = ctypes.c_int
lib.libusb_exit.argtypes = [ctypes.POINTER(ctx_t)]
lib.libusb_open_device_with_vid_pid.argtypes = [ctypes.POINTER(ctx_t), ctypes.c_uint16, ctypes.c_uint16]
lib.libusb_open_device_with_vid_pid.restype = ctypes.POINTER(handle_t)
lib.libusb_close.argtypes = [ctypes.POINTER(handle_t)]
lib.libusb_claim_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
lib.libusb_claim_interface.restype = ctypes.c_int
lib.libusb_release_interface.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int]
lib.libusb_release_interface.restype = ctypes.c_int
lib.libusb_set_interface_alt_setting.argtypes = [ctypes.POINTER(handle_t), ctypes.c_int, ctypes.c_int]
lib.libusb_set_interface_alt_setting.restype = ctypes.c_int
lib.libusb_bulk_transfer.argtypes = [
    ctypes.POINTER(handle_t), ctypes.c_uint8,
    ctypes.POINTER(ctypes.c_uint8), ctypes.c_int,
    ctypes.POINTER(ctypes.c_int), ctypes.c_uint
]
lib.libusb_bulk_transfer.restype = ctypes.c_int
lib.libusb_control_transfer.argtypes = [
    ctypes.POINTER(handle_t), ctypes.c_uint8, ctypes.c_uint8,
    ctypes.c_uint16, ctypes.c_uint16,
    ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint16, ctypes.c_uint
]
lib.libusb_control_transfer.restype = ctypes.c_int

ctx = ctypes.POINTER(ctx_t)()
lib.libusb_init(ctypes.byref(ctx))

handle = lib.libusb_open_device_with_vid_pid(ctx, VID, PID)
if not handle:
    print("Failed to open device")
    exit(1)

print("Device opened")

# Claim interface
lib.libusb_claim_interface(handle, 0)

# We know Alt Setting 2 works for PMBus. Let's check if other alt settings exist
# and if they might be for NVM operations

def transfer(ep_out, ep_in, data, alt_setting, timeout=1000):
    """Do a bulk transfer with specific alt setting"""
    lib.libusb_set_interface_alt_setting(handle, 0, alt_setting)
    
    buf = (ctypes.c_uint8 * len(data))(*data)
    transferred = ctypes.c_int()
    
    ret = lib.libusb_bulk_transfer(handle, ep_out, buf, len(data), ctypes.byref(transferred), timeout)
    if ret != 0:
        return None
    
    rbuf = (ctypes.c_uint8 * 64)()
    ret = lib.libusb_bulk_transfer(handle, ep_in, rbuf, 64, ctypes.byref(transferred), timeout)
    if ret != 0:
        return None
    
    return bytes(rbuf[:transferred.value])

def control_transfer(bmRequestType, bRequest, wValue, wIndex, data_len, timeout=1000):
    """Do a control transfer"""
    buf = (ctypes.c_uint8 * max(data_len, 64))()
    ret = lib.libusb_control_transfer(handle, bmRequestType, bRequest, wValue, wIndex, buf, data_len, timeout)
    if ret < 0:
        return None
    return bytes(buf[:ret])

print("\n" + "="*60)
print("CHECKING USB INTERFACES AND ALT SETTINGS")
print("="*60)

# First, let's see what alt settings are available
print("\n[1] Testing Alt Settings 0-5 for read capability:")
for alt in range(6):
    try:
        ret = lib.libusb_set_interface_alt_setting(handle, 0, alt)
        if ret == 0:
            # Try a simple read
            resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x02, 0x21], alt)
            if resp:
                print(f"    Alt {alt}: OK - Response: {resp.hex()}")
            else:
                print(f"    Alt {alt}: No response")
        else:
            print(f"    Alt {alt}: Set failed ({ret})")
    except Exception as e:
        print(f"    Alt {alt}: Error - {e}")

# Reset to Alt 2
lib.libusb_set_interface_alt_setting(handle, 0, 2)

# Try control transfers - maybe NVM store is a vendor command
print("\n[2] Testing Control Transfers for NVM store:")

# Vendor requests
for req in range(0x20):
    try:
        # OUT request to store
        ret = lib.libusb_control_transfer(
            handle, 
            0x40,  # Vendor, Host->Device
            req,   # Request
            0x15,  # wValue = STORE_USER_ALL command
            0x14,  # wIndex = I2C address
            ctypes.POINTER(ctypes.c_uint8)(),
            0,
            1000
        )
        if ret >= 0:
            print(f"    Vendor OUT req 0x{req:02X}: OK (ret={ret})")
    except:
        pass

# Write test value first
print("\n[3] Setting up test value 0x019F...")
lib.libusb_set_interface_alt_setting(handle, 0, 2)
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x03, 0x00, 0x21, 0x9F, 0x01], 2)
print(f"    Write: {resp.hex() if resp else 'FAILED'}")

# Read back
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x02, 0x21], 2)
print(f"    Verify: {resp.hex() if resp else 'FAILED'}")

# Try Alt Setting 0 for STORE (maybe it's simpler?)
print("\n[4] Trying STORE on Alt Setting 0:")
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x00, 0x15], 0, timeout=5000)
print(f"    Response: {resp.hex() if resp else 'FAILED'}")

# Try Alt Setting 1 for STORE
print("\n[5] Trying STORE on Alt Setting 1:")
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x00, 0x15], 1, timeout=5000)
print(f"    Response: {resp.hex() if resp else 'FAILED'}")

# Try different endpoints on Alt 2
print("\n[6] Trying different endpoints:")
endpoints_out = [0x01, 0x02, 0x03, 0x04]
endpoints_in = [0x81, 0x82, 0x83, 0x84]

for ep_out in endpoints_out:
    for ep_in in endpoints_in:
        try:
            resp = transfer(ep_out, ep_in, [0x10, 0x14, 0x01, 0x00, 0x15], 2, timeout=500)
            if resp:
                print(f"    EP 0x{ep_out:02X}->0x{ep_in:02X}: {resp.hex()}")
        except:
            pass

# Wait and test RESTORE
print("\n[7] Testing RESTORE after all attempts...")
time.sleep(3)
lib.libusb_set_interface_alt_setting(handle, 0, 2)

# Change value
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x03, 0x00, 0x21, 0x80, 0x01], 2)
# RESTORE
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x00, 0x16], 2)
time.sleep(0.5)
# Read
resp = transfer(0x02, 0x81, [0x10, 0x14, 0x01, 0x02, 0x21], 2)
if resp and len(resp) >= 4:
    val = (resp[3] << 8) | resp[2]
    print(f"    After RESTORE: 0x{val:04X}")
    if val == 0x019F:
        print("    ✓ SUCCESS!")
    else:
        print("    ✗ Still factory default")

lib.libusb_release_interface(handle, 0)
lib.libusb_close(handle)
lib.libusb_exit(ctx)

print("\nDone.")
