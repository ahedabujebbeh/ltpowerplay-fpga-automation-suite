"""Try exact sequence from capture and proper SMBus read"""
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

print("=== Full LTPowerPlay init ===")

# Exact sequence from capture
cmds = [
    'L012C14Z',      # I2C 100kHz
    'a55b01Z',       # Addr 0x55, bus 1  
    'bD1Z',          # Bus mode
    'a55b00Z',       # Addr 0x55, bus 0
    'B0000Z',        # Bus config
]
for cmd in cmds:
    r = send(cmd)
    print(f"  {cmd}: '{r}'")

# Now write the PAGE commands exactly as captured
print("\n=== Write commands from capture ===")

# These write 3 bytes: command(0x00), data(0x00/0x01), PEC
# But wait - the PEC (0xCF, 0xC8) seems off for standard CRC-8
# Let's try without PEC first

print("Write PAGE=0 without PEC:")
resp = send('sSAAS00S00pZ')  
print(f"  sSAAS00S00pZ: '{resp}'")

print("\nWrite PAGE=1 without PEC:")
resp = send('sSAAS00S01pZ')
print(f"  sSAAS00S01pZ: '{resp}'")

print("\n=== Try SMBus Read Byte format ===")
# SMBus Read Byte: S Addr+W Command Sr Addr+R Data NACK P
# In this protocol maybe: s S<addr+W> S<cmd> r S<addr+R> R N p Z

# PMBUS_REVISION (0x98) - should return 0x22 for PMBus 1.2
print("Read PMBUS_REVISION (0x98):")

# Variation A: standard SMBus read byte
cmd = 'sSAAS98rSABRNpZ'  # Write 0x98, Restart, Read addr, Read 1 byte with NACK
resp = send(cmd, 0.3)
print(f"  A: {cmd}: '{resp}'")

# Variation B: two separate transactions 
resp = send('sSAAS98pZ')  # Write command
resp2 = send('sSABRNpZ')  # Read
print(f"  B: Write then Read: write='{resp}' read='{resp2}'")

# Variation C: Use lowercase for restart
cmd = 'sSAAS98rsABRNpZ'  
resp = send(cmd, 0.3)
print(f"  C: {cmd}: '{resp}'")

# Let's see what the actual read byte response looks like
print("\n=== Raw read test ===")
h.purge(3)
h.write(b'sSAAS98pZ')  # Write register address
time.sleep(0.2)
rx = h.getQueueStatus()
data = h.read(rx) if rx else b''
print(f"After write: queue={rx}, data={data!r}")

h.purge(3)
h.write(b'sSABRpZ')  # Read 1 byte
time.sleep(0.2)
rx = h.getQueueStatus()
data = h.read(rx) if rx else b''
print(f"After read: queue={rx}, data={data!r}")

# Try a different SMBus command - maybe CAPABILITY (0x19)
print("\n=== Read CAPABILITY (0x19) - should be single byte ===")
resp = send('sSAAS19pZ')  # Write
resp2 = send('sSABRpZ')   # Read
print(f"  CAPABILITY: write='{resp}' read='{resp2}'")

# Try block read format
print("\n=== Block read test ===")
# Write command, restart, read addr, then read count byte + data
resp = send('sSAASE7rSABRRRRpZ', 0.3)  # Read 4 bytes
print(f"  Block (4 bytes): '{resp}'")

# Check if reads work with 'r' as the read command
print("\n=== Test 'r' vs 'R' ===")
resp1 = send('sSAAS98pZ')
resp2 = send('sSABrpZ')  # lowercase r
print(f"  lowercase r: write='{resp1}' read='{resp2}'")

h.close()
print('\nDone')
