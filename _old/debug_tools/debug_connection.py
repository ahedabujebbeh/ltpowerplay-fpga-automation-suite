"""
Debug connection and response format
"""

import usb.core
import usb.util
import usb.backend.libusb1
import time

VENDOR_ID = 0x205F
PRODUCT_ID = 0x0001
EP_OUT = 0x02
EP_IN = 0x81
I2C_ADDR = 0x14

LIBUSB_PATH = r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"

backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)

print("Looking for device...")
dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, backend=backend)
if dev is None:
    print("Device not found!")
    exit(1)

print(f"Found device: {dev.manufacturer} {dev.product}")

# Check if device is being used by another process
print("\nResetting device...")
try:
    dev.reset()
    time.sleep(1)
except Exception as e:
    print(f"Reset error: {e}")

print("\nSetting configuration...")
try:
    dev.set_configuration()
except Exception as e:
    print(f"Config error: {e}")

print("\nClaiming interface...")
try:
    usb.util.claim_interface(dev, 0)
except Exception as e:
    print(f"Claim error: {e}")

print("\nSetting alt setting 2...")
try:
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
except Exception as e:
    print(f"Alt setting error: {e}")

time.sleep(0.3)

# Flush
print("\nFlushing...")
try:
    flush = dev.read(EP_IN, 64, timeout=200)
    print(f"Flushed: {flush.tobytes().hex()}")
except:
    print("Nothing to flush")

# Now try to read
print("\n" + "="*60)
print("Testing reads...")
print("="*60)

def test_read(desc, data):
    print(f"\n{desc}")
    print(f"  Sending: {[f'0x{b:02X}' for b in data]}")
    try:
        dev.write(EP_OUT, bytes(data), timeout=1000)
        time.sleep(0.05)
        resp = dev.read(EP_IN, 64, timeout=1000)
        resp_bytes = bytes(resp)
        print(f"  Response ({len(resp_bytes)} bytes): {resp_bytes.hex()}")
        print(f"  Bytes: {[f'0x{b:02X}' for b in resp_bytes[:8]]}")
        return resp_bytes
    except usb.core.USBError as e:
        print(f"  USB Error: {e}")
        return None

# Read VOUT_COMMAND in different ways
test_read("VOUT_COMMAND (0x21) - 2 bytes", [0x10, I2C_ADDR, 0x01, 0x02, 0x21])
test_read("VOUT_COMMAND (0x21) - 4 bytes", [0x10, I2C_ADDR, 0x01, 0x04, 0x21])
test_read("MFR_ID (0x99) - 8 bytes", [0x10, I2C_ADDR, 0x01, 0x08, 0x99])

# Try with PAGE set
test_read("Set PAGE=0", [0x10, I2C_ADDR, 0x02, 0x00, 0x00, 0x00])
test_read("VOUT_COMMAND after PAGE", [0x10, I2C_ADDR, 0x01, 0x02, 0x21])

# Check what happens with different endpoint read sizes
print("\n" + "="*60)
print("Testing response interpretation...")
print("="*60)

print("\nSending VOUT_COMMAND read...")
dev.write(EP_OUT, bytes([0x10, I2C_ADDR, 0x01, 0x02, 0x21]), timeout=1000)
time.sleep(0.1)

# Read with different sizes
for size in [2, 4, 8, 16, 64]:
    try:
        resp = dev.read(EP_IN, size, timeout=500)
        print(f"  Read {size} bytes: {bytes(resp).hex()} = {[f'0x{b:02X}' for b in resp]}")
        break  # Stop after first successful read
    except usb.core.USBError as e:
        print(f"  Read {size} bytes: {e}")

# Release
usb.util.release_interface(dev, 0)
usb.util.dispose_resources(dev)
print("\nDone.")
