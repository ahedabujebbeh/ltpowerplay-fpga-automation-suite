"""
Simple write test - just send commands like the captures do
"""
import serial
import time

PORT = "COM4"
BAUD = 460800

ser = serial.Serial(PORT, BAUD, timeout=1.0)
time.sleep(0.2)

def cmd(c, delay=0.1):
    print(f"Sending: {c}")
    ser.reset_input_buffer()
    ser.write(c.encode())
    time.sleep(delay)
    resp = ser.read(ser.in_waiting)
    print(f"  Response: {repr(resp)}")
    return resp

# Initialize exactly like LTpowerPlay does
print("=== Initialize ===")
cmd('MI', 0.3)
cmd('MI', 0.3)

# Get info
cmd('i', 0.2)

# Set I2C speed
cmd('X6', 0.1)  # 400kHz

# Set write address for LTC2937
print("\n=== Set address ===")
cmd('w92Z', 0.1)

# Try simple write - just address with stop
print("\n=== Simple address probe ===")
cmd('sS92pZ', 0.2)

# Try writing to command register 0x24 (CLEAR_ALERTB)
print("\n=== Write to CLEAR_ALERTB (0x24) ===")
cmd('sS92S24pZ', 0.2)

# Try command 0x2E then 0x2C like the captures
print("\n=== Command 0x2E ===")
cmd('sS92S2EpZ', 0.2)

print("\n=== Command 0x2C ===")
cmd('sS92S2CpZ', 0.2)

# Now try to read STATUS register
print("\n=== Try SMBus read of STATUS (0x1F) ===")
# Need to use proper SMBus protocol
# Write register address first
cmd('sS92S1FpZ', 0.1)  # Write pointer to 0x1F
# Then read
cmd('sS93nNpZ', 0.3)  # Read 2 bytes

ser.close()
print("\nDone")
