"""Quick test to read LTC2937"""
import serial
import time

ser = serial.Serial('COM4', 460800, timeout=0.5)
time.sleep(0.1)

ser.write(b'MI'); time.sleep(0.2)
ser.write(b'MI'); time.sleep(0.2)
ser.write(b'X6'); time.sleep(0.1)

# Try reading from LTC2937 at 0x49
print("Testing LTC2937 at address 0x49 (write=0x92, read=0x93)")
ser.reset_input_buffer()
ser.write(b'w92Z'); time.sleep(0.05)
ser.write(b'sS92S10sS93nNpZ'); time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"Response: {repr(resp)}")

# Try different addresses - maybe address changed?
print("\nScanning for LTC2937 at common addresses...")
for addr7 in [0x49, 0x4A, 0x4B, 0x4C, 0x50, 0x51, 0x52, 0x53]:
    waddr = (addr7 << 1) & 0xFE
    raddr = waddr | 1
    ser.reset_input_buffer()
    ser.write(f'w{waddr:02X}Z'.encode()); time.sleep(0.02)
    ser.write(f'sS{waddr:02X}S10sS{raddr:02X}nNpZ'.encode()); time.sleep(0.1)
    resp = ser.read(ser.in_waiting)
    hex_chars = [c for c in resp.decode(errors='replace') if c in '0123456789ABCDEFabcdef']
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        val = (msb << 8) | lsb
        print(f"  0x{addr7:02X}: V1_THR = 0x{val:04X}")
    else:
        print(f"  0x{addr7:02X}: No response")

# Check if any device responds with useful data
print("\nChecking devices we found earlier...")
for addr7 in [0x19, 0x20, 0x21, 0x22, 0x26, 0x2A]:
    waddr = (addr7 << 1) & 0xFE
    raddr = waddr | 1
    ser.reset_input_buffer()
    ser.write(f'w{waddr:02X}Z'.encode()); time.sleep(0.02)
    ser.write(f'sS{waddr:02X}S10sS{raddr:02X}nNpZ'.encode()); time.sleep(0.1)
    resp = ser.read(ser.in_waiting)
    print(f"  0x{addr7:02X}: {repr(resp)}")

ser.close()
