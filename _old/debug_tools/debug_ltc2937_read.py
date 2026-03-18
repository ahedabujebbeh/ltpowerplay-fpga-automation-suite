"""
Debug script to find working read command format for LTC2937
"""
import serial
import time

# LTC2937 at address 0x49
I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

print(f"LTC2937 Debug Read Test")
print(f"I2C Address: 0x{I2C_ADDR:02X}")
print(f"Write Addr:  0x{WRITE_ADDR:02X}")
print(f"Read Addr:   0x{READ_ADDR:02X}")
print("="*60)

# Open serial port
ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def send_cmd(cmd, delay=0.1):
    """Send command and return response"""
    ser.reset_input_buffer()
    if isinstance(cmd, str):
        cmd = cmd.encode()
    ser.write(cmd)
    time.sleep(delay)
    resp = ser.read(ser.in_waiting)
    return resp

def test_read(description, cmd, delay=0.1):
    """Test a read command and show results"""
    resp = send_cmd(cmd, delay)
    resp_hex = resp.hex() if resp else "empty"
    resp_ascii = resp.decode('ascii', errors='replace') if resp else "empty"
    print(f"\n{description}")
    print(f"  CMD: {cmd}")
    print(f"  RAW: {resp!r}")
    print(f"  HEX: {resp_hex}")
    print(f"  ASC: {resp_ascii}")
    return resp

# Initialize adapter
print("\n--- Initializing DC1613A ---")
for _ in range(3):
    send_cmd(b'MI', 0.2)

# Set I2C speed
send_cmd(b'X4', 0.1)

# Set write address
send_cmd(f'w{WRITE_ADDR:02X}Z'.encode(), 0.05)

print("\n" + "="*60)
print("TESTING DIFFERENT READ COMMAND FORMATS")
print("Reading DEVICE_ID register (0x23) - should be 0x0457")
print("="*60)

REG = 0x23  # DEVICE_ID register

# Test 1: Original format with 's' for repeated start
test_read("Test 1: sS...sS format (old)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ')

# Test 2: Use 'r' for repeated start
test_read("Test 2: sS...rS format (repeated start)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}rS{READ_ADDR:02X}RNpZ')

# Test 3: Two separate transactions
print("\n--- Test 3: Two separate transactions ---")
resp1 = test_read("  3a: Write register address",
                  f'sS{WRITE_ADDR:02X}S{REG:02X}pZ')
resp2 = test_read("  3b: Read 2 bytes",
                  f'sS{READ_ADDR:02X}RNpZ')

# Test 4: Use 'r' without 'S' after it
test_read("Test 4: sS...r{addr} format",
          f'sS{WRITE_ADDR:02X}S{REG:02X}r{READ_ADDR:02X}RNpZ')

# Test 5: Read with RR (read+ack, read+ack) then N
test_read("Test 5: RRN format (3 reads)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}rS{READ_ADDR:02X}RRNpZ')

# Test 6: Just RR (2 reads with ack)
test_read("Test 6: RR format (2 reads with ack)",
          f'sS{WRITE_ADDR:02X}S{REG:02X}rS{READ_ADDR:02X}RRpZ')

# Test 7: Check if device responds at all - simple address probe
test_read("Test 7: Simple address probe (write addr)",
          f'sS{WRITE_ADDR:02X}pZ')

test_read("Test 8: Simple address probe (read addr)",
          f'sS{READ_ADDR:02X}pZ')

# Test 9: Try block read format
test_read("Test 9: Block read B02",
          f'sS{WRITE_ADDR:02X}S{REG:02X}rS{READ_ADDR:02X}B02pZ')

# Test 10: Check adapter status
test_read("Test 10: Adapter status 'y'",
          'yZ')

# Test 11: Try with longer delays
print("\n--- Test 11: With longer delays ---")
ser.reset_input_buffer()
ser.write(f'sS{WRITE_ADDR:02X}S{REG:02X}pZ'.encode())
time.sleep(0.2)
ser.read(ser.in_waiting)

ser.reset_input_buffer()
ser.write(f'sS{READ_ADDR:02X}RNpZ'.encode())
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"  With 200ms delays: {resp!r} hex={resp.hex() if resp else 'empty'}")

# Test 12: Check what 'N' means in response
print("\n--- Test 12: Understanding 'N' in response ---")
# Read from a non-existent address to confirm NACK format
test_read("  12a: Read from addr 0x10 (should NACK)",
          f'sS20RNpZ')  # 0x10 << 1 | 1 = 0x21... wait let me fix: 0x10 write = 0x20

test_read("  12b: Read from addr 0x5B (known LTC device?)",
          f'sSB7RNpZ')  # 0x5B << 1 | 1 = 0xB7

# Test 13: I2C bus scan for the LTC2937
print("\n--- Test 13: Quick I2C scan near 0x49 ---")
for addr in [0x48, 0x49, 0x4A, 0x4B]:
    write_addr = addr << 1
    resp = send_cmd(f'sS{write_addr:02X}pZ', 0.05)
    ack = "ACK" if b'N' not in resp else "NACK"
    print(f"  0x{addr:02X}: {ack} (resp: {resp!r})")

ser.close()
print("\n" + "="*60)
print("Test complete!")
