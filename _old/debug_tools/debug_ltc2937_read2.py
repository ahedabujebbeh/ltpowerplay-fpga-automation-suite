"""
Debug script - found that sS...sS format works!
Now let's get the full 2-byte word read working.
"""
import serial
import time

I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

print(f"LTC2937 Read Test - Refining the working format")
print("="*60)

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def send_cmd(cmd, delay=0.1):
    ser.reset_input_buffer()
    if isinstance(cmd, str):
        cmd = cmd.encode()
    ser.write(cmd)
    time.sleep(delay)
    resp = ser.read(ser.in_waiting)
    return resp

def test_read(description, cmd, delay=0.1):
    resp = send_cmd(cmd, delay)
    resp_hex = resp.hex() if resp else "empty"
    resp_ascii = resp.decode('ascii', errors='replace').strip()
    print(f"{description}")
    print(f"  CMD: {cmd}")
    print(f"  ASC: '{resp_ascii}' | HEX: {resp_hex}")
    return resp_ascii

# Initialize
for _ in range(3):
    send_cmd(b'MI', 0.2)
send_cmd(b'X4', 0.1)
send_cmd(f'w{WRITE_ADDR:02X}Z'.encode(), 0.05)

print("\n--- Testing word read formats (register 0x23 = DEVICE_ID) ---")
print("Expected: 0x0457 (LSB=0x57, MSB=0x04)")
print()

REG = 0x23

# The working format gave us '57' with RN
# Let's try RRN to get 2 bytes with ACK then NACK
test_read("RN (1 read NACK)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ')

test_read("RRN (read ACK, read NACK)",  
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRNpZ')

test_read("RRRRN (4 reads, last NACK)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRRRNpZ')

# Maybe we need to read LSB then MSB separately
print("\n--- Two byte read ---")

# SMBus word read: write cmd, read LSB, read MSB
# Try with block count
test_read("B02 (block read 2 bytes)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}B02pZ')

# Try X02 for count
test_read("X02 before read",
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}X02RRNpZ')

print("\n--- Read multiple registers to verify ---")
for reg, name, expected in [(0x23, "DEVICE_ID", 0x0457), 
                             (0x00, "WRITE_PROT", 0x3AA8),
                             (0x10, "V1_SEQ", 0x0000)]:
    resp = test_read(f"Reg 0x{reg:02X} ({name}), expect 0x{expected:04X}",
                     f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RRNpZ')
    # Try to parse
    try:
        if len(resp) >= 4 and 'N' not in resp[:4]:
            lsb = int(resp[0:2], 16)
            msb = int(resp[2:4], 16)
            value = (msb << 8) | lsb
            print(f"    → Parsed: LSB=0x{lsb:02X}, MSB=0x{msb:02X} = 0x{value:04X}")
    except:
        pass
    print()

ser.close()
print("Done!")
