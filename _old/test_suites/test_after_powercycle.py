"""
Test word reads after power cycle.
Run this after unplugging/replugging the DC1613A USB cable.
"""
import ftd2xx as ftd
import time

print("DC1613A Word Read Test")
print("="*50)
print("\nMake sure you've power cycled the board!")
print("(Unplug and replug the USB cable)\n")

try:
    h = ftd.open(0)
except:
    print("ERROR: Cannot open FTDI device.")
    print("Is the USB cable plugged in?")
    exit(1)

h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.15):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''

# Initialize
print("Initializing...")
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

# Probe
resp = cmd('sSAApZ')
if resp == '':
    print("Device at 0x55: ACK (connected)")
else:
    print(f"Device at 0x55: NACK or error ('{resp}')")
    print("\nDevice not responding. Check connections.")
    h.close()
    exit(1)

# Test byte reads first
print("\n[Byte Reads]")
byte_tests = [
    (0x98, 'PMBUS_REVISION'),
    (0x00, 'PAGE'),
    (0x01, 'OPERATION'),
    (0x20, 'VOUT_MODE'),
]

for reg, name in byte_tests:
    cmd('a55b00Z')
    r = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    print(f"  {name:15s} (0x{reg:02X}): '{r}'")

# Test word reads
print("\n[Word Reads - using 'w' command]")
word_tests = [
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0x8C, 'READ_IOUT'),
    (0x88, 'READ_VIN'),
    (0x21, 'VOUT_COMMAND'),
    (0xE7, 'MFR_SPECIAL_ID'),
]

for reg, name in word_tests:
    cmd('a55b00Z')
    r = cmd(f'w{reg:02X}Z')
    if r and len(r) >= 4 and all(c in '0123456789ABCDEF' for c in r[:4]):
        lsb = int(r[0:2], 16)
        msb = int(r[2:4], 16)
        val = (msb << 8) | lsb
        print(f"  {name:15s} (0x{reg:02X}): {r[:4]} -> 0x{val:04X}")
    else:
        print(f"  {name:15s} (0x{reg:02X}): '{r}' (error)")

h.close()
print("\n" + "="*50)
print("Test complete")
