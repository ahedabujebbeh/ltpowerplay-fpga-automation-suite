"""
Test STORE using the exact Part6 sequence: 0x2E then 0x2C
Fixed read function
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

def dc1613_cmd(ser, cmd, delay=0.05):
    """Send command to DC1613A and get response"""
    ser.reset_input_buffer()
    ser.write(cmd.encode())
    time.sleep(delay)
    return ser.read(ser.in_waiting).decode(errors='replace')

def read_word(ser, reg):
    """Read 16-bit word from LTC2937 using proper SMBus read"""
    # SMBus word read: START + addr_w + reg + REPEATED_START + addr_r + LSB + MSB + STOP
    dc1613_cmd(ser, 'w92Z')  # Set write address 0x92
    # Combined command: start, send addr_w, send reg, repeated start, send addr_r, read LSB with ack, read MSB with nack, stop
    cmd = f'sS92S{reg:02X}sS93nNpZ'
    resp = dc1613_cmd(ser, cmd, 0.1)
    
    # Parse response - look for hex bytes after 'N' (the NACK read)
    # Response format should have two hex bytes
    hex_chars = []
    for c in resp:
        if c in '0123456789ABCDEFabcdef':
            hex_chars.append(c)
    
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        return (msb << 8) | lsb
    return None

def write_word(ser, reg, value):
    """Write 16-bit word to LTC2937"""
    lsb = value & 0xFF
    msb = (value >> 8) & 0xFF
    dc1613_cmd(ser, 'w92Z')
    cmd = f'sS92S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
    return dc1613_cmd(ser, cmd)

def send_cmd_no_data(ser, reg):
    """Send command register with no data (like Part6)"""
    dc1613_cmd(ser, 'w92Z')
    cmd = f'sS92S{reg:02X}pZ'
    print(f"  Sending: {cmd}")
    resp = dc1613_cmd(ser, cmd)
    return resp

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(0.1)

# Initialize
print("Initializing DC1613A...")
dc1613_cmd(ser, 'MI')
time.sleep(0.2)
dc1613_cmd(ser, 'MI')
time.sleep(0.2)

# Set I2C speed (400kHz)
dc1613_cmd(ser, 'X6')
time.sleep(0.1)

print("\n=== BEFORE STORE ===")
v1_thr = read_word(ser, 0x10)
if v1_thr is not None:
    print(f"V1_THR (0x10) = 0x{v1_thr:04X}")
else:
    print("V1_THR read failed")

status = read_word(ser, 0x1F)
if status is not None:
    print(f"STATUS (0x1F) = 0x{status:04X}")
    print(f"  EEBUSY = {(status >> 10) & 1}")
    print(f"  ALERTB = {(status >> 11) & 1}")

# If ON config is not loaded, program it first
ON_V1_THR = 0x9B1E
OFF_V1_THR = 0x4B19

if v1_thr is None or v1_thr != ON_V1_THR:
    print(f"\n*** V1_THR is not ON config (0x{ON_V1_THR:04X}), programming it now...")
    write_word(ser, 0x10, ON_V1_THR)
    time.sleep(0.05)
    v1_thr = read_word(ser, 0x10)
    if v1_thr is not None:
        print(f"After programming: V1_THR = 0x{v1_thr:04X}")
    else:
        print("Read after programming failed")

print("\n=== EXECUTING PART6 STORE SEQUENCE ===")
print("Step 1: Send 0x2E (no data)")
resp = send_cmd_no_data(ser, 0x2E)
print(f"  Response: {repr(resp)}")

# Wait like Part6 showed
time.sleep(2.0)

print("\nStep 2: Send 0x2C (no data)")
resp = send_cmd_no_data(ser, 0x2C)
print(f"  Response: {repr(resp)}")

# Wait for EEPROM operation
print("\nWaiting for EEPROM operation...")
time.sleep(3.0)

print("\n=== AFTER STORE ===")
v1_thr = read_word(ser, 0x10)
if v1_thr is not None:
    print(f"V1_THR (0x10) = 0x{v1_thr:04X}")
else:
    print("V1_THR read failed")

status = read_word(ser, 0x1F)
if status is not None:
    print(f"STATUS (0x1F) = 0x{status:04X}")
    print(f"  EEBUSY = {(status >> 10) & 1}")

print("\n" + "="*50)
if v1_thr == ON_V1_THR:
    print("V1_THR still has ON config value - GOOD!")
    print("Now power cycle and check if V1_THR persists.")
elif v1_thr == OFF_V1_THR:
    print("V1_THR restored to OFF config value!")
    print("This means 0x2E/0x2C are RESTORE commands, not STORE!")
else:
    print(f"V1_THR has unexpected value: 0x{v1_thr:04X if v1_thr else 'None'}")

ser.close()
print("\nDone. Please power cycle and verify.")
