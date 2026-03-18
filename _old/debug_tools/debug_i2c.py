"""Debug I2C communication with DC1613A"""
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
    resp = ser.read(ser.in_waiting)
    print(f"  Sent: {repr(c)}")
    print(f"  Got:  {repr(resp)}")
    return resp

print("=== Initialize ===")
cmd('MI', 0.2)
cmd('MI', 0.2)

print("\n=== Set I2C speed ===")
cmd('X6')

print("\n=== Set write address 0x92 ===")
cmd('w92Z')

print("\n=== Try to read V1_THR (0x10) ===")
print("Sending: start, send 0x92, send 0x10, repeated start, send 0x93, read with ack, read with nack, stop")
cmd('sS92S10sS93nNpZ', 0.2)

print("\n=== Alternative: separate commands ===")
cmd('w92Z')
cmd('sS92S10pZ')  # Write register address
time.sleep(0.05)
cmd('r93Z')  # Set read address
cmd('sS93nNpZ', 0.2)  # Read 2 bytes

print("\n=== Try direct read without register write ===")
cmd('sS93nNpZ', 0.2)

print("\n=== Try simple I2C scan - check if device responds ===")
cmd('w92Z')
cmd('sS92pZ')  # Just start+address+stop - should ACK

ser.close()
