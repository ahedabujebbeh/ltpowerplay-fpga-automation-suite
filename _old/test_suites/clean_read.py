"""Clean read test - try to understand the exact read protocol"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(1000, 1000)  # Longer timeout
h.purge(3)
time.sleep(0.2)

def send(cmd, wait=0.3):
    h.purge(3)
    if isinstance(cmd, str):
        cmd = cmd.encode()
    h.write(cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Initialize
print("=== Initialize ===")
print(f"L012C14Z: '{send('L012C14Z')}'")
print(f"a55b00Z: '{send('a55b00Z')}'")
print(f"B0000Z: '{send('B0000Z')}'")

# Confirm we can write
print("\n=== Confirm writes work ===")
print(f"Write PAGE=0: '{send('sSAAS00S00pZ')}'")

# Now focus on reading
print("\n=== Read experiments ===")

# The device at 0x55 should respond to SMBus read byte:
# Start, WriteAddr(0xAA), Command(0x98), Restart, ReadAddr(0xAB), ReadByte, NACK, Stop

# Hypothesis: 'r' triggers restart, 'R' reads with ACK, 'N' reads with NACK
# But we're getting 'NN' response which means NACKs

# Maybe the firmware expects the whole read in one command
# Let's try different interpretations:

test_cmds = [
    # Standard SMBus read byte attempt
    'sSAAS98rSABNpZ',     # Write, restart, read addr, NACK read, stop
    'sSAAS98rsABNpZ',     # lowercase rs
    'sSAAS98rSABRNpZ',    # R then N
    
    # Maybe read doesn't need restart for this protocol?
    'sSABRNpZ',           # Just read with NACK (after setting reg)
    
    # Try with the exact capture pattern but for read
    # From capture we have: sSAAS00S00SCFpZ (write with PEC)
    # For read maybe: sSAAS98rSABR[data]pZ returns data in place of R?
    
    # Try reading CAPABILITY (0x19) - simple 1-byte register
    'sSAAS19rSABRNpZ',
    
    # Maybe lowercase works differently
    'ssaas19rsabrNpZ',
    
    # What about separate transactions?
    # First write command, then read
]

for cmd in test_cmds:
    resp = send(cmd, 0.4)
    print(f"  {cmd}: '{resp}'")

# Test two-transaction approach more carefully
print("\n=== Two-transaction read ===")
# First write the register address
r1 = send('sSAAS19pZ', 0.2)
print(f"Write CAPABILITY addr: '{r1}'")

# Then read (new start, read address)
r2 = send('sSABRpZ', 0.3)
print(f"Read byte: '{r2}'")

# What if we need to read more bytes for the data?
r3 = send('sSABRRRRpZ', 0.3)  
print(f"Read 4 bytes: '{r3}'")

# Let's check what 'R' and 'N' commands do by themselves
print("\n=== Individual command tests ===")
for cmd in ['R', 'RZ', 'RpZ', 'NZ', 'NpZ', 'RNpZ']:
    resp = send(cmd, 0.2)
    if resp:
        print(f"  {cmd}: '{resp}'")

# Check the 'y' command which returned N0000 earlier
print("\n=== Bus status ===")
print(f"y: '{send('y')}'")
print(f"h: '{send('h')}'")

h.close()
print('\nDone')
