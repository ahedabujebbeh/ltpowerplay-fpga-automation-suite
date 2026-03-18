"""
Try different packet structures for STORE command.

The issue might be that STORE_USER_ALL (0x15) is a "send byte" command
which requires a different I2C transaction structure than a register write.

In PMBus:
- Register write: START -> ADDR+W -> CMD -> DATA -> STOP
- Send byte:      START -> ADDR+W -> CMD -> STOP (no data)

The USB bridge might need a different command format for "send byte" vs "write byte".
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

def send_recv(data, wait_ms=20):
    dev.write(EP_OUT, bytes(data), timeout=1000)
    time.sleep(wait_ms / 1000.0)
    return bytes(dev.read(EP_IN, 64, timeout=1000))

def read_reg(reg):
    resp = send_recv([0x10, I2C_ADDR, 0x01, 0x02, reg])
    return resp[2] | (resp[3] << 8) if len(resp) >= 4 else None

def write_reg(reg, value):
    resp = send_recv([0x10, I2C_ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF])
    return resp[0] == 0x10 if resp else False

# ============================================================

print("="*70)
print("TESTING DIFFERENT STORE PACKET FORMATS")
print("="*70)

connect()

VALUE_A = 0x019F
VALUE_B = 0x01A5

def test_store_format(name, store_packet, wait_seconds=1.0):
    """Test a specific store packet format"""
    print(f"\n--- Testing: {name} ---")
    print(f"    Packet: {[f'0x{b:02X}' for b in store_packet]}")
    
    # Write VALUE_A
    write_reg(0x21, VALUE_A)
    time.sleep(0.1)
    check = read_reg(0x21)
    if check != VALUE_A:
        print(f"    [!] RAM write failed: 0x{check:04X}")
        return False
    
    # Send store
    try:
        resp = send_recv(store_packet, wait_ms=50)
        print(f"    Store response: {resp.hex()}")
    except Exception as e:
        print(f"    Store error: {e}")
        return False
    
    # Wait for NVM
    time.sleep(wait_seconds)
    
    # Write VALUE_B
    write_reg(0x21, VALUE_B)
    time.sleep(0.1)
    check = read_reg(0x21)
    if check != VALUE_B:
        print(f"    [!] Second RAM write failed: 0x{check:04X}")
        return False
    
    # Restore
    try:
        restore_resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, 0x12], wait_ms=50)
        print(f"    Restore response: {restore_resp.hex()}")
    except Exception as e:
        print(f"    Restore error: {e}")
        return False
    
    time.sleep(0.5)
    
    # Check
    final = read_reg(0x21)
    success = final == VALUE_A
    print(f"    Result: 0x{final:04X} - {'SUCCESS!' if success else 'FAILED'}")
    return success

# Try different formats
formats_to_try = [
    # Maybe wr_len needs to be 0 for send-byte?
    ("wr_len=0, rd_len=0", [0x10, I2C_ADDR, 0x00, 0x00, 0x15]),
    
    # Maybe wr_len=1, rd_len=0 but without the reg byte?
    ("wr_len=0 short", [0x10, I2C_ADDR, 0x00, 0x00]),
    
    # Try with 8-bit I2C write address (0x14 << 1 = 0x28)
    ("8-bit addr (0x28)", [0x10, 0x28, 0x01, 0x00, 0x15]),
    
    # Maybe the bridge uses different commands for different transaction types
    ("USB CMD 0x11", [0x11, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB CMD 0x11 wr=0", [0x11, I2C_ADDR, 0x00, 0x00, 0x15]),
    ("USB CMD 0x12", [0x12, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB CMD 0x13", [0x13, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB CMD 0x14", [0x14, I2C_ADDR, 0x01, 0x00, 0x15]),
    
    # Maybe needs to include length byte?
    ("With length byte 0", [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x00]),
    ("With length byte 1", [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x01]),
    
    # Block write format?
    ("Block write", [0x10, I2C_ADDR, 0x03, 0x00, 0x15, 0x00, 0x00]),
    
    # Raw SMBus command bytes?
    ("Raw 3-byte", [I2C_ADDR, 0x15, 0x00]),
    ("Raw 2-byte", [I2C_ADDR, 0x15]),
    
    # Maybe 0x20 is the "execute command" USB opcode?
    ("USB CMD 0x20", [0x20, I2C_ADDR, 0x15]),
    ("USB CMD 0x20 long", [0x20, I2C_ADDR, 0x01, 0x00, 0x15]),
    
    # Try wrapping in a different structure
    ("Wrapped 1", [0x10, I2C_ADDR, 0x01, 0x01, 0x15]),  # rd_len=1
    ("Wrapped 2", [0x10, I2C_ADDR, 0x01, 0x02, 0x15]),  # rd_len=2
    
    # MFR specific commands
    ("MFR 0xF0", [0x10, I2C_ADDR, 0x01, 0x00, 0xF0]),
    ("MFR 0xFC", [0x10, I2C_ADDR, 0x01, 0x00, 0xFC]),
    ("MFR 0xFE", [0x10, I2C_ADDR, 0x01, 0x00, 0xFE]),
]

found = False
for name, packet in formats_to_try:
    if test_store_format(name, packet):
        print("\n" + "="*70)
        print(f"FOUND WORKING FORMAT: {name}")
        print(f"Packet: {[f'0x{b:02X}' for b in packet]}")
        print("="*70)
        found = True
        break
    
    # Reset to known state
    write_reg(0x21, 0x019A)
    time.sleep(0.2)

if not found:
    print("\n" + "="*70)
    print("NO WORKING FORMAT FOUND")
    print("="*70)
    print("""
All tested formats failed to store to NVM.
This strongly suggests the NVM is write-protected at hardware level,
or the Com Bridge doesn't support NVM write operations.

RECOMMENDED: Capture USB traffic from PowerUP software to see
how it sends the STORE command.
""")

# Final cleanup
write_reg(0x21, 0x019A)

release()
print("\nDone.")
