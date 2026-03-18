"""Test the REAL init sequence from capture"""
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
    if isinstance(cmd, str):
        cmd = cmd.encode()
    h.write(cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    if rx > 0:
        resp = h.read(rx)
        return resp
    return b''

print("="*60)
print("Testing REAL init sequence from capture")
print("="*60)

# Get device ID
resp = send('i')
print(f"\nDevice ID: {resp}")

print("\n--- Init Sequence ---")

# L012C14Z - I2C config (0x12C = 300, maybe clock divider?)
print("\nStep 1: 'L012C14Z' (I2C config):")
resp = send('L012C14Z')
print(f"  Response: {resp}")

# a55b01Z - Address 0x55, bus 1
print("\nStep 2: 'a55b01Z' (set address 0x55, bus 1):")
resp = send('a55b01Z')
print(f"  Response: {resp}")

# bD1Z - bus mode?
print("\nStep 3: 'bD1Z' (bus mode):")
resp = send('bD1Z')
print(f"  Response: {resp}")

print("\n--- Now test SMBus ---")

# Try probe
print("\nProbing 0x55 with lowercase 's' format:")
resp = send('saap')  # s + 0xAA + p
print(f"  Response: {resp}")

# Try uppercase format
print("\nProbing with uppercase 'sSAApZ':")
resp = send('sSAApZ')
print(f"  Response: {resp}")

# Try the exact command from capture
print("\nTrying exact capture command 'sSAAS00S00SCFpZ':")
resp = send('sSAAS00S00SCFpZ')
print(f"  Response: {resp}")

# Try reading
print("\nTrying SMBus read:")
resp = send('sSAAS00rSABRRpZ')
print(f"  Response: {resp}")

# Scan bus to see what's there
print("\n--- Scanning I2C bus ---")
for addr in [0x10, 0x20, 0x40, 0x50, 0x54, 0x55, 0x56, 0x57, 0x60, 0x70]:
    addr_byte = addr << 1
    cmd = f's{addr_byte:02X}p'
    resp = send(cmd)
    text = resp.decode('ascii', errors='replace').strip() if resp else ''
    if text and 'N' not in text:
        print(f"  0x{addr:02X}: ACK! Response: {text}")
    # Also try uppercase
    cmd = f'sS{addr_byte:02X}pZ'
    resp = send(cmd)
    text = resp.decode('ascii', errors='replace').strip() if resp else ''
    if text and 'N' not in text:
        print(f"  0x{addr:02X} (uppercase): ACK! Response: {text}")

h.close()
print("\nDone")
