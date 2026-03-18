"""Scan for I2C devices"""
import serial
import time

PORT = "COM4"
BAUD = 460800

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(0.1)

def cmd(c, delay=0.1):
    ser.reset_input_buffer()
    ser.write(c.encode())
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
cmd('MI', 0.2)
cmd('MI', 0.2)
cmd('X6')  # 400kHz

print("Scanning I2C addresses 0x00-0x7F...")
found = []
for addr in range(0x00, 0x80):
    write_addr = (addr << 1) & 0xFE  # 7-bit addr to 8-bit write addr
    cmd(f'w{write_addr:02X}Z')
    resp = cmd(f'sS{write_addr:02X}pZ')
    if b'N' not in resp:  # ACK received
        found.append(addr)
        print(f"  Found device at 0x{addr:02X} (write addr 0x{write_addr:02X})")

print(f"\nTotal devices found: {len(found)}")
if 0x49 in found:
    print("LTC2937 at 0x49 - FOUND!")
else:
    print("LTC2937 at 0x49 - NOT FOUND!")
    
ser.close()
