"""
Try to find the correct USB command for NVM STORE by testing
different I2C transaction types that the VCB might support.

The VCB seems to have different USB commands:
- 0x10: Standard PMBus read/write
- 0x11: Returns some kind of status info
- 0x12: Returns device list/scan info

Maybe there's a special command for "write without read" or "send-byte" 
that triggers actual NVM writes.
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
        return resp[2] | (resp[3] << 8)
    return None

def write_vout(v):
    raw = int(v * 512)
    send_recv([0x10, ADDR, 0x03, 0x00, 0x21, raw & 0xFF, (raw >> 8) & 0xFF])

def restore():
    send_recv([0x10, ADDR, 0x01, 0x00, 0x16])
    time.sleep(0.2)

print("=== VCB USB Command Deep Analysis ===\n")

print(f"Initial VOUT: 0x{read_vout():04X}")

# Write test value
write_vout(1.0)
print(f"After write 1.0V: 0x{read_vout():04X}")

print("\n--- Testing USB 0x10 packet variations ---")
# The standard PMBus uses different transaction types
# wr_len=0: Send-byte (just address+command)
# wr_len=1: write-byte (address+command+1byte)
# wr_len=2: write-word (address+command+2bytes)
# rd_len: how many bytes to read back

# Our current format: [0x10, ADDR, wr_len, rd_len, REG, data...]
# Maybe the VCB interprets 0x15 differently when there's NO read

for wr_len in range(0, 5):
    for rd_len in range(0, 3):
        packet = [0x10, ADDR, wr_len, rd_len, 0x15]
        # Add dummy data bytes if wr_len > 1
        for i in range(max(0, wr_len - 1)):
            packet.append(0x00)
        
        try:
            resp = send_recv(packet, 200)
            status = resp[1] if len(resp) > 1 else -1
            if status == 0x00:  # Success
                print(f"  wr={wr_len} rd={rd_len}: {packet} -> SUCCESS {resp}")
        except:
            pass
        time.sleep(0.05)

# Check if store worked
restore()
v = read_vout()
print(f"\nAfter wr_len/rd_len scan + RESTORE: 0x{v:04X}")

print("\n--- Testing longer packets (might need more data) ---")
write_vout(1.0)

# Maybe STORE needs all register data included?
long_packets = [
    # Just STORE command with various byte counts
    [0x10, ADDR, 0x00, 0x00, 0x15],
    [0x10, ADDR, 0x01, 0x01, 0x15],
    [0x10, ADDR, 0x04, 0x00, 0x15, 0x00, 0x00, 0x00],
    [0x10, ADDR, 0x05, 0x00, 0x15, 0x00, 0x00, 0x00, 0x00],
    # With a "confirm" byte?
    [0x10, ADDR, 0x02, 0x00, 0x15, 0x01],
    [0x10, ADDR, 0x02, 0x00, 0x15, 0xFF],
    [0x10, ADDR, 0x03, 0x00, 0x15, 0x00, 0x01],
]

for packet in long_packets:
    try:
        resp = send_recv(packet, 200)
        print(f"  {packet} -> {resp}")
    except Exception as e:
        print(f"  {packet} -> Error: {e}")
    time.sleep(0.1)

restore()
v = read_vout()
print(f"\nAfter long packets + RESTORE: 0x{v:04X}")

print("\n--- Testing PMBus block write format ---")
write_vout(1.0)

# PMBus block write: [addr, cmd, length, data...]
# Maybe the VCB wants this format?
block_writes = [
    # Block write format where first data byte is length
    [0x10, ADDR, 0x02, 0x00, 0x15, 0x00],  # block write with length=0
    [0x10, ADDR, 0x03, 0x00, 0x15, 0x01, 0x00],  # block with 1 byte
]

for packet in block_writes:
    resp = send_recv(packet, 200)
    print(f"  {packet} -> {resp}")
    time.sleep(0.1)

restore()
v = read_vout()
print(f"\nAfter block write tests + RESTORE: 0x{v:04X}")

print("\n--- Testing I2C repeated start / restart ---")
write_vout(1.0)

# Some I2C bridges use different commands for repeated start
# Maybe there's a "raw I2C" mode?
raw_i2c_tests = [
    # Raw I2C write: [start, addr, data, stop]
    [0x20, ADDR << 1, 0x15],  # Write mode address
    [0x21, ADDR, 0x15],
    [0x30, ADDR, 0x15],
]

for packet in raw_i2c_tests:
    try:
        resp = send_recv(packet, 200)
        print(f"  {packet} -> {resp}")
    except:
        pass
    time.sleep(0.1)

restore()
v = read_vout()
print(f"\nAfter raw I2C tests + RESTORE: 0x{v:04X}")

print("\n--- Final summary ---")
v = read_vout()
print(f"Current NVM value: 0x{v:04X} ({v/512:.3f}V)")
print("If this is still 0x019A (0.8V), the STORE still isn't working via USB commands.")
print("\nRecommendation: Use PowerUP application for NVM STORE operations.")
