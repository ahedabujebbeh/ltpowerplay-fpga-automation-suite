"""
The device ACKs write addr (0x92) but NACKs read addr (0x93).
This could mean:
1. Device is in a mode that disables reads
2. There's a hardware issue with SDA during read phase  
3. The DC1613A isn't properly tristate-ing SDA for reads

Let's try using the smbus2 library with a different approach.
Or let's try the 'Q' (query) command of DC1613A which may read differently.
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

ser = serial.Serial(PORT, BAUD, timeout=1.0)
time.sleep(0.3)

# Init
for _ in range(3):
    ser.write(b'MI')
    time.sleep(0.2)
    ser.read(ser.in_waiting)

print("Testing DC1613A specific commands...\n")

# Get help/list of commands
ser.reset_input_buffer()
ser.write(b'?')
time.sleep(0.3)
resp = ser.read(ser.in_waiting)
print(f"Help (?): {resp[:200]!r}...")

# Try 'Q' command (if it exists for query)
ser.reset_input_buffer()
ser.write(b'Q')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\nQ command: {resp!r}")

# Try using the 'g' command (get/read)
ser.reset_input_buffer()
ser.write(b'g92Z')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\ng92Z: {resp!r}")

# Try 'R' command directly
ser.reset_input_buffer()
ser.write(b'R93Z')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\nR93Z: {resp!r}")

# What about reading the DC1613A registers itself?
ser.reset_input_buffer()
ser.write(b'v')  # version?
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\nv (version?): {resp!r}")

# Maybe there's a 'b' command for byte read
ser.reset_input_buffer()
ser.write(b'b93Z')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\nb93Z: {resp!r}")

# Try SMBus-style commands
# DC1613A might have specific SMBus commands
ser.reset_input_buffer()
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Send SMBus Read Word command: a = address, r = register, W = word read
ser.reset_input_buffer()
ser.write(b'a92r1FW')  # hypothetical SMBus word read
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"\na92r1FW: {resp!r}")

# Check if there's clock stretching issues - set very slow speed
ser.write(b'X1')  # slowest
time.sleep(0.1)
ser.read(ser.in_waiting)

# Now try read again
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.write(b'sS92S1FpZ')  # Set pointer
time.sleep(0.1)
ser.read(ser.in_waiting)
ser.write(b'r93Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS93nNpZ')
time.sleep(0.5)  # long wait
resp = ser.read(ser.in_waiting)
print(f"\nSlow read: {resp!r}")

ser.close()
