"""
Read LTC2937 using working format discovered
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

ser = serial.Serial(PORT, BAUD, timeout=1.0)
time.sleep(0.2)

def cmd(c, delay=0.2):
    ser.reset_input_buffer()
    ser.write(c.encode())
    time.sleep(delay)
    resp = ser.read(ser.in_waiting)
    return resp

# Initialize
cmd('MI', 0.3)
cmd('MI', 0.3)
cmd('X6', 0.1)

print("=== Reading LTC2937 registers ===\n")

# Set write address
cmd('w92Z')

def read_reg(reg, name=""):
    """Read a 16-bit register using the format that worked"""
    # sS92S{reg}sS93nnpZ - but we need to also get the data back
    # The 'n' command reads a byte with ACK, 'N' reads with NACK
    # Response should include the hex bytes read
    
    ser.reset_input_buffer()
    c = f'sS92S{reg:02X}sS93nNpZ'
    ser.write(c.encode())
    time.sleep(0.2)
    resp = ser.read(ser.in_waiting)
    
    # Parse response - look for hex digits
    resp_str = resp.decode(errors='replace')
    hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
    
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        val = (msb << 8) | lsb
        print(f"Reg 0x{reg:02X} ({name:12}): 0x{val:04X}  raw={resp!r}")
        return val
    else:
        print(f"Reg 0x{reg:02X} ({name:12}): FAILED   raw={resp!r} hex={hex_chars}")
        return None

# Try different command formats
print("Testing format: sS92S{reg}sS93nNpZ")
read_reg(0x1F, "STATUS")

print("\nTesting format: sS92S{reg}sS93nnpZ (both ACK)")
ser.reset_input_buffer()
ser.write(b'sS92S1FsS93nnpZ')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r}")

print("\nTesting format with stop after write: sS92S{reg}pZsS93nNpZ")
ser.reset_input_buffer()
ser.write(b'sS92S1FpZ')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.write(b'sS93nNpZ')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r}")

print("\nLet me try reading one byte at a time:")
cmd('w92Z')
ser.reset_input_buffer()
ser.write(b'sS92S1FpZ')  # Set pointer to STATUS
time.sleep(0.1)
r1 = ser.read(ser.in_waiting)
print(f"  Set pointer: {r1!r}")

# Now read single byte
ser.reset_input_buffer() 
ser.write(b'sS93NpZ')  # Read 1 byte with NACK
time.sleep(0.2)
r2 = ser.read(ser.in_waiting)
print(f"  Read 1 byte: {r2!r}")

# Extract any hex from response
hex_chars = [c for c in r2.decode(errors='replace') if c in '0123456789ABCDEFabcdef']
print(f"  Hex chars: {hex_chars}")

ser.close()
