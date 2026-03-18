"""Careful read timing test"""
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

def send_and_read(cmd, wait=0.15):
    """Send command and read response immediately"""
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Initialize
print("=== Initialize ===")
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send_and_read(cmd)

print("\n=== Test read byte with different formats ===")

# Write register 0x98 (PMBUS_REVISION)
print("Write register 0x98...")
resp = send_and_read('sSAAS98pZ')
print(f"  Write result: '{resp}'")

# Now immediately read
print("Read attempts:")
for read_cmd in ['sSABRpZ', 'sSABNpZ', 'sSABRNpZ', 'sABRNpZ', 'SABRNZ']:
    resp = send_and_read(read_cmd, 0.2)
    print(f"  {read_cmd}: '{resp}'")

# Now try without purging between write and read
print("\n=== Test without purge between write/read ===")
h.purge(3)
h.write(b'sSAAS98pZ')  # Write register
time.sleep(0.1)
rx1 = h.getQueueStatus()
resp1 = h.read(rx1) if rx1 else b''
print(f"After write: {resp1}")

h.write(b'sSABRNpZ')   # Read
time.sleep(0.15)
rx2 = h.getQueueStatus()
resp2 = h.read(rx2) if rx2 else b''
print(f"After read: {resp2}")

# Try sending both commands at once
print("\n=== Send write+read as single sequence ===")
h.purge(3)
# Combine: write reg, stop, start read, read byte with NACK, stop
combined = b'sSAAS98pZsSABRNpZ'
h.write(combined)
time.sleep(0.3)
rx = h.getQueueStatus()
resp = h.read(rx) if rx else b''
print(f"Combined response: {resp}")

# Try without the extra Z between
print("\n=== Try without Z between ===")
h.purge(3)
h.write(b'sSAAS98psABRNpZ')  # Note: no Z between write and read
time.sleep(0.3)
rx = h.getQueueStatus()
resp = h.read(rx) if rx else b''
print(f"No-Z response: {resp}")

# The 'Z' might be "execute" so maybe we want one transaction
print("\n=== Single transaction with restart ===")
# SMBus read byte: S, Addr_W, Cmd, Sr, Addr_R, Data, Nack, P
# In protocol: s, SAA, S98, r, SAB, RN (or N for read+nack), p, Z
for fmt in [
    'sSAAS98rSABNpZ',      # restart, read addr, N for read+nack
    'sSAAS98rSABRNpZ',     # restart, read addr, R, then N
    'sSAAS98rABNpZ',       # restart without extra S
    'sSAAS98rsABNpZ',      # lowercase s after restart
    'sSAAS98sABNpZ',       # s for new start (no stop implied)
]:
    h.purge(3)
    h.write(fmt.encode())
    time.sleep(0.3)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx else b''
    print(f"  {fmt}: {resp}")

h.close()
print('\nDone')
