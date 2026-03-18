"""
Final attempt: Try exact sequence that might be required for SiC450 NVM
Based on PMBus spec and common manufacturer patterns
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if not dev:
    print("Device not found!")
    exit(1)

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

TEST = 0x0200
print(f"Initial: 0x{read_vout():04X}")

# === IDEA: Maybe we need to use a DIFFERENT Alt Setting for STORE ===
print("\n[1] Testing different Alt Settings for STORE...")
write_vout(1.0)

for alt in [0, 1, 3, 4]:
    try:
        dev.set_interface_altsetting(0, alt)
        send([0x10, ADDR, 0x01, 0x00, 0x15])
        time.sleep(0.2)
    except Exception as e:
        pass

# Back to alt 2
dev.set_interface_altsetting(0, 2)
restore()
v = read_vout()
print(f"After alt setting test: 0x{v:04X}")
if v == TEST:
    print("*** ALT SETTING WORKED! ***")

# === IDEA: Maybe ON/OFF state matters ===
print("\n[2] Testing with OPERATION changes...")
write_vout(1.0)

# Turn off, store, turn on
send([0x10, ADDR, 0x02, 0x00, 0x01, 0x00])  # OPERATION = OFF
time.sleep(0.1)
send([0x10, ADDR, 0x01, 0x00, 0x15])  # STORE
time.sleep(0.3)
send([0x10, ADDR, 0x02, 0x00, 0x01, 0x80])  # OPERATION = ON
time.sleep(0.1)

restore()
v = read_vout()
print(f"After OFF/STORE/ON: 0x{v:04X}")
if v == TEST:
    print("*** OPERATION CONTROL WORKED! ***")

# === IDEA: Try SMBus ARA (Alert Response Address) ===
print("\n[3] Testing SMBus special addresses...")
write_vout(1.0)

special_addrs = [0x0C, 0x61, 0x50]  # ARA, PMBus zone addresses
for addr in special_addrs:
    try:
        send([0x10, addr, 0x01, 0x00, 0x15])
    except:
        pass
    time.sleep(0.1)

restore()
v = read_vout()
print(f"After special addresses: 0x{v:04X}")

# === IDEA: Write to specific MFR register before STORE ===
print("\n[4] Testing MFR_OP_MODE before STORE...")
write_vout(1.0)

# MFR_OP_MODE might enable programming
mfr_modes = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0xFF]
for mode in mfr_modes:
    # Read MFR_OP_MODE address from config (appears to be around 0xD5-0xDA area)
    send([0x10, ADDR, 0x02, 0x00, 0xD5, mode])  # Try MFR register
    time.sleep(0.05)
    send([0x10, ADDR, 0x01, 0x00, 0x15])
    time.sleep(0.1)

restore()
v = read_vout()
print(f"After MFR_OP_MODE: 0x{v:04X}")
if v == TEST:
    print("*** MFR_OP_MODE WORKED! ***")

# === IDEA: Multiple STORE with power cycle simulation ===
print("\n[5] Testing soft reset + STORE...")
write_vout(1.0)

# SOFT_RESET might be needed
send([0x10, ADDR, 0x01, 0x00, 0x03])  # CLEAR_FAULTS
time.sleep(0.05)
send([0x10, ADDR, 0x01, 0x00, 0x15])  # STORE
time.sleep(0.5)
send([0x10, ADDR, 0x01, 0x00, 0x03])  # CLEAR_FAULTS again
time.sleep(0.05)

restore()
v = read_vout()
print(f"After CLEAR+STORE+CLEAR: 0x{v:04X}")

# === Final check ===
print(f"\n=== FINAL: NVM = 0x{read_vout():04X} ===")
