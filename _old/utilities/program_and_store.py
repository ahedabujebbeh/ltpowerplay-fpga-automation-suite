"""
Since writes work, let's try to verify our changes by:
1. Write a specific value to V1_THR
2. Use the STORE_USER command  
3. Power cycle
4. Check if value persists (device will have stored value in RAM)

Also try different baud rates for reading
"""
import serial
import time

PORT = "COM4"

def try_read_at_baud(baud):
    try:
        ser = serial.Serial(PORT, baud, timeout=1.0)
        time.sleep(0.3)
        
        # Init
        for _ in range(3):
            ser.write(b'MI')
            time.sleep(0.2)
            ser.read(ser.in_waiting)
        
        ser.write(b'X4')
        time.sleep(0.1)
        ser.read(ser.in_waiting)
        
        # Set write address
        ser.write(b'w92Z')
        time.sleep(0.05)
        ser.read(ser.in_waiting)
        
        # Write pointer
        ser.write(b'sS92S10pZ')
        time.sleep(0.1)
        ser.read(ser.in_waiting)
        
        # Try read
        ser.write(b'r93Z')
        time.sleep(0.05)
        ser.read(ser.in_waiting)
        ser.reset_input_buffer()
        ser.write(b'sS93nNpZ')
        time.sleep(0.3)
        resp = ser.read(ser.in_waiting)
        
        ser.close()
        return resp
    except Exception as e:
        return f"Error: {e}"

print("Testing different baud rates:\n")
for baud in [9600, 19200, 38400, 57600, 115200, 230400, 460800]:
    resp = try_read_at_baud(baud)
    print(f"Baud {baud:6}: {resp!r}")

# Since writes work, let's just do the programming and store
print("\n" + "="*60)
print("PROGRAMMING AND STORING V1_THR = 0x9B1E (ON config)")
print("="*60 + "\n")

ser = serial.Serial(PORT, 460800, timeout=1.0)
time.sleep(0.3)

# Init
for _ in range(3):
    ser.write(b'MI')
    time.sleep(0.2)
    ser.read(ser.in_waiting)

ser.write(b'X4')  # 100kHz
time.sleep(0.1)
ser.read(ser.in_waiting)

ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Step 1: Write V1_THR = 0x9B1E
print("Step 1: Writing V1_THR = 0x9B1E...")
ser.reset_input_buffer()
ser.write(b'sS92S10S1ES9BpZ')  # reg 0x10, LSB=0x1E, MSB=0x9B
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r} {'OK' if resp == b'\\n' else 'FAILED'}")

# Step 2: Send STORE_USER command (0x25)
print("\nStep 2: Sending STORE_USER (0x25)...")
ser.reset_input_buffer()
ser.write(b'sS92S25pZ')
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r} {'OK' if resp == b'\\n' else 'FAILED'}")

# Step 3: Wait for EEPROM
print("\nStep 3: Waiting for EEPROM operation (5 seconds)...")
time.sleep(5)

# Step 4: Try the undocumented commands as well
print("\nStep 4: Trying undocumented 0x2E command...")
ser.reset_input_buffer()
ser.write(b'sS92S2EpZ')
time.sleep(0.5)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r}")

print("\nStep 5: Trying undocumented 0x2C command...")
ser.reset_input_buffer()
ser.write(b'sS92S2CpZ')
time.sleep(0.5)
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r}")

# Wait more
print("\nWaiting 3 more seconds...")
time.sleep(3)

ser.close()

print("\n" + "="*60)
print("DONE! Please power cycle the board and run this script again")
print("to see if the value persisted.")
print("="*60)
