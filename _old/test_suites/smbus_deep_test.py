"""
Alternative verification approach:
Instead of trying to read words, we verify by:
1. Reading what we can (LSB)
2. Using write-then-read-back within same transaction
3. Using the 'w' command which seems to do SMBus operations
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
print("INVESTIGATING 'w' COMMAND - SMBUS WORD OPERATIONS")
print("="*70)

I2C_ADDR = 0x49
REG = 0x23  # DEVICE_ID = 0x0457

# The 'w' command earlier returned 'NFF00' which is interesting
# Let's explore it more

print("\n1. Testing 'w' command format variations:")
init()

# Format: w + address + register
formats = [
    f'w{I2C_ADDR:02X}{REG:02X}Z',           # w4923Z
    f'w{0x92:02X}{REG:02X}Z',               # w9223Z  
    f'w{I2C_ADDR:02X}{REG:02X}',            # w4923 (no Z)
    f'wR{I2C_ADDR:02X}{REG:02X}Z',          # wR4923Z
    f'wr{I2C_ADDR:02X}{REG:02X}Z',          # wr4923Z
    f'wW{I2C_ADDR:02X}{REG:02X}Z',          # wW4923Z
    f'w2{I2C_ADDR:02X}{REG:02X}Z',          # w24923Z (2 bytes?)
]

for fmt in formats:
    init()
    resp = cmd(fmt, 0.15)
    if resp:
        print(f"   {fmt:<20}: {resp!r}")

print("\n2. Testing 'w' with different byte counts:")
init()

for cnt in range(0, 6):
    resp = cmd(f'w{cnt}{I2C_ADDR:02X}{REG:02X}Z', 0.15)
    if resp:
        print(f"   w{cnt}4923Z: {resp!r}")

print("\n3. SMBus Read Word requires these steps:")
print("   [S][ADDR+W][CMD][Sr][ADDR+R][LSB][MSB][P]")
print("\n   Let's try to match this with different command sequences:")

init()

# Try 'w' as word read prefix
test_cmds = [
    # Format might be: w[cmd]S[addr_w]S[reg]S[addr_r]<reads>p
    f'wsS92S{REG:02X}sS93RRNpZ',
    f'w02sS92S{REG:02X}sS93RRNpZ',  
    f'w0002sS92S{REG:02X}sS93RRNpZ',
    # Or the 'w' might be the whole operation
    f'w{I2C_ADDR:02X}{REG:02X}02Z',  # addr,reg,count
    f'w{0x92:02X}{REG:02X}02Z',      # write_addr,reg,count
]

for tc in test_cmds:
    init()
    resp = cmd(tc, 0.15)
    if resp and len(resp) > 2:
        print(f"   {tc}: {resp!r}")

print("\n4. What about BLOCK READ command?")
print("   SMBus Block Read: [S][ADDR+W][CMD][Sr][ADDR+R][LEN][D0]...[DN][P]")

init()

# Try block read format
block_cmds = [
    f'b{I2C_ADDR:02X}{REG:02X}02Z',   # block, addr, reg, count
    f'B{I2C_ADDR:02X}{REG:02X}02Z',   
    f'b02{I2C_ADDR:02X}{REG:02X}Z',   # count first
    f'B02{I2C_ADDR:02X}{REG:02X}Z',
]

for bc in block_cmds:
    init()
    resp = cmd(bc, 0.15)
    if resp and len(resp) > 2 and resp != b'N\n':
        print(f"   {bc}: {resp!r}")

print("\n5. Look for HELP or info command:")
init()

help_cmds = ['?Z', 'HZ', 'hZ', 'helpZ', 'HELPZ', 'infoZ', 'INFOZ', 'verZ', 'VERZ', 'vZ', 'VZ']
for hc in help_cmds:
    init()
    resp = cmd(hc, 0.2)
    if resp and len(resp) > 5:
        print(f"   {hc}: {resp[:100]!r}...")

print("\n6. Multi-read with clock continuation:")
init()

# What if we read, but don't stop, then read more?
# Start transaction
resp = cmd('sS92S23sS93RpZ', 0.15)  # Read once, stop
print(f"   First read: {resp!r}")

resp = cmd('sS93RpZ', 0.15)  # Just send read addr and read
print(f"   Read only (no reg): {resp!r}")

# Try continuing reads after first
init()
resp = cmd('sS92S23sS93RZ', 0.15)  # Read once, no stop
print(f"   Read, no stop: {resp!r}")

resp = cmd('RZ', 0.1)  # Read more
print(f"   Continue read 1: {resp!r}")

resp = cmd('RZ', 0.1)  # Read more
print(f"   Continue read 2: {resp!r}")

resp = cmd('NpZ', 0.1)  # NACK and stop
print(f"   Final NACK stop: {resp!r}")

print("\n7. Check if there's a binary mode toggle:")
init()

# Some adapters use ctrl characters to switch modes
binary_toggles = [b'\x1b', b'\x00', b'\x01', b'\xff']
for bt in binary_toggles:
    h.write(bt)
    time.sleep(0.1)
    rx = h.getQueueStatus()
    if rx > 0:
        resp = h.read(rx)
        if len(resp) > 2:
            print(f"   Binary toggle {bt}: {resp[:50]!r}")

h.close()

print("\n" + "="*70)
print("\nSUMMARY OF FINDINGS:")
print("  - Standard read (RN): Returns 1 byte only")
print("  - Double read (RRN): Still returns 1 byte")
print("  - 'w' command: Seems SMBus-related but not word read")
print("  - Step-by-step: Cannot continue reads after Z")
print("="*70)
