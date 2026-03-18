"""
AGGRESSIVE NVM STORE ATTACK - Try everything we can think of!
"""
import usb.core
import usb.backend.libusb1
import time
import sys

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if not dev:
    print("ERROR: Device not found!")
    sys.exit(1)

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

def read_reg(reg, length=2):
    resp = send_recv([0x10, ADDR, 0x01, length, reg])
    if resp and len(resp) >= 2 + length and resp[1] == 0x00:
        if length == 1:
            return resp[2]
        return resp[2] | (resp[3] << 8)
    return None

def write_reg(reg, value, length=2):
    if length == 1:
        cmd = [0x10, ADDR, 0x02, 0x00, reg, value & 0xFF]
    else:
        cmd = [0x10, ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    return send_recv(cmd)

def send_byte(reg):
    return send_recv([0x10, ADDR, 0x01, 0x00, reg])

def restore():
    send_byte(0x16)
    time.sleep(0.2)

def read_vout():
    v = read_reg(0x21)
    return v if v else 0

TEST_VOUT = 0x0200  # 1.0V

print("="*60)
print("AGGRESSIVE NVM STORE ATTACK")
print("="*60)

initial = read_vout()
print(f"\nInitial VOUT (from NVM): 0x{initial:04X}")

success = False

# ============================================================
# APPROACH 1: Try EEPROM PASSWORD unlock
# The config file has EEPROM_PASSWORD field!
# ============================================================
print("\n[1] Trying EEPROM PASSWORD unlock sequences...")

write_reg(0x21, TEST_VOUT)

# Common passwords/unlock codes
passwords = [0x0000, 0xFFFF, 0x1234, 0xABCD, 0x5A5A, 0xA5A5, 0x00FF, 0xFF00]
# MFR registers that might be password registers
pwd_regs = [0xD0, 0xD1, 0xE0, 0xE1, 0xF0, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xFF]

for pwd in passwords:
    for reg in pwd_regs:
        write_reg(reg, pwd)
    # Try store after each password
    send_byte(0x15)
    time.sleep(0.1)

time.sleep(0.3)
restore()
if read_vout() == TEST_VOUT:
    print("*** PASSWORD UNLOCK WORKED! ***")
    success = True

# ============================================================
# APPROACH 2: Try sending STORE via GROUP COMMAND (address 0x00)
# ============================================================
if not success:
    print("\n[2] Trying GROUP COMMAND (broadcast address 0x00)...")
    write_reg(0x21, TEST_VOUT)
    
    # PMBus group command uses address 0x00
    for addr in [0x00, 0x7C, 0x5A]:  # Broadcast and common PMBus addresses
        send_recv([0x10, addr, 0x01, 0x00, 0x15])
        time.sleep(0.2)
    
    restore()
    if read_vout() == TEST_VOUT:
        print(f"*** GROUP COMMAND WORKED! ***")
        success = True

# ============================================================
# APPROACH 3: Write ALL registers from config, then STORE
# Maybe device needs complete config before store
# ============================================================
if not success:
    print("\n[3] Writing full config then STORE...")
    
    # Key registers from the .sicConfig file
    config_regs = {
        0x00: 0x00,      # PAGE
        0x01: 0x88,      # OPERATION
        0x02: 0x1F,      # ON_OFF_CONFIG
        0x10: 0x00,      # WRITE_PROTECT
        0x20: 0x17,      # VOUT_MODE
        0x21: TEST_VOUT, # VOUT_COMMAND - our test value
        0x24: 0x01A4,    # VOUT_MAX
    }
    
    for reg, val in config_regs.items():
        if reg in [0x00, 0x01, 0x02, 0x10, 0x20]:
            write_reg(reg, val, 1)
        else:
            write_reg(reg, val, 2)
        time.sleep(0.02)
    
    # Now try store
    time.sleep(0.1)
    send_byte(0x15)
    time.sleep(0.5)
    
    restore()
    if read_vout() == TEST_VOUT:
        print("*** FULL CONFIG + STORE WORKED! ***")
        success = True

# ============================================================
# APPROACH 4: Try MFR-specific STORE commands (0xD0-0xFF range)
# ============================================================
if not success:
    print("\n[4] Scanning MFR-specific commands for STORE...")
    write_reg(0x21, TEST_VOUT)
    
    # Try each MFR command as potential STORE
    for cmd in range(0xD0, 0x100):
        try:
            resp = send_byte(cmd)
            time.sleep(0.05)
        except:
            pass
    
    time.sleep(0.3)
    restore()
    if read_vout() == TEST_VOUT:
        print("*** MFR COMMAND FOUND! ***")
        success = True

# ============================================================
# APPROACH 5: Try STORE with different wr_len and extra bytes
# Maybe it needs a "commit" byte
# ============================================================
if not success:
    print("\n[5] Trying STORE with various data payloads...")
    
    payloads = [
        [0x10, ADDR, 0x01, 0x00, 0x15],              # send-byte
        [0x10, ADDR, 0x02, 0x00, 0x15, 0x00],        # +1 byte (0)
        [0x10, ADDR, 0x02, 0x00, 0x15, 0x01],        # +1 byte (1) 
        [0x10, ADDR, 0x02, 0x00, 0x15, 0xFF],        # +1 byte (FF)
        [0x10, ADDR, 0x03, 0x00, 0x15, 0x00, 0x00],  # +2 bytes
        [0x10, ADDR, 0x03, 0x00, 0x15, 0x01, 0x00],  # +2 bytes with flag
        [0x10, ADDR, 0x03, 0x00, 0x15, 0xFF, 0xFF],  # +2 bytes max
        [0x10, ADDR, 0x03, 0x00, 0x15, ADDR, 0x00],  # +address as data
    ]
    
    for payload in payloads:
        write_reg(0x21, TEST_VOUT)
        time.sleep(0.05)
        resp = send_recv(payload)
        time.sleep(0.3)
        restore()
        v = read_vout()
        if v == TEST_VOUT:
            print(f"*** PAYLOAD WORKED: {payload} ***")
            success = True
            break

# ============================================================
# APPROACH 6: Try STORE_DEFAULT_ALL then STORE_USER_ALL
# ============================================================
if not success:
    print("\n[6] Trying STORE_DEFAULT + STORE_USER sequence...")
    write_reg(0x21, TEST_VOUT)
    
    send_byte(0x11)  # STORE_DEFAULT_ALL
    time.sleep(0.3)
    send_byte(0x15)  # STORE_USER_ALL
    time.sleep(0.3)
    
    restore()
    if read_vout() == TEST_VOUT:
        print("*** STORE_DEFAULT + STORE_USER WORKED! ***")
        success = True

# ============================================================
# APPROACH 7: Try CLEAR_FAULTS before STORE
# ============================================================
if not success:
    print("\n[7] Trying CLEAR_FAULTS then STORE...")
    write_reg(0x21, TEST_VOUT)
    
    send_byte(0x03)  # CLEAR_FAULTS
    time.sleep(0.1)
    send_byte(0x15)  # STORE_USER_ALL
    time.sleep(0.5)
    
    restore()
    if read_vout() == TEST_VOUT:
        print("*** CLEAR_FAULTS + STORE WORKED! ***")
        success = True

# ============================================================
# APPROACH 8: Try different USB commands with STORE
# ============================================================
if not success:
    print("\n[8] Trying different USB command bytes with STORE...")
    
    for usb_cmd in range(0x10, 0x40):
        write_reg(0x21, TEST_VOUT)
        time.sleep(0.02)
        
        # Try various packet formats with this USB command
        packets = [
            [usb_cmd, ADDR, 0x15],
            [usb_cmd, ADDR, 0x01, 0x00, 0x15],
            [usb_cmd, ADDR, 0x00, 0x00, 0x15],
        ]
        
        for pkt in packets:
            try:
                send_recv(pkt, 100)
            except:
                pass
            time.sleep(0.05)
        
        time.sleep(0.1)
        restore()
        if read_vout() == TEST_VOUT:
            print(f"*** USB CMD 0x{usb_cmd:02X} WORKED! ***")
            success = True
            break

# ============================================================
# APPROACH 9: Try PAGE-specific STORE
# ============================================================
if not success:
    print("\n[9] Trying PAGE-specific STORE...")
    
    for page in [0x00, 0x01, 0xFF]:
        write_reg(0x00, page, 1)  # Set PAGE
        time.sleep(0.02)
        write_reg(0x21, TEST_VOUT)
        time.sleep(0.02)
        
        # STORE with page in data
        send_recv([0x10, ADDR, 0x02, 0x00, 0x15, page])
        time.sleep(0.3)
        
        write_reg(0x00, 0x00, 1)  # Reset PAGE
        restore()
        if read_vout() == TEST_VOUT:
            print(f"*** PAGE {page} STORE WORKED! ***")
            success = True
            break

# ============================================================
# APPROACH 10: Try repeated STORE commands
# ============================================================
if not success:
    print("\n[10] Trying repeated STORE commands...")
    write_reg(0x21, TEST_VOUT)
    
    for i in range(10):
        send_byte(0x15)
        time.sleep(0.1)
    
    time.sleep(0.5)
    restore()
    if read_vout() == TEST_VOUT:
        print("*** REPEATED STORE WORKED! ***")
        success = True

# ============================================================
# FINAL RESULT
# ============================================================
print("\n" + "="*60)
print("FINAL RESULT")
print("="*60)

restore()
final = read_vout()
print(f"NVM Value: 0x{final:04X} ({final/512:.3f}V)")

if success:
    print("\n*** SUCCESS! Found working STORE method! ***")
else:
    print(f"\nStill showing original value 0x{initial:04X}")
    print("Need USB capture to see what PowerUP sends differently.")
