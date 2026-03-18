"""Test different read approaches"""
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

# Full init
print("Init...")
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send(cmd)

# Probe
probe = send('sSAApZ')
print(f"Probe 0x55: {'ACK' if probe == '' else 'NACK - ' + probe}")
if 'N' in probe:
    print("Device not responding - may need power cycle")
    h.close()
    exit(1)

# Write PAGE=0
send('sSAAS00S00pZ')

print("\n=== Try SMBus read using 'x' command ===")
# Some I2C adapters use 'x' for SMBus transactions
for cmd in ['x5598Z', 'xAA98Z', 'x55r98Z', 'xAAr98Z']:
    resp = send(cmd, 0.2)
    print(f"  {cmd}: '{resp}'")

print("\n=== Try 'K' command (maybe clock stretch?) ===")
for cmd in ['K', 'KZ', 'K0Z', 'K1Z']:
    resp = send(cmd, 0.1)
    if resp:
        print(f"  {cmd}: '{resp}'")

print("\n=== Try 'O' command (maybe output/operation?) ===")
for cmd in ['O', 'OZ', 'O55Z', 'O5598Z']:
    resp = send(cmd, 0.1)
    if resp:
        print(f"  {cmd}: '{resp}'")

print("\n=== Try with 'E' (maybe extended?) ===")
for cmd in ['E', 'EZ', 'E55Z', 'E5598Z']:
    resp = send(cmd, 0.1)
    if resp:
        print(f"  {cmd}: '{resp}'")

print("\n=== Different byte-by-byte read approach ===")
# Maybe we need to clock in the data byte by byte?
send('sSAAS98pZ')  # Write register
send('sSABpZ')     # Send read address only, stop
# Then try to get the data differently
for cmd in ['R', 'RZ', 'N', 'NZ', 'D', 'DZ', 'G', 'GZ']:
    resp = send(cmd, 0.1)
    if resp and 'loader' not in resp.lower():
        print(f"  After read addr, {cmd}: '{resp}'")

print("\n=== Try without Z terminator ===")
h.purge(3)
h.write(b'sSAAS98p')  # No Z
time.sleep(0.2)
resp1 = h.read(h.getQueueStatus()) if h.getQueueStatus() else b''
print(f"Write no Z: {resp1}")

h.write(b'sSABRNp')  # No Z
time.sleep(0.2)
resp2 = h.read(h.getQueueStatus()) if h.getQueueStatus() else b''
print(f"Read no Z: {resp2}")

# Now send Z to execute
h.write(b'Z')
time.sleep(0.2)
resp3 = h.read(h.getQueueStatus()) if h.getQueueStatus() else b''
print(f"After Z: {resp3}")

h.close()
print("\nDone")
