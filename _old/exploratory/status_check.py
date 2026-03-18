"""Check device status and protection"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.2)

def send(cmd, wait=0.15):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

def read_byte(reg):
    send(f'sSAAS{reg:02X}pZ')
    return send('sSABRNpZ')

def read_word(reg):
    send(f'sSAAS{reg:02X}pZ')
    return send('sSABRRNpZ')

# Init
print("Init...")
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

# Probe
probe = send('sSAApZ')
if 'N' in probe and probe != '':
    print(f"NACK! Response: {probe}")
    print("Please power cycle the device")
    h.close()
    exit(1)
print("Device responding")

print("\n=== Read multiple registers ===")
regs = [
    (0x00, 'PAGE'),
    (0x01, 'OPERATION'),
    (0x02, 'ON_OFF_CONFIG'),
    (0x10, 'WRITE_PROTECT'),
    (0x19, 'CAPABILITY'),
    (0x20, 'VOUT_MODE'),
    (0x78, 'STATUS_BYTE'),
    (0x79, 'STATUS_WORD'),
    (0x98, 'PMBUS_REVISION'),
]

print("Two-transaction read (write reg, then read):")
for reg, name in regs:
    resp = read_byte(reg)
    print(f"  0x{reg:02X} {name:18s}: '{resp}'")

# If everything returns FF, the device might be in some protected mode
# or the read isn't working at all

# Let's try writing a known value and reading it back
print("\n=== Write/Read test ===")
# Write PAGE = 0x01
print("Writing PAGE = 0x01...")
resp = send('sSAAS00S01pZ')
print(f"  Write result: '{resp}' (empty=ACK)")

# Read it back
print("Reading PAGE...")
resp = read_byte(0x00)
print(f"  PAGE value: '{resp}' (should be 01)")

# Write PAGE = 0x00
print("Writing PAGE = 0x00...")
send('sSAAS00S00pZ')
resp = read_byte(0x00)
print(f"  PAGE value: '{resp}' (should be 00)")

# Check if the FF is actually valid data
print("\n=== Is FF valid data or error? ===")
# If we read from a non-existent register, do we still get FF?
print("Reading non-standard registers:")
for reg in [0xFE, 0xFF, 0x50, 0x51]:
    resp = read_byte(reg)
    print(f"  0x{reg:02X}: '{resp}'")

# Try the combined command but look at response more carefully  
print("\n=== Combined read analysis ===")
# Write reg, restart, read - this should be proper SMBus read byte
cmd = 'sSAAS98rSABRpZ'  # R only, no N
resp = send(cmd, 0.3)
print(f"  {cmd}: '{resp}'")

cmd = 'sSAAS98rSABNpZ'  # N only (read with NACK)
resp = send(cmd, 0.3)
print(f"  {cmd}: '{resp}'")

h.close()
print("\nDone")
