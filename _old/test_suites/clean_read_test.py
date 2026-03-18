"""
Clean read test with proper initialization
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

# Fresh connection
ser = serial.Serial(PORT, BAUD, timeout=1.0)
time.sleep(0.5)

# Clear any garbage
ser.reset_input_buffer()
ser.reset_output_buffer()

# Initialize - send MI multiple times
print("Initializing DC1613A...")
for _ in range(3):
    ser.write(b'MI')
    time.sleep(0.3)
    ser.read(ser.in_waiting)

# Verify we're connected
ser.reset_input_buffer()
ser.write(b'i')
time.sleep(0.2)
info = ser.read(ser.in_waiting)
print(f"Info: {info}")

if b'DC1613' not in info:
    print("ERROR: DC1613A not responding correctly!")
    ser.close()
    exit(1)

# Set I2C speed to 100kHz (slower, more reliable)
ser.write(b'X4')
time.sleep(0.1)
ser.read(ser.in_waiting)
print("Set I2C speed to 100kHz")

# Set write address
ser.write(b'w92Z')
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"Set write addr 0x92: {resp!r}")

# Try to verify device is there by writing to it
print("\n=== Checking device presence ===")
ser.reset_input_buffer()
ser.write(b'sS92pZ')
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"Address probe (sS92pZ): {resp!r}")
# Empty response or just \n means ACK (success)
# 'N' in response means NACK (device not found)

if b'N' in resp:
    print("WARNING: Device NACK'd the address!")
else:
    print("Device ACK'd the address - it's present")

# Write register 0x1F to set pointer
print("\n=== Setting read pointer to STATUS (0x1F) ===")
ser.reset_input_buffer()
ser.write(b'sS92S1FpZ')
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"Write 0x1F (sS92S1FpZ): {resp!r}")

# Now try different read approaches
print("\n=== Attempting reads ===")

# Approach 1: Set read addr then read
print("\n1. Separate read transaction:")
ser.write(b'r93Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS93nNpZ')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"   sS93nNpZ: {resp!r}")
# Parse hex
hex_str = ''.join(c for c in resp.decode(errors='replace') if c in '0123456789ABCDEFabcdef')
if hex_str:
    print(f"   Hex: {hex_str}")

# Approach 2: Combined transaction with repeated start
print("\n2. Combined with repeated start:")
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS92S1FsS93nNpZ')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"   sS92S1FsS93nNpZ: {resp!r}")
hex_str = ''.join(c for c in resp.decode(errors='replace') if c in '0123456789ABCDEFabcdef')
if hex_str:
    print(f"   Hex: {hex_str}")

# Approach 3: Try just one byte read
print("\n3. Single byte read:")
ser.write(b'w92Z')
time.sleep(0.05)
ser.write(b'sS92S1FpZ')  # write pointer
time.sleep(0.1)
ser.read(ser.in_waiting)
ser.write(b'r93Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS93NpZ')  # read 1 byte with NACK
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"   sS93NpZ: {resp!r}")

# Let me try to write something and verify
print("\n=== Write test ===")
# Write 0x0000 to CLEAR_ALERTB (0x24) - this should clear alerts
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS92S24S00S00pZ')  # Write 0x0000 to reg 0x24
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"Write to 0x24: {resp!r}")

ser.close()
print("\nDone")
