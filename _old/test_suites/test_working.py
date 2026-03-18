"""SUCCESS! Test SMBus communication with discovered protocol"""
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
print("DC1613A SMBus Communication - Working Protocol!")
print("="*60)

# Init sequence from capture
print("\n--- Initialization ---")
send('L012C14Z')  # I2C config
print("Init done")

# Now we know the format works!
# sSAApZ probes address 0x55 (0xAA = 0x55 << 1)

# Try reading some PMBus registers
print("\n--- Reading LTC3888 Registers ---")

# PAGE register (0x00)
print("\nReading PAGE (0x00):")
# Format: s + write_addr + reg + r + read_addr + R + p + Z
# write_addr = 0xAA (0x55 << 1)
# read_addr = 0xAB (0x55 << 1 | 1)
resp = send('sSAAS00rSABRpZ')
print(f"  Response: {resp}")

# Try VOUT_MODE (0x20)
print("\nReading VOUT_MODE (0x20):")
resp = send('sSAAS20rSABRpZ')
print(f"  Response: {resp}")

# Try MFR_ID (0x99)
print("\nReading MFR_ID (0x99):")
resp = send('sSAAS99rSABRRRRRRRRRRpZ')  # Block read up to 10 bytes
print(f"  Response: {resp}")

# Try STATUS_WORD (0x79) - 2 bytes
print("\nReading STATUS_WORD (0x79):")
resp = send('sSAAS79rSABRRpZ')
print(f"  Response: {resp}")

# Try VOUT_COMMAND (0x21) - 2 bytes
print("\nReading VOUT_COMMAND (0x21):")
resp = send('sSAAS21rSABRRpZ')
print(f"  Response: {resp}")

# Try READ_VOUT (0x8B) - 2 bytes
print("\nReading READ_VOUT (0x8B):")
resp = send('sSAAS8BrSABRRpZ')
print(f"  Response: {resp}")

# Try READ_IOUT (0x8C) - 2 bytes
print("\nReading READ_IOUT (0x8C):")
resp = send('sSAAS8CrSABRRpZ')
print(f"  Response: {resp}")

# Full bus scan with working format
print("\n--- Full I2C Bus Scan ---")
for addr in range(0x08, 0x78):
    addr_byte = addr << 1
    cmd = f'sS{addr_byte:02X}pZ'
    resp = send(cmd, wait=0.05)
    text = resp.decode('ascii', errors='replace').strip() if resp else ''
    if text and 'N' not in text:
        print(f"  Found device at 0x{addr:02X}: {text[:30]}")

h.close()
print("\nDone!")
