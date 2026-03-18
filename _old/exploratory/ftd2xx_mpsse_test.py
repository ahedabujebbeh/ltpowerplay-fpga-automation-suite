"""
Direct MPSSE I2C implementation using ftd2xx
This bypasses the DC1613A ASCII protocol and talks directly to the FTDI chip
"""
import time
import struct

try:
    import ftd2xx as ftd
except ImportError:
    print("ftd2xx not available")
    exit(1)

# MPSSE Commands
MPSSE_WRITE_NEG = 0x01  # Write TDI/DO on negative clock edge
MPSSE_READ_NEG = 0x04   # Read TDO/DI on negative clock edge  
MPSSE_LSB_FIRST = 0x08  # LSB first
MPSSE_WRITE_TMS = 0x40  # Write TMS
MPSSE_CMD_SET_BITS_LOW = 0x80
MPSSE_CMD_SET_BITS_HIGH = 0x82
MPSSE_CMD_GET_BITS_LOW = 0x81
MPSSE_CMD_GET_BITS_HIGH = 0x83
MPSSE_SEND_IMMEDIATE = 0x87
MPSSE_DISABLE_DIV5 = 0x8A
MPSSE_ENABLE_DIV5 = 0x8B
MPSSE_ENABLE_3PHASE = 0x8C
MPSSE_DISABLE_3PHASE = 0x8D
MPSSE_CLK_BYTES_OR = 0x10  # Clock bytes out on -ve clk, MSB first
MPSSE_CLK_BYTES_IR = 0x20  # Clock bytes in on +ve clk, MSB first
MPSSE_CLK_BITS = 0x4B  # Clock bits in/out

I2C_ADDR = 0x49
WRITE_ADDR = (I2C_ADDR << 1)       # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1    # 0x93

print("="*70)
print("FTDI MPSSE DIRECT I2C ACCESS")
print("="*70)

# Open device
print("\nOpening FTDI device...")
try:
    h = ftd.open(0)
    print(f"  Device: {h.getDeviceInfo()}")
except Exception as e:
    print(f"  Failed to open: {e}")
    exit(1)

# Reset
h.resetDevice()
time.sleep(0.1)

# Check if we can use MPSSE
info = h.getDeviceInfo()
print(f"  Type: {info['type']}")

# For now, let's go back to the ASCII protocol but be more thorough
# First, let's understand what 'C' command does

print("\n" + "="*70)
print("INVESTIGATING THE 'C' COMMAND")
print("="*70)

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

# Initialize
for _ in range(3):
    cmd('MI', 0.2)
cmd('X4', 0.1)

print("\nTesting what different C values do:")
REG = 0x23  # DEVICE_ID

# The 'C' command seems to change something about the response
for c_val in ['00', '01', '02', '03', '04', '05', '10', '20', 'FF']:
    resp = cmd(f'C{c_val}sS92S{REG:02X}sS93RNpZ', 0.15)
    resp_str = resp.decode('ascii', errors='replace')
    hex_chars = ''.join([c for c in resp_str if c in '0123456789ABCDEFabcdef'])
    print(f"  C{c_val}: raw={resp[:15]!r:<20} hex='{hex_chars}'")

print("\n" + "="*70)
print("TRYING DIFFERENT READ ACCUMULATION METHODS")
print("="*70)

# Reset
cmd('MI', 0.2)
cmd('X4', 0.1)

# What if we need to read into a buffer and then fetch it?
print("\n1. Set buffer size then read:")
cmd('B02Z', 0.05)  # Set buffer to 2?
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   After B02: {resp!r}")

print("\n2. Try 'L' for length setting:")
cmd('MI', 0.2)
cmd('X4', 0.1)
cmd('L02Z', 0.05)
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   After L02: {resp!r}")

