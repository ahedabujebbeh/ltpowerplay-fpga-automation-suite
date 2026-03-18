"""
Try EVERY possible USB packet for STORE command.

Since PowerUP can store, there must be a specific packet format.
Let me brute-force search through possibilities.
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
dev = None

def connect():
    global dev
    dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, backend=backend)
    if not dev:
        raise Exception("Device not found")
    dev.reset()
    time.sleep(0.5)
    dev.set_configuration()
    usb.util.claim_interface(dev, 0)
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
    time.sleep(0.2)
    try:
        dev.read(EP_IN, 64, timeout=100)
    except:
        pass

def release():
    global dev
    if dev:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)
        dev = None

def sr(d, timeout=1000):
    dev.write(EP_OUT, bytes(d), timeout=timeout)
    time.sleep(0.015)
    try:
        return bytes(dev.read(EP_IN, 64, timeout=timeout))
    except:
        return None

def rd(r, length=2):
    resp = sr([0x10, I2C_ADDR, 0x01, length, r])
    if resp and length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    elif resp and length == 1 and len(resp) >= 3:
        return resp[2]
    return None

def wr(r, v, length=2):
    if length == 2:
        sr([0x10, I2C_ADDR, 0x03, 0x00, r, v & 0xFF, (v >> 8) & 0xFF])
    else:
        sr([0x10, I2C_ADDR, 0x02, 0x00, r, v & 0xFF])

def cmd(c):
    return sr([0x10, I2C_ADDR, 0x01, 0x00, c])

RESTORE = 0x16
CLEAR_FAULTS = 0x03
VALUE = 0x019F

print("="*70)
print("BRUTE FORCE STORE PACKET SEARCH")
print("="*70)

connect()

# Check current NVM
cmd(RESTORE)
time.sleep(0.3)
nvm = rd(0x21)
print(f"\nCurrent NVM: 0x{nvm:04X}")
print(f"Target: 0x{VALUE:04X}")

def quick_test(store_packet, wait=1.5):
    """Quick test if a packet works for STORE"""
    wr(0x21, VALUE)
    time.sleep(0.03)
    cmd(CLEAR_FAULTS)
    time.sleep(0.05)
    
    resp = sr(store_packet)
    time.sleep(wait)
    
    wr(0x21, 0x01EE)
    time.sleep(0.03)
    cmd(RESTORE)
    time.sleep(0.2)
    
    result = rd(0x21)
    return result == VALUE, result

# Generate all possible packets
print("\n[1] Testing USB command variations with PMBus 0x15...")
for usb_cmd in range(0x10, 0x30):
    for wr_len in range(4):
        for rd_len in range(3):
            extra = [0x00] * max(0, wr_len - 1)
            pkt = [usb_cmd, I2C_ADDR, wr_len, rd_len, 0x15] + extra
            
            ok, result = quick_test(pkt, wait=1.0)
            if ok:
                print(f"\n*** FOUND: {[hex(b) for b in pkt]} ***")
                break
    else:
        continue
    break

# Test with 8-bit I2C address
print("\n[2] Testing with 8-bit I2C address (0x28)...")
for wr_len in range(4):
    pkt = [0x10, 0x28, wr_len, 0x00, 0x15] + [0x00] * max(0, wr_len - 1)
    ok, result = quick_test(pkt, wait=1.0)
    if ok:
        print(f"\n*** FOUND: {[hex(b) for b in pkt]} ***")
        break

# Test special packet formats
print("\n[3] Testing special packet formats...")
special_packets = [
    # Maybe store command needs the register address in data
    [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x21],  # Include VOUT_COMMAND addr?
    [0x10, I2C_ADDR, 0x03, 0x00, 0x15, 0x21, 0x00],
    
    # Maybe needs a "commit" byte
    [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x01],
    [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0xFF],
    
    # Raw I2C format
    [0x15],
    [I2C_ADDR, 0x15],
    [I2C_ADDR << 1, 0x15],
    
    # Block write style
    [0x10, I2C_ADDR, 0x04, 0x00, 0x15, 0x01, 0x00, 0x00],
    
    # With length byte prefix
    [0x10, I2C_ADDR, 0x02, 0x00, 0x00, 0x15],
]

for pkt in special_packets:
    ok, result = quick_test(pkt, wait=1.0)
    resp_text = f"0x{result:04X}" if result else "None"
    if ok:
        print(f"*** FOUND: {[hex(b) for b in pkt]} ***")
        break
    # print(f"  {[hex(b) for b in pkt]}: {resp_text}")

# Maybe need to send to a different endpoint?
print("\n[4] Testing if STORE needs control transfer...")
try:
    # Try a control transfer
    dev.ctrl_transfer(0x40, 0x15, 0, 0, None, timeout=1000)
    print("  Control transfer accepted")
    time.sleep(1.5)
    wr(0x21, 0x01EE)
    time.sleep(0.03)
    cmd(RESTORE)
    time.sleep(0.2)
    result = rd(0x21)
    if result == VALUE:
        print(f"*** CONTROL TRANSFER WORKS! ***")
except Exception as e:
    print(f"  Control transfer: {e}")

# Maybe the byte order is different
print("\n[5] Testing different byte orderings...")
orderings = [
    [I2C_ADDR, 0x10, 0x01, 0x00, 0x15],
    [0x15, I2C_ADDR, 0x10, 0x01, 0x00],
    [0x10, 0x01, 0x00, I2C_ADDR, 0x15],
    [0x10, 0x15, I2C_ADDR, 0x01, 0x00],
]

for pkt in orderings:
    ok, result = quick_test(pkt, wait=1.0)
    if ok:
        print(f"*** FOUND: {[hex(b) for b in pkt]} ***")
        break

# Restore
print("\nRestoring...")
cmd(RESTORE)
time.sleep(0.3)
final = rd(0x21)
print(f"Final: 0x{final:04X}")

release()
print("\nDone.")
