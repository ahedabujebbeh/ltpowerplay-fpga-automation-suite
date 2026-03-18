"""Test exact LTPowerPlay Go Online sequence"""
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

print("Device:", send('i'))

print('\n=== EXACT LTPowerPlay Go Online Sequence ===')
# From capture - these appear 36-37 times each, so they're repeated
cmds = [
    ('L012C14Z', 'I2C clock 100kHz'),
    ('a55b01Z', 'Address 0x55, bus 1'),  # First time only
    ('bD1Z', 'Bus mode'),
    ('a55b00Z', 'Address 0x55, bus 0'),
    ('B0000Z', 'Bus config start'),
]
for cmd, desc in cmds:
    resp = send(cmd)
    print(f"  {cmd}: '{resp}' ({desc})")

print('\n=== Write PAGE commands ===')
# Write to PAGE register (0x00) with value 0x00, then checksum 0xCF
resp = send('sSAAS00S00SCFpZ')
print(f"  sSAAS00S00SCFpZ: '{resp}' (PAGE=0, PEC=0xCF)")

resp = send('sSAAS00S01SC8pZ')  
print(f"  sSAAS00S01SC8pZ: '{resp}' (PAGE=1, PEC=0xC8)")

# Set bus config end
resp = send('B00FFZ')
print(f"  B00FFZ: '{resp}' (Bus config end)")

print('\n=== Now try reading from 0x55 ===')
# First probe to confirm device is there
resp = send('sSAApZ', 0.1)
print(f"  Probe sSAApZ: '{resp}' {'- ACK' if resp == '' else '- NACK' if 'N' in resp else ''}")

# Try reading MFR_SPECIAL_ID (0xE7) - 2 bytes
# Method 1: Write reg, restart, read
print("\nMethod 1 - Write reg then restart-read:")
resp = send('sSAASE7rSABRRNpZ', 0.2)  # RRN = read 2 bytes, NACK last
print(f"  sSAASE7rSABRRNpZ: '{resp}'")

# Method 2: Write reg with stop, then read
print("\nMethod 2 - Write reg with stop, then new read:")
resp = send('sSAASE7pZ', 0.1)
print(f"  sSAASE7pZ: '{resp}'")
resp = send('sSABRRNpZ', 0.2)
print(f"  sSABRRNpZ: '{resp}'")

# Method 3: Try reading VOUT_MODE (0x20) - single byte
print("\nMethod 3 - Read VOUT_MODE (0x20):")
resp = send('sSAAS20rSABRNpZ', 0.2)
print(f"  sSAAS20rSABRNpZ: '{resp}'")

# Method 4: Try block read with byte count
print("\nMethod 4 - Block read with count:")
resp = send('sSAASE7rSABRRRNpZ', 0.2)  # Read 3 bytes (count + 2 data)
print(f"  sSAASE7rSABRRRNpZ: '{resp}'")

# Method 5: Different format - lowercase r for restart
print("\nMethod 5 - Lowercase r:")
resp = send('sSAASE7rsABRRNpZ', 0.2)
print(f"  sSAASE7rsABRRNpZ: '{resp}'")

h.close()
print('\nDone')