print("\n3. Try 'F' for fetch or format:")
cmd('MI', 0.2)
cmd('X4', 0.1)
resp = cmd(f'F02sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   F02: {resp!r}")

print("\n4. Analyze C02 response in detail:")
cmd('MI', 0.2)
cmd('X4', 0.1)

# Read multiple times to see if pattern is consistent
print("   Reading 5 times with C02:")
for i in range(5):
    resp = cmd(f'C02sS92S{REG:02X}sS93RNpZ', 0.15)
    bytes_list = [f'{b:02X}' for b in resp]
    print(f"   {i+1}: bytes={bytes_list} ascii='{resp.decode('ascii', errors='replace')}'")

print("\n5. What if we need MORE R's to clock out the data?")
cmd('MI', 0.2)
cmd('X4', 0.1)
for num_r in range(1, 10):
    r_str = 'R' * num_r + 'N'
    resp = cmd(f'sS92S{REG:02X}sS93{r_str}pZ', 0.2)
    hex_chars = ''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])
    print(f"   {r_str:<12}: hex='{hex_chars}' ({len(hex_chars)} chars)")

print("\n" + "="*70)
print("TRYING BLOCK/BULK READ COMMANDS")
print("="*70)

cmd('MI', 0.2)
cmd('X4', 0.1)

# Some I2C bridges have bulk read commands
bulk_cmds = [
    'G',  # Get
    'g',  
    'T',  # Transfer
    't',
    'D',  # Data
    'd',
    'A',  # Auto
    'a',
    'U',  # Bulk
    'u',
]

for bc in bulk_cmds:
    resp = cmd(f'{bc}02sS92S{REG:02X}sS93RNpZ', 0.1)
    if resp and resp not in [b'\n', b'N', b'NN', b'']:
        hex_chars = ''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])
        if hex_chars:
            print(f"  {bc}02: hex='{hex_chars}' raw={resp[:20]!r}")

print("\n" + "="*70)
print("TRYING TO FIND MSB IN C02 RESPONSE")
print("="*70)

cmd('MI', 0.2)
cmd('X4', 0.1)

# C02 gave us 'A157' - let's see if A1 is consistent or data-dependent
print("\nReading different registers with C02 to see if 'A1' changes:")
regs_to_test = [
    (0x23, "DEVICE_ID", 0x0457),   # LSB=57, MSB=04
    (0x00, "WRITE_PROT", 0x3AA8),  # LSB=A8, MSB=3A
    (0x10, "V1_SEQ", 0x0000),      # LSB=00, MSB=00
    (0x01, "SPECIAL_LOT", 0x2313), # LSB=13, MSB=23
]

print(f"\n{'REG':<6} {'NAME':<15} {'EXPECTED':<12} {'C02 RESP':<15} {'ANALYSIS'}")
print("-"*70)

for reg, name, expected in regs_to_test:
    exp_lsb = expected & 0xFF
    exp_msb = (expected >> 8) & 0xFF
    
    resp = cmd(f'C02sS92S{reg:02X}sS93RNpZ', 0.15)
    resp_str = resp.decode('ascii', errors='replace')
    
    # Parse response
    # If format is [prefix][LSB], check if prefix contains MSB
    analysis = ""
    if len(resp_str) >= 4:
        first_byte_str = resp_str[0:2]  # 'A1' or similar
        second_byte_str = resp_str[2:4]  # '57' or similar
        
        try:
            # What if first part is MSB and second is LSB?
            b1 = int(first_byte_str, 16) if first_byte_str.isalnum() else None
            b2 = int(second_byte_str, 16)
            
            # Check different interpretations
            if b2 == exp_lsb:
                if b1 == exp_msb:
                    analysis = f"✓✓ MSB={b1:02X} LSB={b2:02X} PERFECT!"
                else:
                    analysis = f"LSB✓ prefix={first_byte_str}"
            else:
                analysis = f"?? got {resp_str}"
        except:
            analysis = f"parse err: {resp_str}"
    else:
        analysis = f"short: {resp_str}"
    
    print(f"0x{reg:02X}   {name:<15} 0x{expected:04X}       '{resp_str}'        {analysis}")

# Final check: is the 'A1' = ACK + '1' for 1 byte?
print("\n\nHYPOTHESIS: 'A' might mean ACK, '1' might mean count or status")
print("Let's try without C prefix and see the difference:")

cmd('MI', 0.2)
cmd('X4', 0.1)
resp_no_c = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
resp_c02 = cmd(f'C02sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"  Without C: {resp_no_c!r}")
print(f"  With C02:  {resp_c02!r}")

h.close()
print("\n" + "="*70)
