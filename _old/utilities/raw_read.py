"""Check if read data is in a different format"""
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

def send_raw(cmd, wait=0.2):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx) if rx > 0 else b''

# Init
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send_raw(cmd)

print("=== Check raw response bytes ===")

# Write then read
resp1 = send_raw('sSAAS98pZ')
print(f"Write reg 0x98: {resp1!r} hex={resp1.hex() if resp1 else 'empty'}")

resp2 = send_raw('sSABRNpZ')
print(f"Read RN: {resp2!r} hex={resp2.hex() if resp2 else 'empty'}")

# The 'FF' might actually BE the data if PMBUS_REVISION isn't 0x22
# Let's try reading PAGE which we just set to 0
print("\n=== Read PAGE (should be 0x00) ===")
send_raw('sSAAS00S00pZ')  # Write PAGE=0
send_raw('sSAAS00pZ')     # Point to PAGE register
resp = send_raw('sSABRNpZ')
print(f"PAGE read: {resp!r}")

# What if we need more time for the I2C transaction?
print("\n=== Try with longer delays ===")
send_raw('sSAAS98pZ', 0.5)
resp = send_raw('sSABRNpZ', 0.5)
print(f"Read with 500ms delay: {resp!r}")

# Check what the combined command returns in detail
print("\n=== Analyze combined command response ===")
resp = send_raw('sSAAS98rSABRNpZ', 0.5)
print(f"Combined: {resp!r}")
if resp:
    for i, b in enumerate(resp):
        print(f"  Byte {i}: 0x{b:02X} = '{chr(b) if 32 <= b < 127 else '?'}'")

# The 'NN' response - is N=0x4E? Or is N meaning NACK?
# 0x4E = 78 decimal, which doesn't make sense for PMBUS_REVISION

# Try to understand what responses mean
print("\n=== Response interpretation test ===")
# Force a NACK by reading from non-existent device
resp_nack = send_raw('sS20pZ')  # Address 0x10 - likely empty
print(f"Known NACK (addr 0x10): {resp_nack!r}")

resp_ack = send_raw('sSAApZ')  # Address 0x55 - our device
print(f"Known ACK (addr 0x55): {resp_ack!r}")

# So empty = ACK, 'N' = NACK
# That means 'NN' in our read response means two NACKs
# The device is NACKing during the read phase!

print("\n=== Why is device NACKing reads? ===")
# Maybe we need to use a different read sequence
# PMBus uses: S, Addr+W, Cmd, Sr, Addr+R, Data, NACK, P
# The Sr (repeated start) might be the issue

# Try: write cmd, stop, then completely new read transaction
send_raw('sSAAS98pZ')  # Write: S, 0xAA, 0x98, P
time.sleep(0.05)
# Now device should have 0x98 as the pointer
# Read: S, 0xAB, R, NACK, P
resp = send_raw('sSABNpZ')  # Just N for read-with-nack
print(f"Read with N only: {resp!r}")

resp = send_raw('sSABRpZ')  # Just R for read
print(f"Read with R only: {resp!r}")

h.close()
print("\nDone")
