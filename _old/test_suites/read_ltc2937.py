"""Properly read LTC2937 with better timing"""
import serial
import time

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.2)

def cmd(c, delay=0.1):
    ser.reset_input_buffer()
    ser.write(c.encode())
    time.sleep(delay)
    resp = ser.read(ser.in_waiting)
    return resp

# Initialize
print("Initializing DC1613A...")
cmd('MI', 0.3)
cmd('MI', 0.3)

# Get info
resp = cmd('i', 0.2)
print(f"Info: {resp}")

# Set I2C speed - try slower (100kHz)
cmd('X4', 0.1)  # X4 = 100kHz, X6 = 400kHz

# Set write address
cmd('w92Z', 0.1)

print("\nTrying to read V1_THR (0x10)...")

# Method 1: Combined SMBus read
ser.reset_input_buffer()
ser.write(b'sS92S10sS93nNpZ')
time.sleep(0.3)
resp = ser.read(ser.in_waiting)
print(f"Method 1 (combined): {repr(resp)}")

# Method 2: Separate write then read
cmd('w92Z', 0.05)
ser.reset_input_buffer()
ser.write(b'sS92S10pZ')  # Write register address with stop
time.sleep(0.1)
resp1 = ser.read(ser.in_waiting)
print(f"  Write reg: {repr(resp1)}")

cmd('r93Z', 0.05)  # Set read address
ser.reset_input_buffer()
ser.write(b'sS93nNpZ')  # Read 2 bytes
time.sleep(0.2)
resp2 = ser.read(ser.in_waiting)
print(f"  Read data: {repr(resp2)}")

# Parse hex from response
hex_chars = [c for c in resp2.decode(errors='replace') if c in '0123456789ABCDEFabcdef']
print(f"  Hex chars: {hex_chars}")
if len(hex_chars) >= 4:
    lsb = int(hex_chars[0] + hex_chars[1], 16)
    msb = int(hex_chars[2] + hex_chars[3], 16)
    val = (msb << 8) | lsb
    print(f"  V1_THR = 0x{val:04X}")

# Method 3: Try without repeated start - just read after setting pointer
print("\nMethod 3: Read with longer delays...")
cmd('w92Z', 0.1)
ser.reset_input_buffer()
ser.write(b'sS92S10pZ')
time.sleep(0.2)
r1 = ser.read(ser.in_waiting)
print(f"  Set pointer: {repr(r1)}")

time.sleep(0.1)
cmd('r93Z', 0.1)
ser.reset_input_buffer() 
ser.write(b'sS93nNpZ')
time.sleep(0.3)
r2 = ser.read(ser.in_waiting)
print(f"  Read: {repr(r2)}")

hex_chars = [c for c in r2.decode(errors='replace') if c in '0123456789ABCDEFabcdef']
if len(hex_chars) >= 4:
    lsb = int(hex_chars[0] + hex_chars[1], 16)
    msb = int(hex_chars[2] + hex_chars[3], 16)
    val = (msb << 8) | lsb
    print(f"  V1_THR = 0x{val:04X}")

ser.close()
