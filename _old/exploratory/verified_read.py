"""Verified read approach - two transactions"""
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

def send(cmd, wait=0.15):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

def smbus_read_byte(reg):
    """Proper SMBus read byte - write reg, then read with NACK"""
    send(f'sSAAS{reg:02X}pZ')  # Write register address
    resp = send('sSABRNpZ')    # Read 1 byte with NACK (RN = Read, NACK)
    return resp

def smbus_read_word(reg):
    """SMBus read word - write reg, then read 2 bytes (R=ACK, N=NACK)"""
    send(f'sSAAS{reg:02X}pZ')  # Write register address
    resp = send('sSABRRNpZ')   # Read 2 bytes: R(ACK), RN or just RN for 2nd
    return resp

# Initialize
print("=== Initialize ===")
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    send(cmd)
print("Init complete")

# Set PAGE to 0
send('sSAAS00S00pZ')  # PAGE = 0

print("\n=== Read key registers ===")

# PMBUS_REVISION (0x98) - should be 0x22
resp = smbus_read_byte(0x98)
print(f"PMBUS_REVISION (0x98): '{resp}' (expected: 22)")

# CAPABILITY (0x19) - single byte
resp = smbus_read_byte(0x19)
print(f"CAPABILITY (0x19): '{resp}'")

# MFR_SPECIAL_ID (0xE7) - 2 bytes for LTC3888
resp = smbus_read_word(0xE7)
print(f"MFR_SPECIAL_ID (0xE7): '{resp}' (expected: 4800 or similar for LTC3888)")

# VOUT_MODE (0x20) - single byte
resp = smbus_read_byte(0x20)
print(f"VOUT_MODE (0x20): '{resp}'")

# READ_VOUT (0x8B) - 2 bytes
resp = smbus_read_word(0x8B)
print(f"READ_VOUT (0x8B): '{resp}'")

# READ_IOUT (0x8C) - 2 bytes
resp = smbus_read_word(0x8C)
print(f"READ_IOUT (0x8C): '{resp}'")

print("\n=== Switch to PAGE 1 and read ===")
send('sSAAS00S01pZ')  # PAGE = 1

resp = smbus_read_word(0x8B)
print(f"READ_VOUT (PAGE 1): '{resp}'")

resp = smbus_read_word(0x8C)
print(f"READ_IOUT (PAGE 1): '{resp}'")

print("\n=== Try block read for MFR_MODEL ===")
# Block read: write reg, then read count + data
send('sSAAS9ApZ')  # MFR_MODEL register
# Read count byte first, then data
resp = send('sSABRRRRRRRRNpZ')  # Read up to 8 bytes
print(f"MFR_MODEL (0x9A): '{resp}'")

# Convert hex to ASCII if we got valid data
if resp and 'N' not in resp and 'F' not in resp[:2]:
    try:
        # Each pair is a hex byte
        hex_bytes = [resp[i:i+2] for i in range(0, len(resp), 2)]
        ascii_str = ''.join(chr(int(b, 16)) for b in hex_bytes if int(b, 16) >= 0x20)
        print(f"  As ASCII: '{ascii_str}'")
    except:
        pass

h.close()
print('\nDone')
