"""
Try STORE with Alt Setting 1 instead of 2
Maybe this is the programming mode!
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

try:
    dev.set_configuration()
except:
    pass

EP_OUT, EP_IN, ADDR = 0x02, 0x81, 0x14

def send(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

# First with Alt 2 - our working setting
dev.set_interface_altsetting(0, 2)

def read_vout():
    r = send([0x10, ADDR, 0x01, 0x02, 0x21])
    return (r[2] | (r[3] << 8)) if r and len(r) >= 4 else 0

def write_vout(v):
    raw = int(v * 512)
    send([0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF])

def restore():
    send([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print(f"Initial (Alt 2): 0x{read_vout():04X}")

# Write test value
write_vout(1.0)
print(f"After write 1.0V: 0x{read_vout():04X}")

# === NOW TRY ALT SETTING 1 ===
print("\n=== Switching to Alt Setting 1 for STORE ===")
dev.set_interface_altsetting(0, 1)
time.sleep(0.1)

# Try various formats with Alt 1
store_packets = [
    [0x10, ADDR, 0x01, 0x00, 0x15],
    [0x10, ADDR, 0x00, 0x00, 0x15],
    [0x15, ADDR, 0x00, 0x00],
    [ADDR, 0x15],
    [0x10, ADDR, 0x15],
]

for pkt in store_packets:
    try:
        resp = send(pkt, 500)
        print(f"  Alt1: {pkt} -> {resp}")
    except Exception as e:
        print(f"  Alt1: {pkt} -> Error: {e}")
    time.sleep(0.1)

# Wait for NVM
time.sleep(0.5)

# Back to Alt 2 to verify
dev.set_interface_altsetting(0, 2)
time.sleep(0.1)

restore()
v = read_vout()
print(f"\nAfter Alt1 STORE + RESTORE: 0x{v:04X}")

if v == 0x0200:
    print("*** ALT SETTING 1 STORE WORKED! ***")
else:
    # Try the opposite - write in Alt1, store in Alt2
    print("\n=== Try: Write in Alt1, Store in Alt2 ===")
    
    dev.set_interface_altsetting(0, 1)
    write_vout(1.0)
    time.sleep(0.1)
    
    dev.set_interface_altsetting(0, 2)
    send([0x10, ADDR, 0x01, 0x00, 0x15])
    time.sleep(0.5)
    
    restore()
    v = read_vout()
    print(f"After Alt1-write/Alt2-store: 0x{v:04X}")

print(f"\n=== FINAL: 0x{read_vout():04X} ===")
