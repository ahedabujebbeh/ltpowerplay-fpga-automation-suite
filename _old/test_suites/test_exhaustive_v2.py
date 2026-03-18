"""
More careful exhaustive store test with proper reconnection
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

backend = None
dev = None

def get_backend():
    global backend
    if backend is None:
        backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
    return backend

def connect():
    global dev
    if dev is not None:
        release()
    
    dev = usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, backend=get_backend())
    if dev is None:
        raise Exception("Device not found")
    
    try:
        dev.reset()
        time.sleep(0.5)
    except:
        pass
    
    try:
        dev.set_configuration()
    except:
        pass
    
    try:
        usb.util.claim_interface(dev, 0)
    except:
        pass
    
    dev.set_interface_altsetting(interface=0, alternate_setting=2)
    time.sleep(0.2)
    
    # Flush any pending data
    try:
        dev.read(EP_IN, 64, timeout=100)
    except:
        pass
    
    return dev

def release():
    global dev
    if dev is not None:
        try:
            usb.util.release_interface(dev, 0)
        except:
            pass
        try:
            usb.util.dispose_resources(dev)
        except:
            pass
        dev = None

def send_recv(data, read_len=64, timeout=1000):
    """Send data and receive response"""
    global dev
    try:
        dev.write(EP_OUT, bytes(data), timeout=timeout)
        time.sleep(0.02)
        response = dev.read(EP_IN, read_len, timeout=timeout)
        return bytes(response)
    except usb.core.USBError as e:
        print(f"    USB Error: {e}")
        return None

def read_reg(reg, length=2):
    """Read a PMBus register"""
    data = [0x10, I2C_ADDR, 0x01, length, reg]
    resp = send_recv(data)
    if resp and len(resp) >= 2:
        if length == 2:
            return resp[0] | (resp[1] << 8)
        else:
            return resp[0]
    return None

def write_reg(reg, value, length=2):
    """Write a PMBus register"""
    if length == 2:
        low = value & 0xFF
        high = (value >> 8) & 0xFF
        data = [0x10, I2C_ADDR, 0x03, 0x00, reg, low, high]
    else:
        data = [0x10, I2C_ADDR, 0x02, 0x00, reg, value & 0xFF]
    return send_recv(data)

def send_command(cmd_reg, extra_data=None):
    """Send a PMBus send-byte command"""
    if extra_data:
        data = [0x10, I2C_ADDR, 0x01 + len(extra_data), 0x00, cmd_reg] + list(extra_data)
    else:
        data = [0x10, I2C_ADDR, 0x01, 0x00, cmd_reg]
    return send_recv(data)

# ============================================================

print("="*70)
print("EXHAUSTIVE STORE COMMAND TESTING")
print("="*70)

connect()

# Verify connection with multiple reads
print("\n[1] Verifying connection...")
for i in range(3):
    val = read_reg(0x21)  # VOUT_COMMAND
    print(f"    Read {i+1}: VOUT_COMMAND = 0x{val:04X}" if val else f"    Read {i+1}: Failed")
    time.sleep(0.1)

if val is None or val == 0x0010:
    print("\n    Connection seems unstable. Reconnecting...")
    release()
    time.sleep(1)
    connect()
    val = read_reg(0x21)
    print(f"    After reconnect: VOUT_COMMAND = 0x{val:04X}" if val else "    Still failing")

if val is None:
    print("Cannot read device. Exiting.")
    release()
    exit(1)

initial_val = val
print(f"\n    Initial value: 0x{initial_val:04X}")

# Use a clearly different test value
test_val = 0x01A0 if initial_val != 0x01A0 else 0x019F

print(f"\n[2] Writing test value 0x{test_val:04X} to RAM...")
write_reg(0x21, test_val)
time.sleep(0.1)

val = read_reg(0x21)
print(f"    After write: VOUT_COMMAND = 0x{val:04X}" if val else "    Failed to read")

if val != test_val:
    print(f"    ERROR: Write to RAM failed! Expected 0x{test_val:04X}, got 0x{val:04X if val else 0:04X}")
    print("    Cannot continue without working RAM write.")
    release()
    exit(1)

print("\n[3] Testing STORE command formats...\n")

# Key formats to try
store_tests = [
    # Standard PMBus STORE_USER_ALL (0x15)
    ("STORE_USER_ALL standard", [0x10, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("STORE_USER_ALL wr=2", [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x00]),
    ("STORE_USER_ALL with PAGE=0", None),  # Special: set page first
    
    # Different address formats
    ("8-bit address (0x28)", [0x10, 0x28, 0x01, 0x00, 0x15]),
    ("8-bit write addr (0x28)", [0x10, 0x28, 0x02, 0x00, 0x15, 0x00]),
    
    # Different USB commands
    ("USB CMD 0x11", [0x11, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB CMD 0x12", [0x12, I2C_ADDR, 0x01, 0x00, 0x15]),
    ("USB CMD 0x20", [0x20, I2C_ADDR, 0x01, 0x00, 0x15]),
    
    # MFR commands
    ("MFR STORE 0xF0", [0x10, I2C_ADDR, 0x01, 0x00, 0xF0]),
    ("MFR STORE 0xF1", [0x10, I2C_ADDR, 0x01, 0x00, 0xF1]),
    ("MFR STORE 0xFC", [0x10, I2C_ADDR, 0x01, 0x00, 0xFC]),
    
    # Extended packet formats
    ("Extended with CRC?", [0x10, I2C_ADDR, 0x02, 0x00, 0x15, 0x00]),
    ("Block protocol", [0x10, I2C_ADDR, 0x03, 0x00, 0x15, 0x01, 0x00]),
]

found_working = False

for name, packet in store_tests:
    # Re-write the test value to RAM
    write_reg(0x21, test_val)
    time.sleep(0.1)
    
    verify = read_reg(0x21)
    if verify != test_val:
        print(f"  {name}: SKIP - couldn't write to RAM")
        continue
    
    # Handle special cases
    if packet is None:
        # Set PAGE to 0 first
        write_reg(0x00, 0x00, length=1)
        time.sleep(0.05)
        packet = [0x10, I2C_ADDR, 0x01, 0x00, 0x15]
    
    # Send the STORE command
    resp = send_recv(packet)
    resp_hex = resp.hex() if resp else "None"
    
    # Wait for NVM write (can take up to 50-100ms)
    time.sleep(0.5)
    
    # Now do RESTORE_USER_ALL to test if it was stored
    restore_resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, 0x12])  # 0x12 = RESTORE_USER_ALL
    time.sleep(0.3)
    
    # Read the value after restore
    val_after = read_reg(0x21)
    
    stored = val_after == test_val
    status = "*** STORED! ***" if stored else f"NOT stored (got 0x{val_after:04X})"
    
    print(f"  {name}")
    print(f"    Packet: {[f'0x{b:02X}' for b in packet]}")
    print(f"    Response: {resp_hex}")
    print(f"    After RESTORE: {status}")
    print()
    
    if stored:
        found_working = True
        print(f"\n*** FOUND WORKING FORMAT! ***")
        print(f"Packet: {[f'0x{b:02X}' for b in packet]}")
        break

# Try one more thing: Maybe we need to write directly to NVM address range?
if not found_working:
    print("\n[4] Trying direct NVM register writes...")
    
    # Some devices have shadow NVM registers
    nvm_attempts = [
        ("STORE to 0x35 (USER_DATA_03)?", [0x10, I2C_ADDR, 0x05, 0x00, 0x35, test_val & 0xFF, (test_val >> 8) & 0xFF, 0x21, 0x00]),
        ("MFR NVM access 0xE0", [0x10, I2C_ADDR, 0x03, 0x00, 0xE0, 0x21, test_val & 0xFF]),
    ]
    
    for name, packet in nvm_attempts:
        write_reg(0x21, test_val)
        time.sleep(0.1)
        
        resp = send_recv(packet)
        resp_hex = resp.hex() if resp else "None"
        time.sleep(0.5)
        
        restore_resp = send_recv([0x10, I2C_ADDR, 0x01, 0x00, 0x12])
        time.sleep(0.3)
        
        val_after = read_reg(0x21)
        stored = val_after == test_val
        
        print(f"  {name}")
        print(f"    Response: {resp_hex}")
        print(f"    After RESTORE: {'STORED!' if stored else f'NOT stored (0x{val_after:04X})'}")
        print()

# Restore to initial value
print(f"\n[5] Restoring to initial value 0x{initial_val:04X}...")
write_reg(0x21, initial_val)
time.sleep(0.1)
final_val = read_reg(0x21)
print(f"    Final value: 0x{final_val:04X}" if final_val else "    Failed")

if not found_working:
    print("\n" + "="*70)
    print("CONCLUSION: No working STORE format found")
    print("="*70)
    print("""
The device acknowledges STORE commands but doesn't actually write to NVM.
This strongly suggests one of:

1. Hardware write-protect (WP pin) is enabled
2. The Com Bridge firmware doesn't fully support NVM writes
3. PowerUP uses a proprietary extension to the PMBus protocol

RECOMMENDED NEXT STEPS:
1. Check if there's a physical WP (write protect) pin on the SiC450
2. Use USB sniffer (USBPcap/Wireshark) to capture PowerUP traffic
3. Contact Vishay for Com Bridge API documentation
""")

release()
print("\nDone.")
