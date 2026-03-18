"""
Last-ditch effort to find the STORE command format.

Let me try EVERYTHING - every possible packet structure for STORE_USER_ALL.
The device might expect a very specific format.
"""

import usb.core
import usb.util
import time

VENDOR_ID = 0x205F
PRODUCT_ID = 0x0001
EP_OUT = 0x02
EP_IN = 0x81
I2C_ADDR = 0x14

def connect():
    import usb.backend.libusb1
    backend = usb.backend.libusb1.get_backend(
        find_library=lambda x: r"C:\Users\aabujebbeh\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\libusb\_platform\windows\x86_64\libusb-1.0.dll"
    )
    dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, backend=backend)
    if dev is None:
        raise Exception("Device not found")
    
    dev.reset()
    time.sleep(0.5)
    dev.set_configuration()
    usb.util.claim_interface(dev, 0)
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
    time.sleep(0.1)
    return dev

def release(dev):
    try:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)
    except:
        pass

def send_recv(dev, data, read_len=64):
    """Send data and receive response"""
    try:
        dev.write(EP_OUT, bytes(data), timeout=1000)
        time.sleep(0.02)
        response = dev.read(EP_IN, read_len, timeout=1000)
        return bytes(response)
    except usb.core.USBError as e:
        return None

def read_vout_command(dev):
    """Read VOUT_COMMAND register"""
    # Known working: [0x10, addr, 0x01, 0x02, 0x21]
    data = [0x10, I2C_ADDR, 0x01, 0x02, 0x21]
    resp = send_recv(dev, data)
    if resp and len(resp) >= 3:
        val = resp[0] | (resp[1] << 8)
        return val
    return None

def write_vout_command(dev, value):
    """Write VOUT_COMMAND register"""
    low = value & 0xFF
    high = (value >> 8) & 0xFF
    # Known working: [0x10, addr, 0x03, 0x00, 0x21, low, high]
    data = [0x10, I2C_ADDR, 0x03, 0x00, 0x21, low, high]
    resp = send_recv(dev, data)
    return resp

# ============================================================
# TRY EVERY POSSIBLE STORE COMMAND FORMAT
# ============================================================

print("="*70)
print("EXHAUSTIVE STORE COMMAND TESTING")
print("="*70)

dev = connect()

# First, verify we can read/write
print("\n[1] Initial read...")
val = read_vout_command(dev)
print(f"    VOUT_COMMAND = 0x{val:04X}" if val else "    Failed to read")

# Write a test value to RAM
test_val = 0x01A0  # Different from factory 0x019A
print(f"\n[2] Write test value 0x{test_val:04X} to RAM...")
write_vout_command(dev, test_val)
time.sleep(0.1)

# Verify write
val = read_vout_command(dev)
print(f"    VOUT_COMMAND = 0x{val:04X}" if val else "    Failed to read")

if val != test_val:
    print("    WARNING: RAM write didn't work!")
    release(dev)
    exit(1)

print("\n[3] Now trying EVERY possible STORE packet format...\n")

# All the formats to try
store_formats = []

# Format variations with CMD 0x10
for wr_len in [0, 1, 2, 3, 4]:
    for rd_len in [0, 1, 2]:
        # Standard STORE_USER_ALL (0x15)
        store_formats.append(([0x10, I2C_ADDR, wr_len, rd_len, 0x15], f"CMD=0x10, wr={wr_len}, rd={rd_len}, reg=0x15"))
        
        # With 8-bit address
        store_formats.append(([0x10, 0x28, wr_len, rd_len, 0x15], f"CMD=0x10, addr8=0x28, wr={wr_len}, rd={rd_len}"))
        
        # With extra byte (sometimes needed for send-byte commands)
        store_formats.append(([0x10, I2C_ADDR, wr_len, rd_len, 0x15, 0x00], f"CMD=0x10, wr={wr_len}, rd={rd_len}, +0x00"))

# Different USB command bytes
for cmd in [0x11, 0x12, 0x13, 0x14, 0x15, 0x20, 0x30]:
    store_formats.append(([cmd, I2C_ADDR, 0x01, 0x00, 0x15], f"CMD=0x{cmd:02X}, standard format"))
    store_formats.append(([cmd, I2C_ADDR, 0x15], f"CMD=0x{cmd:02X}, short (addr+reg)"))

# Raw I2C write format (some bridges use this)
# Just the command byte after address
store_formats.append(([I2C_ADDR, 0x15], f"Raw: addr7+reg"))
store_formats.append(([0x28, 0x15], f"Raw: addr8+reg"))

# Try as if STORE needs no address/params
store_formats.append(([0x15], f"Just 0x15"))
store_formats.append(([0x10, 0x15], f"CMD + 0x15"))

# Block write format (sometimes STORE needs this)
store_formats.append(([0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x00], f"Block write format"))
store_formats.append(([0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x01], f"Block write with 0x01"))

# MFR specific store command (some Vishay devices use this)
for mfr_cmd in [0xF0, 0xF1, 0xF2, 0xF3, 0xFC, 0xFD, 0xFE]:
    store_formats.append(([0x10, I2C_ADDR, 0x01, 0x00, mfr_cmd], f"MFR CMD 0x{mfr_cmd:02X}"))

# Now test each format
working_formats = []

for packet, desc in store_formats:
    # Re-write the test value
    write_vout_command(dev, test_val)
    time.sleep(0.05)
    
    # Try the STORE
    resp = send_recv(dev, packet)
    resp_hex = resp.hex() if resp else "None"
    
    # Wait for potential NVM write
    time.sleep(0.3)
    
    # Try RESTORE_USER_ALL to verify
    restore_pkt = [0x10, I2C_ADDR, 0x01, 0x00, 0x12]  # 0x12 = RESTORE_USER_ALL
    restore_resp = send_recv(dev, restore_pkt)
    time.sleep(0.2)
    
    # Read value after restore
    val_after = read_vout_command(dev)
    
    status = "STORED!" if val_after == test_val else "failed"
    if val_after == test_val:
        working_formats.append((packet, desc))
    
    print(f"  {desc}")
    print(f"    Packet: {[f'0x{b:02X}' for b in packet]}")
    print(f"    Response: {resp_hex}")
    print(f"    After RESTORE: 0x{val_after:04X if val_after else 0:04X} - {status}")
    print()

# Restore factory value
print("\n[4] Restoring factory value 0x019A...")
write_vout_command(dev, 0x019A)
time.sleep(0.1)

if working_formats:
    print("\n" + "="*70)
    print("SUCCESS! Found working STORE format(s):")
    print("="*70)
    for pkt, desc in working_formats:
        print(f"  {desc}")
        print(f"  Packet: {[f'0x{b:02X}' for b in pkt]}")
else:
    print("\n" + "="*70)
    print("No working STORE format found.")
    print("="*70)
    print("\nThis strongly suggests:")
    print("1. The NVM might be hardware write-protected")
    print("2. PowerUP uses a completely different protocol layer")
    print("3. There's a proprietary unlock sequence not in PMBus spec")
    print("\nRECOMMENDATION: Capture USB traffic from PowerUP software")

release(dev)
print("\nDone.")
