"""
Test what writes actually work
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

ser.write(b'X4')
time.sleep(0.1)
ser.read(ser.in_waiting)

print("Testing what writes work...\n")

ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

def test_write(desc, cmd):
    ser.reset_input_buffer()
    ser.write(cmd.encode())
    time.sleep(0.1)
    resp = ser.read(ser.in_waiting)
    nack_count = resp.count(b'N')
    result = "OK" if nack_count == 0 and resp else f"NACK x{nack_count}"
    print(f"{desc:40}: {cmd:30} -> {resp!r:20} {result}")
    return nack_count == 0

# Test 1: Just address
test_write("Just address", "sS92pZ")

# Test 2: Address + 1 byte (register pointer)
test_write("Address + reg 0x1F", "sS92S1FpZ")

# Test 3: Address + 2 bytes
test_write("Address + reg + 1 data byte", "sS92S1FS00pZ")

# Test 4: Address + 3 bytes (full word write)
test_write("Address + reg + 2 data bytes", "sS92S1FS00S00pZ")

# Test 5: Try command registers (send-byte commands, no data)
print("\n--- Command registers (no data required) ---")
test_write("CLEAR_ALERTB (0x24)", "sS92S24pZ")
test_write("STORE_USER (0x25)", "sS92S25pZ")
test_write("RESTORE_USER (0x26)", "sS92S26pZ")
test_write("Undoc 0x2C", "sS92S2CpZ")
test_write("Undoc 0x2E", "sS92S2EpZ")

# Test 6: Try writing to config registers with data
print("\n--- Config registers (word write required) ---")
test_write("V1_THR (0x10) = 0x0000", "sS92S10S00S00pZ")
test_write("STATUS (0x1F) = 0x0000", "sS92S1FS00S00pZ")
test_write("BACKUP_WORD (0x3C) = 0xBF19", "sS92S3CS19SBFpZ")

# Test 7: Maybe the device is write protected?
# Let's check if there's a write protect register or bit
print("\n--- Trying different data values ---")
test_write("V1_THR = 0xFFFF", "sS92S10SFFSFFpZ")
test_write("V1_THR = 0x9B1E (ON config)", "sS92S10S1ES9BpZ")
test_write("V1_THR = 0x4B19 (OFF config)", "sS92S10S19S4BpZ")

ser.close()
