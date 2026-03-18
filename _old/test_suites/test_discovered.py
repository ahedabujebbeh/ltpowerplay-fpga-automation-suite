"""Test the discovered commands from the capture"""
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
print("Testing commands discovered from Wireshark capture")
print("="*60)

# Get device ID first
resp = send('i')
print(f"\nDevice ID: {resp}")

# Try the commands we found
print("\n--- Testing discovered commands ---")

# B0000Z - appears before every SMBus transaction
print("\nTrying 'B0000Z':")
resp = send('B0000Z')
print(f"  Response: {resp}")

# a55b00Z - looks like address setup for 0x55
print("\nTrying 'a55b00Z' (address 0x55, maybe bus 0):")
resp = send('a55b00Z')
print(f"  Response: {resp}")

# bD1Z - seen after address setup
print("\nTrying 'bD1Z':")
resp = send('bD1Z')
print(f"  Response: {resp}")

# Now try the uppercase format for SMBus
print("\n--- Testing SMBus with uppercase format ---")

# Try probing with uppercase format: sSAApZ (S + AA + p + Z)
print("\nTrying 'sSAApZ' (probe 0x55):")
resp = send('sSAApZ')
print(f"  Response: {resp}")

# Try the full write command we saw: sSAAS00S00SCFpZ
print("\nTrying 'sSAAS00S00SCFpZ' (write 0x00 to PAGE):")
resp = send('sSAAS00S00SCFpZ')
print(f"  Response: {resp}")

# Try reading
print("\nTrying SMBus read sequence:")
# Format seems to be: s + addr_write + reg + r + addr_read + read_bytes + p + Z
# sSAAS00rSABRRpZ
resp = send('sSAAS00rSABRRpZ')
print(f"  Read response: {resp}")

h.close()
print("\nDone")
