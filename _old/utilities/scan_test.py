"""Full I2C bus scan with init sequence"""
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
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

# Get device ID
print("Device ID:", repr(send('i')))

print('\n--- Init Sequence ---')
cmds = ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']
for cmd in cmds:
    resp = send(cmd)
    print(f"  {cmd}: '{resp}'")

print('\n--- Scanning I2C bus (uppercase format) ---')
found = []
for addr in range(0x08, 0x78):
    cmd = f'sS{addr<<1:02X}pZ'
    resp = send(cmd, 0.03)
    if resp:
        found.append((addr, resp))
        print(f"  0x{addr:02X}: '{resp}'")

if not found:
    print("  (No devices responded)")

print('\n--- Trying lowercase probe at 0x55 ---')
resp = send('saap', 0.1)
print(f"  saap: '{resp}'")

print('\n--- Trying exact command from capture ---')
# From capture: sSAAS00S00SCFpZ (write to 0x55, reg 0x00, data 0x00, 0xCF)
resp = send('sSAAS00S00SCFpZ', 0.15)
print(f"  sSAAS00S00SCFpZ: '{resp}'")

# Try read MFR_SPECIAL_ID (reg 0xE7)
print('\n--- Try reading MFR_SPECIAL_ID (0xE7) ---')
resp = send('sSAASE7pZ', 0.15)  # Write reg address
print(f"  sSAASE7pZ: '{resp}'")
resp = send('sSABRRpZ', 0.15)   # Read 2 bytes
print(f"  sSABRRpZ: '{resp}'")

h.close()
print('\nDone')
