"""Verify I2C communication is working"""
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

def send(cmd, wait=0.2):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Full init like capture shows
print("=== Full init from capture ===")
cmds = [
    ('L012C14Z', 'I2C speed 100kHz'),
    ('a55b00Z', 'Address 0x55, bus 0'),
    ('B0000Z', 'Bus config'),
]
for cmd, desc in cmds:
    resp = send(cmd)
    print(f"  {cmd}: '{resp}' ({desc})")

# Probe to verify device responds
print("\n=== Probe devices ===")
for addr in [0x54, 0x55, 0x56, 0x5A, 0x5B]:
    resp = send(f'sS{addr<<1:02X}pZ')
    status = 'ACK' if resp == '' else 'NACK' if 'N' in resp else resp
    print(f"  0x{addr:02X}: {status}")

# Write PAGE = 0 without PEC
print("\n=== Write PAGE = 0 ===")
resp = send('sSAAS00S00pZ')
print(f"  Write PAGE=0: '{resp}' (empty=ACK)")

# The response 'FF' might be because we're reading from a wrong source
# Let me try a different register that should have a non-FF value

# Try STATUS_WORD (0x79) which should have status bits
print("\n=== Try STATUS_WORD (0x79) ===")
send('sSAAS79pZ')  # Write register
resp = send('sSABRNpZ')  # Read
print(f"  STATUS_WORD: '{resp}'")

# Try with double read for word
send('sSAAS79pZ')
resp = send('sSABRRNpZ')  # RRN = read 2 bytes
print(f"  STATUS_WORD (word): '{resp}'")

# What if the problem is the read command format?
# Let me try literally just 'R' for read
print("\n=== Experiment with read commands ===")
send('sSAAS98pZ')  # Write PMBUS_REV register

# Try different single-character read patterns
for read_cmd in ['R', 'N', 'RN', 'Rp', 'Np', 'RpZ', 'NpZ', 'RNpZ']:
    h.purge(3)
    h.write(f's{read_cmd}'.encode())
    time.sleep(0.2)
    rx = h.getQueueStatus()
    resp = h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    if resp:
        print(f"  s{read_cmd}: '{resp}'")

# Maybe we need to include the read address differently
print("\n=== Try different read address formats ===")
send('sSAAS98pZ')  # Ensure we've written the register

# AB is the read address (0x55 << 1 | 1)
for fmt in ['sABRNpZ', 'sAbRNpZ', 'sabRNpZ', 'sABrnpZ', 'sABNpZ']:
    h.purge(3)
    h.write(fmt.encode())
    time.sleep(0.2)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx else b''
    print(f"  {fmt}: {resp}")

h.close()
print('\nDone')
