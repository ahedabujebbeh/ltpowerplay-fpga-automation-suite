"""Check all responding devices and try to identify them"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c):
    h.write(c.encode())
    time.sleep(0.15)
    rx = h.getQueueStatus()
    r = h.read(rx) if rx else b''
    h.purge(3)
    return r.decode('ascii', errors='replace').strip()

def smbus_write(addr, reg, data):
    """Write byte to device"""
    return cmd(f'sS{addr<<1:02X}S{reg:02X}S{data:02X}pZ')

def smbus_write_reg(addr, reg):
    """Write register address only"""
    return cmd(f'sS{addr<<1:02X}S{reg:02X}pZ')

def smbus_read(addr):
    """Read byte from device (after writing reg)"""
    return cmd(f'sS{(addr<<1)|1:02X}RNpZ')

# Init
print("Init...")
for c in ['L012C14Z', 'B0000Z']:
    cmd(c)

print("\n=== Scan all devices that ACK ===")
ack_devices = []
for addr in range(0x08, 0x78):
    probe = cmd(f'sS{addr<<1:02X}pZ')
    if probe == '':  # ACK
        ack_devices.append(addr)
        print(f"  0x{addr:02X}: ACK")

print(f"\nFound {len(ack_devices)} devices")

# For each device, try reading some standard registers
print("\n=== Try reading from each device ===")
for addr in ack_devices:
    print(f"\nDevice 0x{addr:02X}:")
    cmd(f'a{addr:02X}b00Z')  # Set as target address
    
    # Try reading a few registers
    for reg in [0x00, 0x98, 0x99, 0xE7]:
        smbus_write_reg(addr, reg)
        data = smbus_read(addr)
        if data and data != 'FF' and 'N' not in data:
            print(f"    Reg 0x{reg:02X}: {data}")

# The LTC3888 has ARA (Alert Response Address) at 0x0C
# If we read from 0x0C after an alert, we get the alerting device address
print("\n=== Check Alert Response Address (0x0C) ===")
probe = cmd('sS18pZ')  # 0x0C << 1 = 0x18
print(f"  Probe 0x0C: '{probe}'")

# GLOBAL_ADDRESS for PMBus is 0x5A or 0x5B
print("\n=== Check PMBus global addresses ===")
for addr in [0x5A, 0x5B]:
    probe = cmd(f'sS{addr<<1:02X}pZ')
    print(f"  0x{addr:02X}: '{probe}' ({'ACK' if probe == '' else 'NACK'})")

# 0x5B might be SMBus Alert Response global
# Let's try: read from it to see if it returns device address
if cmd('sSB6pZ') == '':  # 0x5B << 1 = 0xB6
    print("\n  Reading from 0x5B (SMBus host):")
    cmd('sSB6pZ')  # Write
    data = cmd('sSB7RNpZ')  # Read (0x5B << 1 | 1 = 0xB7)
    print(f"    Data: {data}")

h.close()
print("\nDone")
