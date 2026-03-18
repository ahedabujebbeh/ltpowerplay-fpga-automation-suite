"""Full reset and read test"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(1.0)  # Longer reset delay
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.3)

def cmd(c, wait=0.15):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''

print("Full device reset...")

# Full init
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

# Verify device
probe = cmd('sSAApZ')
if 'N' in probe and probe != '':
    print(f"NACK! Device may need power cycle. Response: {probe}")
else:
    print("Device responding")

# Set PAGE 0
cmd('sSAAS00S00pZ')

print("\n=== Read registers fresh ===")
# Read some registers
regs = [
    (0x98, 'PMBUS_REV', 'RN'),
    (0x00, 'PAGE', 'RN'),
    (0x01, 'OPERATION', 'RN'),
    (0x79, 'STATUS_WORD', 'RRpZ'),  # Word read
]

for reg, name, pattern in regs:
    if pattern == 'RN':
        resp = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    else:
        resp = cmd(f'sSAAS{reg:02X}sSAB{pattern}')
    print(f"  0x{reg:02X} {name}: '{resp}'")

# Now test the problematic registers fresh
print("\n=== Test E7, 8B, 8C fresh ===")
# MFR_SPECIAL_ID should return 0x4800 or 0x4810 for LTC3888
print("MFR_SPECIAL_ID (0xE7):")
resp = cmd('sSAASE7sSABRRpZ', 0.3)  # Word read
print(f"  RRpZ: '{resp}'")

# If that fails, try byte read
resp = cmd('sSAASE7sSABRNpZ', 0.3)
print(f"  RNpZ: '{resp}'")

print("\nREAD_VOUT (0x8B):")
resp = cmd('sSAAS8BsSABRRpZ', 0.3)
print(f"  RRpZ: '{resp}'")

resp = cmd('sSAAS8BsSABRNpZ', 0.3)
print(f"  RNpZ: '{resp}'")

h.close()
print("\nDone")
