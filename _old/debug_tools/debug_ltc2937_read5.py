"""
Investigating the C02 word read command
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

print("Testing C02 Word Read")
print("="*60)

# Test multiple registers with C02 prefix
test_cases = [
    (0x23, "DEVICE_ID", 0x0457),  # LSB=0x57, MSB=0x04
    (0x00, "WRITE_PROT", 0x3AA8),  # LSB=0xA8, MSB=0x3A
    (0x10, "V1_SEQ", 0x0000),      # LSB=0x00, MSB=0x00
    (0x01, "SPECIAL_LOT", 0x2313), # LSB=0x13, MSB=0x23
]

print("\n--- With C02 prefix (read 2 bytes) ---")
print(f"{'REG':<6} {'NAME':<15} {'EXPECTED':<10} {'RAW':<12} {'PARSED'}")
print("-"*60)

for reg, name, expected in test_cases:
    # C02 = set read count to 2?
    cmd = f'C02sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.1)
    resp_str = resp.decode('ascii', errors='replace').strip()
    
    parsed = "?"
    try:
        # First try: bytes are in order LSB MSB
        if len(resp_str) >= 4:
            lsb = int(resp_str[0:2], 16)
            msb = int(resp_str[2:4], 16)
            val1 = (msb << 8) | lsb
            parsed = f"0x{val1:04X} (LSB first)"
    except:
        pass
    
    print(f"0x{reg:02X}   {name:<15} 0x{expected:04X}     '{resp_str}'     {parsed}")

print("\n--- Different byte counts ---")
for count in ['01', '02', '03', '04']:
    cmd = f'C{count}sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.1)
    print(f"  C{count}: {resp!r}")

print("\n--- Without Z in count command ---")
cmd = f'C02sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  C02 inline: {resp!r}")

# Try with Z after C02
send_cmd('C02Z', 0.05)
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  C02Z then read: {resp!r}")

print("\n--- Understanding the 'A1' byte ---")
# A1 in hex = 161 decimal
# If we're seeing A157, maybe:
#  - A1 is actually valid data
#  - A1 is ACK status byte
#  - A1 is garbage

# Let's test with a known register where MSB should be 0x00
cmd = f'C02sS{WRITE_ADDR:02X}S{0x10:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  V1_SEQ (0x0000): {resp!r}")

# What if the first byte is ACK indicator?
print("\n--- Checking if first byte is status ---")
# Read same register multiple times
for i in range(5):
    cmd = f'C02sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.08)
    print(f"  Read {i+1}: {resp!r}")

print("\n--- Try just RR (two reads with ACK) ---")
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RRpZ'
resp = send_cmd(cmd, 0.1)
print(f"  RR: {resp!r}")

# Add N for NACK on last
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RRNpZ'  
resp = send_cmd(cmd, 0.1)
print(f"  RRN: {resp!r}")

print("\n--- Special: Read using ftd2xx directly for comparison ---")
print("  (This would require ftd2xx library)")

ser.close()
print("\nDone!")
