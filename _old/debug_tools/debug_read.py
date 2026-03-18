"""Debug read operations"""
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

print("Initializing...")
for cmd in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

print("Confirming device present:")
resp = send('sSAApZ')
print(f"  Probe: '{resp}' {'ACK!' if resp == '' else 'NACK'}")

# The protocol might use different read format
# Let's see what the 'R' command does by itself
print("\n=== Testing R command variations ===")

# Write then immediate read with restart
print("1. Write 0x98 (PMBUS_REVISION), restart, read:")
resp = send('sSAAS98rSABRpZ', 0.2)  
print(f"   sSAAS98rSABRpZ: '{resp}'")

# Write then immediate read without explicit restart
print("\n2. Same but with N (NACK) for last byte:")
resp = send('sSAAS98rSABNpZ', 0.2)
print(f"   sSAAS98rSABNpZ: '{resp}'")

# Just N (read with NACK)
print("\n3. Write reg, restart, N only:")
resp = send('sSAAS98rSABnpZ', 0.2)
print(f"   sSAAS98rSABnpZ: '{resp}'")

# Try lowercase s for restart
print("\n4. Write reg, lowercase s for new start:")
resp = send('sSAAS98psSABRpZ', 0.3)  # Two separate transactions
print(f"   sSAAS98psSABRpZ: '{resp}'")

# Try single transaction with Sr (repeated start)
print("\n5. Try Sr for repeated start:")
resp = send('sSAAS98SrSABRpZ', 0.2)
print(f"   sSAAS98SrSABRpZ: '{resp}'")

# Look at what happens with just read address
print("\n6. Just read from device (no reg):")
resp = send('sSABRpZ', 0.2)
print(f"   sSABRpZ: '{resp}'")

# What about lowercase r?
print("\n7. Lowercase r after write:")
resp = send('sSAAS98rsABRpZ', 0.2)
print(f"   sSAAS98rsABRpZ: '{resp}'")

# Try PAGE 0 first, then read
print("\n=== Set PAGE to 0, then read ===")
resp = send('sSAAS00S00pZ')  # PAGE = 0 (without PEC)
print(f"Set PAGE=0: '{resp}'")

# Read VOUT_MODE (0x20)
resp = send('sSAAS20rSABRpZ', 0.2)
print(f"Read VOUT_MODE: '{resp}'")

# Try READ_VOUT (0x8B) - this is a common register
print("\n=== Read READ_VOUT (0x8B) ===")
resp = send('sSAAS8BrSABRRpZ', 0.2)  # 2 bytes
print(f"READ_VOUT: '{resp}'")

# What about querying responses differently
print("\n=== Check response patterns ===")
# Send a write and then check queue multiple times
h.purge(3)
h.write(b'sSAAS98rSABRpZ')
time.sleep(0.3)
for i in range(5):
    rx = h.getQueueStatus()
    if rx > 0:
        data = h.read(rx)
        print(f"  Chunk {i}: {data!r}")
        time.sleep(0.05)

h.close()
print('\nDone')
