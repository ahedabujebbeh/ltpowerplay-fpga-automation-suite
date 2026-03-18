"""
TEST THE DISCOVERED STORE COMMAND FROM POWERUP!
PowerUP sends: [0x10, 0x14, 0x02, 0x00, 0x15, 0x6D]
The 0x6D byte is the key!
"""
import usb.core
import usb.backend.libusb1
import time

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if not dev:
    print("ERROR: Device not found! Please replug USB cable.")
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

def read_reg(reg, length=2):
    r = send([0x10, ADDR, 0x01, length, reg])
    if r and len(r) >= 2 + length and r[1] == 0x00:
        if length == 1:
            return r[2]
        return r[2] | (r[3] << 8)
    return None

def write_reg(reg, value, length=2):
    if length == 1:
        cmd = [0x10, ADDR, 0x02, 0x00, reg, value & 0xFF]
    else:
        cmd = [0x10, ADDR, 0x03, 0x00, reg, value & 0xFF, (value >> 8) & 0xFF]
    return send(cmd)

def restore():
    send([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print("="*60)
print("TESTING POWERUP'S STORE COMMAND")
print("="*60)

# Read current NVM value
restore()
initial = read_reg(0x21)
print(f"\nCurrent NVM VOUT: 0x{initial:04X} ({initial/512:.3f}V)")

# Set a test value
TEST_VOUT = 0x0200 if initial != 0x0200 else 0x0220  # Use different value
print(f"Setting test VOUT: 0x{TEST_VOUT:04X} ({TEST_VOUT/512:.3f}V)")
write_reg(0x21, TEST_VOUT)

# Verify it was written to RAM
current = read_reg(0x21)
print(f"Current RAM VOUT: 0x{current:04X}")

# NOW USE THE CORRECT STORE COMMAND!
print("\n*** Sending PowerUP's STORE command: [10 14 02 00 15 6D] ***")
store_cmd = [0x10, ADDR, 0x02, 0x00, 0x15, 0x6D]
resp = send(store_cmd)
print(f"Response: {resp}")

# Wait for EEPROM write
print("Waiting 2 seconds for EEPROM write...")
time.sleep(2.0)

# Now RESTORE and check
print("\nRestoring from NVM...")
restore()
time.sleep(0.5)

final = read_reg(0x21)
print(f"\n*** RESULT: NVM VOUT = 0x{final:04X} ({final/512:.3f}V) ***")

if final == TEST_VOUT:
    print("\n" + "="*60)
    print("🎉🎉🎉 SUCCESS! NVM PROGRAMMING WORKS! 🎉🎉🎉")
    print("="*60)
    print(f"\nThe secret was the 0x6D byte!")
    print(f"STORE command: [0x10, 0x14, 0x02, 0x00, 0x15, 0x6D]")
else:
    print(f"\nStill showing original: 0x{initial:04X}")
    print("The 0x6D might need additional context...")
