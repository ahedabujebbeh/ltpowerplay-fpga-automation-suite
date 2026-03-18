"""
Debug - trying to nail down the exact word read format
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

print("Testing SMBus Word Read for LTC2937")
print("="*60)

# The DC1613A protocol:
# s = start
# S = send byte (next 2 chars are hex)
# p = stop
# R = read with ACK
# N = read with NACK (last byte)
# r = repeated start
# Z = execute

# For SMBus Word Read: START, ADDR+W, CMD, REPEATED_START, ADDR+R, READ_LSB+ACK, READ_MSB+NACK, STOP

print("\n--- Method 1: Double-start with RN ---")
for reg in [0x23, 0x00, 0x10]:
    cmd = f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.1)
    ascii_resp = resp.decode('ascii', errors='replace').strip()
    print(f"Reg 0x{reg:02X}: cmd='{cmd}' → '{ascii_resp}'")

print("\n--- Method 2: Single read, then another ---")
# Maybe we need to do 2 separate reads?
for reg in [0x23, 0x00, 0x10]:
    # Write register address
    send_cmd(f'sS{WRITE_ADDR:02X}S{reg:02X}pZ', 0.05)
    # Read one byte (LSB)
    resp1 = send_cmd(f'sS{READ_ADDR:02X}RpZ', 0.05)
    # Read another byte (MSB) - but this won't work, we need to re-point
    
    ascii1 = resp1.decode('ascii', errors='replace').strip()
    print(f"Reg 0x{reg:02X}: LSB read → '{ascii1}'")

print("\n--- Method 3: Try the 'q' read byte command ---")
# DC1613A might have a different read command
for reg in [0x23]:
    cmd = f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}qpZ'
    resp = send_cmd(cmd, 0.1)
    print(f"With 'q': {resp!r}")
    
    cmd = f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}qqpZ'
    resp = send_cmd(cmd, 0.1)
    print(f"With 'qq': {resp!r}")

print("\n--- Method 4: Check if 'I' command exists for word read ---")
# Some adapters have I for word read
resp = send_cmd(f'I{WRITE_ADDR:02X}{0x23:02X}Z', 0.1)
print(f"I command: {resp!r}")

print("\n--- Method 5: Read with explicit byte count ---")
# Maybe #02 or C02 sets count
for prefix in ['#', 'C', 'c', 'n']:
    cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}{prefix}02RNpZ'
    resp = send_cmd(cmd, 0.1)
    print(f"'{prefix}02' prefix: {resp!r}")

print("\n--- Method 6: Reliable single-byte reads ---")
# Since RN gives us one byte, maybe we need to increment register?
# Actually for word read, the device auto-increments within the transaction

# Let's carefully construct a proper SMBus word read
print("\nCareful word read construction:")
print("SMBus Word Read = [S][Addr+W][Cmd][Sr][Addr+R][LSB+A][MSB+N][P]")

# Try with explicit repeated start 'r' but then 'S' to send read address
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}rS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.15)
print(f"With r (repeated start): {resp!r}")

# Try sr (start then repeated?)
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}srS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.15) 
print(f"With sr: {resp!r}")

print("\n--- Method 7: Multiple RN reads back to back ---")
# Read DEVICE_ID byte by byte with re-pointing
send_cmd(f'sS{WRITE_ADDR:02X}S{0x23:02X}pZ', 0.05)
lsb_resp = send_cmd(f'sS{READ_ADDR:02X}NpZ', 0.05)  # N = read with NACK (single byte)
print(f"LSB with N only: {lsb_resp!r}")

send_cmd(f'sS{WRITE_ADDR:02X}S{0x23:02X}pZ', 0.05)
# Now try without re-pointing - just read again
msb_resp = send_cmd(f'sS{READ_ADDR:02X}NpZ', 0.05)
print(f"MSB with N only: {msb_resp!r}")

print("\n--- Method 8: Read 2 bytes using RN twice in one command ---")
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNRNpZ'
resp = send_cmd(cmd, 0.15)
print(f"RNRN: {resp!r}")

cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}NNpZ'  
resp = send_cmd(cmd, 0.15)
print(f"NN: {resp!r}")

print("\n--- Method 9: The working format with longer delay ---")
cmd = f'sS{WRITE_ADDR:02X}S{0x23:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.3)
ascii_resp = resp.decode('ascii', errors='replace').strip()
print(f"RN with 300ms: '{ascii_resp}' raw={resp!r}")

# Parse what we got
if len(ascii_resp) >= 2:
    try:
        lsb = int(ascii_resp[0:2], 16)
        print(f"  Parsed LSB: 0x{lsb:02X}")
        if len(ascii_resp) >= 4:
            msb = int(ascii_resp[2:4], 16)
            print(f"  Parsed MSB: 0x{msb:02X}")
            print(f"  Word: 0x{(msb<<8)|lsb:04X}")
    except:
        pass

ser.close()
print("\nDone!")
