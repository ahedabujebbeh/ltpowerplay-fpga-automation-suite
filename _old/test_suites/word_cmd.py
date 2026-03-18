"""Test 'w' word read command"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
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

# Init
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("Testing 'w' word read command!")
print("="*60)

word_regs = [
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0x8C, 'READ_IOUT'),
    (0x88, 'READ_VIN'),
    (0x8D, 'READ_TEMPERATURE_1'),
    (0xE6, 'IC_DEVICE_ID'),
    (0xE7, 'MFR_SPECIAL_ID'),
    (0x21, 'VOUT_COMMAND'),
    (0x24, 'VOUT_MAX'),
    (0x40, 'VOUT_OV_FAULT'),
    (0x44, 'VOUT_UV_FAULT'),
]

print("\nWord reads using 'w{reg:02X}Z' format:")
for reg, name in word_regs:
    cmd('a55b00Z')  # Ensure address is set
    r = cmd(f'w{reg:02X}Z')
    if r and len(r) >= 4 and r[:4].replace(' ','').isalnum():
        # Parse as word (LSB first in PMBus)
        try:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            val = (msb << 8) | lsb
            print(f"  {name:20s} (0x{reg:02X}): {r:8s} -> 0x{val:04X} ({val})")
        except:
            print(f"  {name:20s} (0x{reg:02X}): '{r}'")
    else:
        print(f"  {name:20s} (0x{reg:02X}): '{r}'")

print("\n" + "="*60)

# Also test byte read with 'r' command?
print("\nTest 'r' byte read command:")
byte_regs = [
    (0x98, 'PMBUS_REVISION'),
    (0x00, 'PAGE'),
    (0x01, 'OPERATION'),
    (0x78, 'STATUS_BYTE'),
]

for reg, name in byte_regs:
    cmd('a55b00Z')
    r = cmd(f'r{reg:02X}Z')
    print(f"  {name:20s} (0x{reg:02X}): '{r}'")

# Compare with our working format
print("\nCompare with sSAAS{reg}sSABRNpZ format:")
for reg, name in byte_regs:
    cmd('a55b00Z')
    r = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    print(f"  {name:20s} (0x{reg:02X}): '{r}'")

h.close()
print("\nDone")
