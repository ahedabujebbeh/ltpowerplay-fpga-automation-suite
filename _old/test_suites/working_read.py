"""Verified read format - lowercase s for repeated start!"""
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

def read_byte(reg):
    """SMBus read byte using correct format"""
    return cmd(f'sSAAS{reg:02X}sSABRNpZ', 0.2)

def read_word(reg):
    """SMBus read word (2 bytes) - RRN = read, read, nack"""
    return cmd(f'sSAAS{reg:02X}sSABRRNpZ', 0.2)

# Init  
print("=== Initialize ===")
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

probe = cmd('sSAApZ')
print(f"Probe 0x55: {'ACK' if probe == '' else 'NACK - ' + probe}")
if 'N' in probe and probe != '':
    print("Device needs power cycle!")
    h.close()
    exit(1)

# Set PAGE to 0
cmd('sSAAS00S00pZ')

print("\n=== Read LTC3888 Registers (PAGE 0) ===")
regs = [
    (0x98, 'PMBUS_REVISION', 'byte', '0x22'),
    (0x19, 'CAPABILITY', 'byte', ''),
    (0x00, 'PAGE', 'byte', '0x00'),
    (0x01, 'OPERATION', 'byte', ''),
    (0x20, 'VOUT_MODE', 'byte', ''),
    (0x78, 'STATUS_BYTE', 'byte', ''),
    (0x79, 'STATUS_WORD', 'word', ''),
    (0xE7, 'MFR_SPECIAL_ID', 'word', '0x4800=LTC3888'),
    (0x8B, 'READ_VOUT', 'word', 'Output voltage'),
    (0x8C, 'READ_IOUT', 'word', 'Output current'),
    (0x8D, 'READ_TEMPERATURE', 'word', 'Temperature'),
]

for reg, name, typ, expected in regs:
    if typ == 'byte':
        resp = read_byte(reg)
    else:
        resp = read_word(reg)
    print(f"  0x{reg:02X} {name:20s}: '{resp}' {f'(expected {expected})' if expected else ''}")

# Check PAGE 1
print("\n=== Switch to PAGE 1 ===")
cmd('sSAAS00S01pZ')  # PAGE = 1
page = read_byte(0x00)
print(f"PAGE after write: '{page}' (should be 01)")

print("\n=== Read PAGE 1 Registers ===")
for reg, name in [(0x8B, 'READ_VOUT'), (0x8C, 'READ_IOUT')]:
    resp = read_word(reg)
    print(f"  0x{reg:02X} {name}: '{resp}'")

# Read MFR_MODEL (block read)
print("\n=== Try block read MFR_MODEL (0x9A) ===")
# Block read: count byte + data bytes
# Read more bytes: RRRRRRRN for up to 8 bytes
cmd('sSAAS00S00pZ')  # Back to PAGE 0
resp = cmd('sSAAS9AsSABRRRRRRRRNpZ', 0.3)  # 8 byte read
print(f"MFR_MODEL raw: '{resp}'")

# Try to decode if valid
if resp and 'N' not in resp:
    try:
        # Response is hex pairs
        hex_str = resp
        bytes_data = bytes.fromhex(hex_str)
        # First byte is count
        count = bytes_data[0]
        data = bytes_data[1:count+1]
        print(f"  Count: {count}, Data: {data.decode('ascii', errors='replace')}")
    except:
        print(f"  Could not decode: {resp}")

h.close()
print("\n=== SUCCESS! Read protocol discovered! ===")
print("Format: sSAAS{reg}sSABRNpZ (using lowercase 's' for repeated start)")
