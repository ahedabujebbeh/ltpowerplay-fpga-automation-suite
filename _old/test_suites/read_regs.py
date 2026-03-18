"""Test multiple registers and validate communication"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.1)

def send(cmd, wait=0.15):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    resp = h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''
    return resp

def smbus_read_byte(reg):
    """Two-transaction SMBus read byte"""
    send(f'sSAAS{reg:02X}pZ')  # Write register
    return send('sSABRpZ')      # Read 1 byte

def smbus_read_word(reg):
    """Two-transaction SMBus read word (2 bytes)"""
    send(f'sSAAS{reg:02X}pZ')  # Write register
    return send('sSABRRpZ')     # Read 2 bytes

# Init
print("Initializing...")
for cmd in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

# Set PAGE = 0
send('sSAAS00S00pZ')

print("\n=== Reading key LTC3888 registers ===")
regs = [
    (0x98, 'PMBUS_REVISION', 'byte', '0x22 for PMBus 1.2'),
    (0x99, 'MFR_ID', 'block', 'Should be "LTC"'),
    (0x9A, 'MFR_MODEL', 'block', 'Should be "LTC3888"'),
    (0xE7, 'MFR_SPECIAL_ID', 'word', 'LTC3888 = 0x4800'),
    (0x00, 'PAGE', 'byte', 'Current page'),
    (0x20, 'VOUT_MODE', 'byte', 'Voltage mode'),
    (0x8B, 'READ_VOUT', 'word', 'Output voltage'),
    (0x8C, 'READ_IOUT', 'word', 'Output current'),
    (0x19, 'CAPABILITY', 'byte', 'SMBus capability'),
]

for reg, name, typ, desc in regs:
    if typ == 'byte':
        resp = smbus_read_byte(reg)
    else:
        resp = smbus_read_word(reg)
    print(f"  0x{reg:02X} {name:20s}: '{resp}' ({desc})")

print("\n=== Check if all reads return same value ===")
values = set()
for reg in range(0x00, 0x10):
    resp = smbus_read_byte(reg)
    values.add(resp)
if len(values) == 1:
    print(f"  WARNING: All registers return same value: {values}")
else:
    print(f"  Good - different values returned: {values}")

print("\n=== Try different I2C addresses ===")
# Maybe the device is at a different address?
for addr in [0x54, 0x55, 0x56, 0x57, 0x5A, 0x5B]:
    # Probe
    probe = send(f'sS{addr<<1:02X}pZ')
    if probe == '':  # ACK
        # Try read
        send(f'a{addr:02X}b00Z')  # Set address
        send(f'sS{addr<<1:02X}S98pZ')  # Write reg 0x98
        resp = send(f'sS{(addr<<1)|1:02X}RpZ')  # Read
        print(f"  0x{addr:02X}: ACK, PMBUS_REV={resp}")
    else:
        print(f"  0x{addr:02X}: NACK")

h.close()
print('\nDone')
