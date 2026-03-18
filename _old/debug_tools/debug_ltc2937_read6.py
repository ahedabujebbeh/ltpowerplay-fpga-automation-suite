"""
A1 appears to be some kind of status/prefix byte.
Let's figure out how to get the full word.
"""
import serial
import time

I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def send_cmd(cmd, delay=0.1):
    ser.reset_input_buffer()
    if isinstance(cmd, str):
        cmd = cmd.encode()
    ser.write(cmd)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
for _ in range(3):
    send_cmd(b'MI', 0.2)
send_cmd(b'X4', 0.1)

print("Extracting Full Word Read")
print("="*60)

# Theory: A1 is some prefix/status byte
# The pattern with C02 is: A1 + LSB
# We need to get LSB + MSB

# Let's try increasing the read count
print("\n--- Trying larger byte counts ---")
for count in range(1, 8):
    cmd = f'C0{count}sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.15)
    print(f"  C0{count}: {resp!r}")

print("\n--- What does 'A1' mean? ---")
# A1 in binary = 10100001
# Could be: ACK received (bit pattern), or register address echo, or ??
# 0xA1 = 161 = could be 0x92 + something?

# Let's see what happens with different addresses
print("\n--- Does A1 change with address? ---")
for addr in [0x48, 0x49, 0x4A]:
    wa = addr << 1
    ra = wa | 1
    # First check if device at this address ACKs
    probe = send_cmd(f'sS{wa:02X}pZ', 0.05)
    if b'N' in probe:
        print(f"  Addr 0x{addr:02X}: No device (NACK)")
        continue
    
    cmd = f'C02sS{wa:02X}S{0x23:02X}sS{ra:02X}RNpZ'
    resp = send_cmd(cmd, 0.1)
    print(f"  Addr 0x{addr:02X}: {resp!r}")

print("\n--- Key insight: A1 might mean ACK! ---")
# In ASCII: 'A' = 0x41, '1' = 0x31
# So "A1" as a string is ASCII characters, not hex bytes
# Let's think: the adapter outputs:
#   - Hex bytes for data it reads
#   - 'N' for NACK
#   - 'A' for ACK???

# If 'A' means ACK and '1' means... something?
# Let's decode differently

print("\n--- Raw byte analysis ---")
cmd = f'C04sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.15)
print(f"  Raw bytes: {[hex(b) for b in resp]}")
print(f"  As chars:  {[chr(b) if 32 <= b < 127 else f'0x{b:02x}' for b in resp]}")

# The response 'A157' is actually bytes [0x41, 0x31, 0x35, 0x37]
# Which in ASCII is: 'A', '1', '5', '7'
# So '57' is the hex representation of the LSB (0x57)
# And 'A1' might be... what?

print("\n--- Testing without C prefix ---")
# Standard read gives us just the hex bytes
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  Standard RN: {resp!r} = bytes {[hex(b) for b in resp]}")

# So standard read gives b'57' = [0x35, 0x37] = ASCII '5' '7' = 0x57

print("\n--- Try reading MSB by continuing read ---")
# What if we need more R's?
for num_reads in range(1, 6):
    reads = 'R' * num_reads + 'N'
    cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}{reads}pZ'
    resp = send_cmd(cmd, 0.15)
    print(f"  {reads}: {resp!r}")

print("\n--- Use ftd2xx directly to compare ---")
try:
    import ftd2xx as ftd
    
    # Close serial first
    ser.close()
    time.sleep(0.5)
    
    h = ftd.open(0)
    h.resetDevice()
    time.sleep(0.5)
    h.setBaudRate(460800)
    h.setDataCharacteristics(8, 0, 0)
    h.setTimeouts(500, 500)
    h.purge(3)
    time.sleep(0.2)
    
    def ftd_cmd(cmd, wait=0.1):
        h.purge(3)
        h.write(cmd.encode() if isinstance(cmd, str) else cmd)
        time.sleep(wait)
        rx = h.getQueueStatus()
        return h.read(rx) if rx > 0 else b''
    
    # Init
    for _ in range(3):
        ftd_cmd('MI', 0.2)
    ftd_cmd('X4', 0.1)
    
    # Test read
    print("\n  ftd2xx direct read:")
    for reg, expected in [(0x23, 0x0457), (0x00, 0x3AA8)]:
        # Two-transaction read
        ftd_cmd(f'sS{WRITE_ADDR:02X}S{reg:02X}pZ', 0.05)
        resp = ftd_cmd(f'sS{READ_ADDR:02X}RNpZ', 0.1)
        print(f"    Reg 0x{reg:02X}: {resp!r} (expect {expected:04X})")
    
    h.close()
    print("\n  ftd2xx test complete")
    
except Exception as e:
    print(f"  ftd2xx test failed: {e}")
    ser = serial.Serial('COM4', 460800, timeout=1.0)

print("\n" + "="*60)
print("SUMMARY")
print("="*60)
print("- RN read gives us 2 hex chars = 1 byte (LSB)")
print("- We need to read 2 bytes for full word")
print("- The 'A1' prefix from C02 is mysterious")
print("- Next: try reading MSB from reg+1? Or try block read?")

if 'ser' in dir() and ser.is_open:
    ser.close()
