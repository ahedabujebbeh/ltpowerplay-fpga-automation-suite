"""Test different read transaction formats"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(1000, 1000)
h.purge(3)
time.sleep(0.2)

def send_raw(cmd, wait=0.2):
    """Send and get raw response"""
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx) if rx > 0 else b''

# Init
print("Initializing...")
for cmd in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    resp = send_raw(cmd)
    print(f"  {cmd}: {resp}")

print("\n=== Test different read formats ===")
# All at address 0x55 (write=0xAA, read=0xAB), register 0x98 (PMBUS_REVISION)

formats = [
    # Format: (command, description)
    ('sSAAS98pZ', 'Write register only'),
    ('sSABRpZ', 'Read only after write'),
    ('sSAAS98rSABRpZ', 'Write-restart-read (r=restart)'),
    ('sSAAS98RSABR pZ', 'Hmm RSABR'),
    ('xSAAS98rSABRpZ', 'x instead of s at start'),
    ('sSAAS98SrABRpZ', 'Sr as repeated start'),
    ('sSAAS98sABRpZ', 'lowercase s for new start (no stop)'),
]

for cmd, desc in formats:
    resp = send_raw(cmd, 0.3)
    print(f"  {desc}:")
    print(f"    CMD: {cmd}")
    print(f"    RSP: {resp}")

# Maybe we need to look at SMBus commands from DC1613 documentation
print("\n=== Try SMBus-style commands ===")

# According to DC1613 protocol, there might be specific commands
# Let's try 'X' or 'x' for SMBus read operations
cmds = [
    'X55S98Z',    # Some adapters use X for SMBus read
    'x55s98Z',    # lowercase
    'R5598Z',     # Direct read reg
    'r5598Z',     # lowercase
]
for cmd in cmds:
    resp = send_raw(cmd, 0.3)
    print(f"  {cmd}: {resp}")

# Maybe the read happens differently - let me check what the adapter echoes
print("\n=== Check echo behavior ===")
h.purge(3)
h.write(b'i')  # Just identification
time.sleep(0.1)
resp1 = h.read(h.getQueueStatus())
print(f"  'i' response: {resp1}")

h.purge(3)
h.write(b'iZ')  # With Z terminator
time.sleep(0.1)
resp2 = h.read(h.getQueueStatus())
print(f"  'iZ' response: {resp2}")

# What if we need to wait for specific response pattern?
print("\n=== Monitor response during read ===")
h.purge(3)
h.write(b'sSAAS98pZ')  # Write register
time.sleep(0.05)
for i in range(10):
    time.sleep(0.05)
    rx = h.getQueueStatus()
    if rx > 0:
        data = h.read(rx)
        print(f"  After write ({i*50}ms): {data}")
        break
        
h.write(b'sSABRpZ')  # Read
time.sleep(0.05)
for i in range(10):
    time.sleep(0.05)
    rx = h.getQueueStatus()
    if rx > 0:
        data = h.read(rx)
        print(f"  After read ({i*50}ms): {data}")
        break

h.close()
print('\nDone')
