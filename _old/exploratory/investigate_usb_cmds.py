"""
Investigate USB commands 0x11 and 0x12 that gave different responses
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
dev.set_interface_altsetting(0, 2)

EP_OUT = 0x02
EP_IN = 0x81
ADDR = 0x14

def send_recv(data, timeout=1000):
    dev.write(EP_OUT, bytes(data), timeout)
    try:
        return list(dev.read(EP_IN, 64, timeout))
    except:
        return []

def read_vout():
    resp = send_recv([0x10, ADDR, 0x01, 0x02, 0x21])
    if resp and len(resp) >= 4 and resp[1] == 0x00:
        raw = resp[2] | (resp[3] << 8)
        return raw
    return None

def write_vout(voltage_v):
    raw = int(voltage_v * 512)
    send_recv([0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF])

def restore():
    send_recv([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print("=== Investigating USB Commands 0x11 and 0x12 ===\n")

# USB cmd 0x11 gave: [17, 0, 4, 0] for [17, 20, 1, 0, 21]
# USB cmd 0x12 gave: [18, 0, 2, 20] for [18, 20, 21]

print("Testing USB command 0x11 variations:")
for packet in [
    [0x11, ADDR, 0x01, 0x00, 0x15],  # STORE_USER_ALL via 0x11
    [0x11, ADDR, 0x01, 0x00, 0x16],  # RESTORE via 0x11
    [0x11, ADDR, 0x01, 0x00, 0x21],  # VOUT_COMMAND via 0x11
    [0x11, ADDR, 0x00, 0x00],        # Just address
    [0x11, ADDR],                     # Minimal
    [0x11, 0x00, 0x15],              # Broadcast + STORE
]:
    try:
        resp = send_recv(packet, 300)
        print(f"  {[hex(b) for b in packet]} -> {[hex(b) for b in resp]}")
    except Exception as e:
        print(f"  {[hex(b) for b in packet]} -> ERROR: {e}")

print("\nTesting USB command 0x12 variations:")
for packet in [
    [0x12, ADDR, 0x15],              # STORE
    [0x12, ADDR, 0x16],              # RESTORE
    [0x12, ADDR, 0x21],              # VOUT_COMMAND
    [0x12, ADDR, 0x15, 0x00],        # STORE + data
    [0x12, ADDR, 0x15, 0x01],        # STORE + data
    [0x12, 0x00, 0x15],              # Broadcast
]:
    try:
        resp = send_recv(packet, 300)
        print(f"  {[hex(b) for b in packet]} -> {[hex(b) for b in resp]}")
    except Exception as e:
        print(f"  {[hex(b) for b in packet]} -> ERROR: {e}")

print("\n=== Testing if 0x11/0x12 can do STORE ===")
print(f"\nInitial VOUT: 0x{read_vout():04X}")

# Write test value
write_vout(1.0)
print(f"After write 1.0V: 0x{read_vout():04X}")

# Try STORE via USB command 0x11
print("\nTrying STORE via USB 0x11...")
for packet in [
    [0x11, ADDR, 0x15],
    [0x11, ADDR, 0x01, 0x00, 0x15],
    [0x11, ADDR, 0x00, 0x00, 0x15],
]:
    resp = send_recv(packet, 300)
    print(f"  {packet} -> {resp}")
    time.sleep(0.3)

# Restore and check
restore()
raw = read_vout()
print(f"After RESTORE: 0x{raw:04X}")
if raw == 0x0200:
    print("*** USB 0x11 STORE WORKED! ***")

# Try again with USB 0x12
write_vout(1.0)
print(f"\nAfter write 1.0V: 0x{read_vout():04X}")

print("Trying STORE via USB 0x12...")
for packet in [
    [0x12, ADDR, 0x15],
    [0x12, ADDR, 0x15, 0x00],
    [0x12, ADDR, 0x15, 0x01],
]:
    resp = send_recv(packet, 300)
    print(f"  {packet} -> {resp}")
    time.sleep(0.3)

restore()
raw = read_vout()
print(f"After RESTORE: 0x{raw:04X}")
if raw == 0x0200:
    print("*** USB 0x12 STORE WORKED! ***")

print("\n=== Testing more USB commands ===")
for usb_cmd in range(0x10, 0x30):
    try:
        # Try simple format with STORE command
        resp = send_recv([usb_cmd, ADDR, 0x15], 100)
        if resp and len(resp) >= 2:
            print(f"USB 0x{usb_cmd:02X}: [cmd, {hex(ADDR)}, 0x15] -> {[hex(b) for b in resp[:6]]}")
    except:
        pass

print("\nDone.")
