"""
AGGRESSIVE STORE TESTING - PowerUP works, so we CAN store to NVM!

Let me try every possible variation systematically.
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

def sr(d):
    dev.write(EP_OUT, bytes(d), timeout=1000)
    time.sleep(0.015)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def rd(r, length=2):
    resp = sr([0x10, I2C_ADDR, 0x01, length, r])
    if length == 2 and len(resp) >= 4:
        return resp[2] | (resp[3] << 8)
    elif length == 1 and len(resp) >= 3:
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
VALUE = 0x019F  # 0.81V

def test_store(name, store_func, wait=2.0):
    """Test a store approach"""
    # Write value
    wr(0x21, VALUE)
    time.sleep(0.05)
    
    # Clear faults
    cmd(CLEAR_FAULTS)
    time.sleep(0.1)
    
    # Try store
    try:
        store_func()
    except Exception as e:
        print(f"  {name}: ERROR - {e}")
        return False
    
    time.sleep(wait)
    
    # Overwrite RAM
    wr(0x21, 0x01EE)
    time.sleep(0.05)
    
    # Restore from NVM
    cmd(RESTORE)
    time.sleep(0.3)
    
    # Check
    result = rd(0x21)
    success = result == VALUE
    print(f"  {name}: 0x{result:04X} {'*** SUCCESS! ***' if success else ''}")
    return success

print("="*70)
print("AGGRESSIVE STORE TESTING")
print("="*70)

connect()

# Check current NVM
cmd(RESTORE)
time.sleep(0.3)
nvm = rd(0x21)
print(f"\nCurrent NVM value: 0x{nvm:04X}")
print(f"Target value: 0x{VALUE:04X}")
print()

# Test different approaches
tests = []

# 1. Standard STORE 0x15 with different wr_len values
for wr_len in range(5):
    pkt = [0x10, I2C_ADDR, wr_len, 0x00, 0x15] + [0x00] * max(0, wr_len - 1)
    tests.append((f"0x15 wr_len={wr_len}", lambda p=pkt: sr(p)))

# 2. Try with different rd_len values
for rd_len in range(3):
    pkt = [0x10, I2C_ADDR, 0x01, rd_len, 0x15]
    tests.append((f"0x15 rd_len={rd_len}", lambda p=pkt: sr(p)))

# 3. Try different USB command bytes with 0x15
for usb_cmd in [0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x20, 0x30]:
    pkt = [usb_cmd, I2C_ADDR, 0x01, 0x00, 0x15]
    tests.append((f"USB 0x{usb_cmd:02X} + PMBus 0x15", lambda p=pkt: sr(p)))

# 4. Try STORE as a write command (like write_byte but to cmd reg)
tests.append(("Write 0x00 to 0x15", lambda: wr(0x15, 0x00, length=1)))
tests.append(("Write 0x01 to 0x15", lambda: wr(0x15, 0x01, length=1)))

# 5. Try different PMBus store commands
for store_cmd in [0x11, 0x13, 0x15, 0x17, 0x19, 0x1B]:
    tests.append((f"PMBus cmd 0x{store_cmd:02X}", lambda c=store_cmd: cmd(c)))

# 6. Try with PAGE set
def with_page(page):
    wr(0x00, page, length=1)
    time.sleep(0.05)
    cmd(0x15)
tests.append(("PAGE=0 then 0x15", lambda: with_page(0)))
tests.append(("PAGE=1 then 0x15", lambda: with_page(1)))
tests.append(("PAGE=0xFF then 0x15", lambda: with_page(0xFF)))

# 7. Try double clear faults
def double_clear_store():
    cmd(CLEAR_FAULTS)
    time.sleep(0.1)
    cmd(CLEAR_FAULTS)
    time.sleep(0.1)
    cmd(0x15)
tests.append(("Double CLEAR then STORE", double_clear_store))

# 8. Try store multiple times rapidly
def multi_store(n):
    for i in range(n):
        cmd(0x15)
        time.sleep(0.1)
tests.append(("STORE x3", lambda: multi_store(3)))
tests.append(("STORE x5", lambda: multi_store(5)))

# 9. Try with longer wait times
tests.append(("0x15 with 5s wait", lambda: cmd(0x15)))

# Run tests
print("Testing store approaches...")
print()

for name, func in tests:
    if "5s wait" in name:
        if test_store(name, func, wait=5.0):
            print(f"\n*** FOUND IT: {name} ***")
            break
    else:
        if test_store(name, func):
            print(f"\n*** FOUND IT: {name} ***")
            break

# Restore
print("\nRestoring from NVM...")
cmd(RESTORE)
time.sleep(0.3)
final = rd(0x21)
print(f"Final: 0x{final:04X}")

release()
print("\nDone.")
