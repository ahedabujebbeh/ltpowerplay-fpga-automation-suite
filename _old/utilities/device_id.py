"""Check what device is at 0x55"""
import ftd2xx as ftd
import time

h = ftd.open(0)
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

def read_byte(reg, addr=0x55):
    wa = addr << 1
    ra = (addr << 1) | 1
    return cmd(f'sS{wa:02X}S{reg:02X}sS{ra:02X}RNpZ')

# Init
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("=== Scan all responding addresses ===")
devices = []
for addr in range(0x08, 0x78):
    resp = cmd(f'sS{addr<<1:02X}pZ', 0.03)
    if resp == '':
        devices.append(addr)
        
print(f"Responding addresses: {[f'0x{a:02X}' for a in devices]}")

print("\n=== Read PMBUS_REVISION from each device ===")
for addr in devices:
    # Set address
    cmd(f'a{addr:02X}b00Z')
    
    wa = addr << 1
    ra = (addr << 1) | 1
    
    # Read PMBUS_REVISION
    resp = cmd(f'sS{wa:02X}S98sS{ra:02X}RNpZ')
    print(f"  0x{addr:02X}: PMBUS_REV = '{resp}'")

# Go back to 0x55
cmd('a55b00Z')

print("\n=== Check if 0x55 is LTC3888 by reading all PMBus ID registers ===")
id_regs = [
    (0x98, 'PMBUS_REVISION'),
    (0x99, 'MFR_ID'),         # Block read - manufacturer ID
    (0x9A, 'MFR_MODEL'),      # Block read - model
    (0x9B, 'MFR_REVISION'),   # Block read - revision
    (0xE4, 'MFR_SERIAL'),     # Block read - serial number
    (0xE6, 'IC_DEVICE_ID'),   # Word read
    (0xE7, 'MFR_SPECIAL_ID'), # Word read
]

for reg, name in id_regs:
    # Try byte read first
    resp = read_byte(reg)
    print(f"  0x{reg:02X} {name:18s}: '{resp}'")

# Also check if output is enabled/disabled
print("\n=== Output status ===")
print(f"  OPERATION (0x01): '{read_byte(0x01)}'")
print(f"  STATUS_BYTE (0x78): '{read_byte(0x78)}'")

# Check if outputs might be off
# OPERATION bit 7 = output enable
op = read_byte(0x01)
if op and op.isalnum():
    op_val = int(op, 16)
    print(f"\n  OPERATION decoded: 0x{op_val:02X}")
    print(f"    Bit 7 (Output Enable): {'ON' if op_val & 0x80 else 'OFF'}")
    print(f"    Bits 5:4 (Margin): {(op_val >> 4) & 0x03}")

h.close()
print("\nDone")
