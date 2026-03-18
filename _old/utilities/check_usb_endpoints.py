"""
Check ALL USB endpoints and try control transfers
Maybe STORE goes through a different path
"""
import usb.core
import usb.backend.libusb1
import usb.util
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

print("=== USB DEVICE DETAILED INFO ===\n")

# Print all configurations, interfaces, endpoints
for cfg in dev:
    print(f"Configuration {cfg.bConfigurationValue}")
    for intf in cfg:
        print(f"  Interface {intf.bInterfaceNumber}, Alt {intf.bAlternateSetting}")
        print(f"    Class: {intf.bInterfaceClass}, SubClass: {intf.bInterfaceSubClass}")
        for ep in intf:
            direction = "IN" if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_IN else "OUT"
            ep_type = {0: "CTRL", 1: "ISO", 2: "BULK", 3: "INTR"}[usb.util.endpoint_type(ep.bmAttributes)]
            print(f"      EP 0x{ep.bEndpointAddress:02X} ({direction}, {ep_type}) MaxPacket={ep.wMaxPacketSize}")

try:
    dev.set_configuration()
except:
    pass
dev.set_interface_altsetting(0, 2)

EP_OUT, EP_IN, ADDR = 0x02, 0x81, 0x14

def send(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_vout():
    r = send([0x10, ADDR, 0x01, 0x02, 0x21])
    return (r[2] | (r[3] << 8)) if r and len(r) >= 4 else 0

def write_vout(v):
    raw = int(v * 512)
    send([0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF])

def restore():
    send([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print(f"\nCurrent VOUT: 0x{read_vout():04X}")

# === TRY USB CONTROL TRANSFERS ===
print("\n=== Testing USB Control Transfers ===")

# Control transfer format: bmRequestType, bRequest, wValue, wIndex, data/length
# Maybe there's a vendor-specific control command for STORE

write_vout(1.0)
print(f"After write 1.0V: 0x{read_vout():04X}")

# Common vendor control requests
control_tests = [
    # (bmRequestType, bRequest, wValue, wIndex, data_or_length)
    (0x40, 0x15, 0x0000, 0x0014, None),  # Vendor OUT, request=STORE, index=address
    (0x40, 0x15, 0x0014, 0x0000, None),  # Address in wValue
    (0x40, 0x15, 0x0000, 0x0000, bytes([ADDR])),  # Address as data
    (0x40, 0x01, 0x0015, 0x0014, None),  # Request=1, value=STORE, index=addr
    (0xC0, 0x15, 0x0000, 0x0014, 64),    # Vendor IN, read
    (0x40, 0x00, 0x0015, 0x0000, None),  # Request 0
    (0x41, 0x15, 0x0000, 0x0000, None),  # Interface recipient
]

for test in control_tests:
    bmReqType, bReq, wVal, wIdx, data = test
    try:
        if isinstance(data, int):
            # Read
            result = dev.ctrl_transfer(bmReqType, bReq, wVal, wIdx, data, timeout=500)
            print(f"  CTRL({bmReqType:02X},{bReq:02X},{wVal:04X},{wIdx:04X}) -> {list(result)[:8]}")
        else:
            # Write
            result = dev.ctrl_transfer(bmReqType, bReq, wVal, wIdx, data or [], timeout=500)
            print(f"  CTRL({bmReqType:02X},{bReq:02X},{wVal:04X},{wIdx:04X}) -> OK ({result})")
    except usb.core.USBError as e:
        print(f"  CTRL({bmReqType:02X},{bReq:02X},{wVal:04X},{wIdx:04X}) -> {e}")
    time.sleep(0.1)

restore()
v = read_vout()
print(f"\nAfter control transfers + RESTORE: 0x{v:04X}")

# === TRY DIFFERENT ENDPOINTS ===
print("\n=== Testing other endpoints (if exist) ===")

# Alt setting 0 might have different endpoints
for alt in range(4):
    try:
        dev.set_interface_altsetting(0, alt)
        cfg = dev.get_active_configuration()
        intf = cfg[(0, alt)]
        endpoints = list(intf)
        print(f"Alt {alt}: {len(endpoints)} endpoints")
        for ep in endpoints:
            print(f"  EP 0x{ep.bEndpointAddress:02X}")
    except:
        print(f"Alt {alt}: Not available")

# Back to normal
dev.set_interface_altsetting(0, 2)

print(f"\n=== FINAL: NVM = 0x{read_vout():04X} ===")
