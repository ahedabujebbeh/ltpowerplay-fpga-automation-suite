"""
Deeper investigation of SMBus Word Read protocol on DC1613A
The device should support SMBus Word Read (protocol code = 0xB0)
"""
import time
import ftd2xx as ftd

h = ftd.open(0)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.2)

def cmd(c, delay=0.1):
    h.purge(3)
    h.write(c.encode() if isinstance(c, str) else c)
    time.sleep(delay)
    rx = h.getQueueStatus()
    return h.read(rx) if rx > 0 else b''

def init():
    for _ in range(3):
        cmd('MI', 0.15)
    cmd('X4', 0.1)

print("="*70)
print("SMBus WORD READ INVESTIGATION")
print("="*70)

I2C_ADDR = 0x49
REG = 0x23  # DEVICE_ID = 0x0457 (MSB=0x04, LSB=0x57)

# SMBus Word Read protocol:
# 1. START
# 2. Slave Address + Write bit (ACK from slave)  
# 3. Command/Register (ACK from slave)
# 4. REPEATED START (NOT a full stop/start)
# 5. Slave Address + Read bit (ACK from slave)
# 6. Read LSB (Master ACK)
# 7. Read MSB (Master NACK)
# 8. STOP

print("\n1. Current working method (gets LSB only):")
init()
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   sS92S23sS93RNpZ -> {resp!r}")

print("\n2. Let's try SMBus-specific commands if any:")
# Some SMBus bridges use 'W' for word operations
init()

# Try 'W' for word read
word_cmds = [
    ('W', 'Word'),
    ('w', 'word lowercase'),
    ('O', 'O command'),
    ('o', 'o command'),
    ('Q', 'Query'),
    ('q', 'query'),
]

print("\n   Testing various command letters for word operations:")
for prefix, desc in word_cmds:
    init()
    resp = cmd(f'{prefix}92{REG:02X}Z', 0.15)
    if resp and resp not in [b'\n', b'N', b'']:
        print(f"   {prefix}92{REG:02X}Z ({desc}): {resp!r}")

# Try SMBus protocol codes
print("\n3. Trying SMBus protocol codes (some bridges use B0=word read):")
init()
smbus_codes = [
    ('B0', 'SMBus Word Read'),
    ('B1', 'SMBus Word Write'), 
    ('B2', 'SMBus Block Read'),
    ('B3', 'SMBus Block Write'),
]

for code, desc in smbus_codes:
    resp = cmd(f'{code}92{REG:02X}Z', 0.15)
    if resp:
        print(f"   {code}92{REG:02X}Z ({desc}): {resp!r}")

print("\n4. Looking for undocumented response accumulation:")
init()

# What if we need to execute the read, then ask for more data?
print("\n   Execute read, then ask for accumulated data:")
cmd(f'sS92S{REG:02X}sS93RRNpZ', 0.15)  # Do the read with 2 R's
time.sleep(0.2)

# Now try various "get buffer" commands
for gc in ['?', '!', '@', '#', '*', '+', '&', 'V', 'v', 'E', 'e', 'H', 'h']:
    resp = cmd(gc, 0.1)
    if resp and len(resp) > 1 and resp not in [b'\n', b'N']:
        print(f"   After read, '{gc}': {resp!r}")

print("\n5. Binary mode investigation:")
init()

# Some FTDI bridges have binary mode
# Try to find it
print("   Trying binary mode switch commands:")
for bc in ['~', '`', '%', '^', '$']:
    resp = cmd(bc, 0.1)
    if resp:
        print(f"   '{bc}': {resp!r}")

print("\n6. Read the MSB FIRST, then LSB:")
init()
# What if we read in opposite order? 
# This shouldn't change anything at I2C level but worth trying
resp = cmd(f'sS92S{REG:02X}sS93NpZ', 0.15)  # Just N (NACK immediately)
print(f"   NpZ (immediate NACK): {resp!r}")

resp = cmd(f'sS92S{REG:02X}sS93NRpZ', 0.15)  # N first then R
print(f"   NRpZ (NACK then ACK): {resp!r}")

print("\n7. Extended read sequences:")
init()
# Try reading with lowercase 'r' and 'n' mixed
combos = [
    'rRN',      # lowercase r
    'Rrn',      # lowercase r n  
    'RnN',      # n in middle
    'rrNN',     # two each
    'RNN',      # two NACKs
    'RRN',      # standard two reads
]
for combo in combos:
    init()
    resp = cmd(f'sS92S{REG:02X}sS93{combo}pZ', 0.15)
    hex_only = ''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])
    print(f"   {combo:<8}: {resp!r:<15} hex='{hex_only}'")

print("\n8. Step-by-step with response checking:")
init()
print("\n   Executing I2C transaction step by step:")

# Start
resp = cmd('sZ', 0.05)
print(f"   Start: {resp!r}")

# Write address
resp = cmd('S92Z', 0.05)
print(f"   Write addr 0x92: {resp!r}")

# Register
resp = cmd('S23Z', 0.05)
print(f"   Register 0x23: {resp!r}")

# Repeated start
resp = cmd('sZ', 0.05)
print(f"   Repeated start: {resp!r}")

# Read address  
resp = cmd('S93Z', 0.05)
print(f"   Read addr 0x93: {resp!r}")

# First read with ACK
resp = cmd('RZ', 0.05)
print(f"   Read 1 (ACK): {resp!r}")

# Second read with ACK
resp = cmd('RZ', 0.05)
print(f"   Read 2 (ACK): {resp!r}")

# Third read with NACK
resp = cmd('NZ', 0.05)
print(f"   Read 3 (NACK): {resp!r}")

# Stop
resp = cmd('pZ', 0.05)
print(f"   Stop: {resp!r}")

print("\n9. Try using 'K' (some bridges use K for clock stretching):")
init()
resp = cmd(f'K00sS92S{REG:02X}sS93RRNpZ', 0.15)
print(f"   K00: {resp!r}")

resp = cmd(f'K01sS92S{REG:02X}sS93RRNpZ', 0.15)  
print(f"   K01: {resp!r}")

print("\n10. What if the adapter buffers and we need to read buffer?")
init()
# Execute read
cmd(f'sS92S{REG:02X}sS93RRNpZ', 0.15)

# Try to read internal buffer
for i in range(5):
    rx = h.getQueueStatus()
    if rx > 0:
        data = h.read(rx)
        print(f"   Buffer read {i}: {data!r}")
        time.sleep(0.1)
    else:
        break

h.close()
print("\n" + "="*70)
