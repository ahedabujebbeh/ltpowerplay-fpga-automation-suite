"""
More read debugging - try to understand why reads NACK
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

ser = serial.Serial(PORT, BAUD, timeout=1.0)
time.sleep(0.3)

# Clear and init
for _ in range(3):
    ser.write(b'MI')
    time.sleep(0.2)
    ser.read(ser.in_waiting)

# Slow I2C
ser.write(b'X2')  # Very slow
time.sleep(0.1)
ser.read(ser.in_waiting)

print("=== Read debugging ===\n")

# Set address
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Test 1: Is the read address even sent correctly?
# Try different read address formats
print("Testing different read address approaches:\n")

tests = [
    ("Basic read addr", "r93Z", "sS93NpZ"),
    ("Just read byte", "w92Z", "sS93NpZ"),
    ("Odd read addr", "r93Z", "sS93npZ"),  # lowercase n
    ("Direct 93", "w93Z", "sS93NpZ"),  # set 93 directly (wrong but test)
]

for name, setup, read_cmd in tests:
    ser.reset_input_buffer()
    ser.write(setup.encode())
    time.sleep(0.05)
    ser.read(ser.in_waiting)
    ser.reset_input_buffer()
    ser.write(read_cmd.encode())
    time.sleep(0.2)
    resp = ser.read(ser.in_waiting)
    print(f"{name:20}: setup={setup!r:10} read={read_cmd!r:15} -> {resp!r}")

# Test 2: Maybe the device needs a command sent first?
print("\n\nTrying with CLEAR_ALERTB (0x24) command first:")
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Send CLEAR_ALERTB command
ser.reset_input_buffer()
ser.write(b'sS92S24pZ')
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"CLEAR_ALERTB: {resp!r}")

# Now try read
time.sleep(0.5)
ser.write(b'r93Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS93NpZ')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"Read after cmd: {resp!r}")

# Test 3: Try the undocumented commands first, then read
print("\n\nTrying after 0x2E command:")
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS92S2EpZ')
time.sleep(0.5)
resp = ser.read(ser.in_waiting)
print(f"0x2E cmd: {resp!r}")

# Read STATUS
ser.write(b'sS92S1FpZ')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.write(b'r93Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS93nNpZ')
time.sleep(0.3)
resp = ser.read(ser.in_waiting)
print(f"Read STATUS: {resp!r}")

# Test 4: What if we try reading with the device in a specific state?
print("\n\nTrying block read format (SMBus block read):")
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
# Block read: write addr, write reg, restart, read addr, read count, read data...
ser.reset_input_buffer()
# For SMBus word read with PEC maybe?
ser.write(b'sS92S1FsS93nnnNpZ')  # Read 4 bytes (count + 2 data + pec?)
time.sleep(0.3)
resp = ser.read(ser.in_waiting)
print(f"Block read: {resp!r}")

ser.close()
print("\nDone")
