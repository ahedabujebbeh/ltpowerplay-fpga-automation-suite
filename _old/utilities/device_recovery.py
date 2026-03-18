"""
Device recovery and simple test.
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"

def get_device():
    backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
    return usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

print("Step 1: Release any existing device handle...")
dev = get_device()
if dev:
    try:
        usb.util.dispose_resources(dev)
    except:
        pass

print("Step 2: Wait 5 seconds for device to settle...")
time.sleep(5)

print("Step 3: Get fresh device handle...")
dev = get_device()
if not dev:
    print("Device not found!")
    exit(1)

print(f"Device: {dev}")

print("Step 4: Reset device...")
try:
    dev.reset()
    time.sleep(2)
except Exception as e:
    print(f"Reset error (may be OK): {e}")

print("Step 5: Get new handle after reset...")
dev = get_device()
if not dev:
    print("Device not found after reset!")
    exit(1)

print("Step 6: Set configuration...")
try:
    dev.set_configuration()
except Exception as e:
    print(f"Config error (may be OK): {e}")

print("Step 7: Set Alt Setting 2...")
try:
    dev.set_interface_altsetting(0, 2)
    print("OK")
except Exception as e:
    print(f"Alt setting error: {e}")
    exit(1)

print("Step 8: Wait a moment...")
time.sleep(1)

print("Step 9: Try simple read with longer timeout...")
try:
    cmd = bytes([0x10, 0x14, 0x01, 2, 0x21])
    dev.write(0x02, cmd, 5000)
    time.sleep(0.5)
    r = list(dev.read(0x81, 64, 5000))
    print(f"Response: {r}")
    if len(r) >= 4 and r[1] == 0x00:
        v = r[2] | (r[3] << 8)
        print(f"VOUT_COMMAND = 0x{v:04X} ({v/512:.3f}V)")
except Exception as e:
    print(f"Read error: {e}")
    print("\nDevice may need to be physically unplugged and replugged.")
