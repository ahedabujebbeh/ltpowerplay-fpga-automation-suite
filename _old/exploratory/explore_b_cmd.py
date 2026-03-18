"""
The 'b' command seems to do something! Let's explore more.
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

ser.write(b'X4')  # 100kHz
time.sleep(0.1)
ser.read(ser.in_waiting)

print("Exploring 'b' command...\n")

# b93Z returned NFF - N might be NACK, FF is data
# Let's try writing pointer first then using 'b'

# Set write address
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Write register pointer
ser.reset_input_buffer()
ser.write(b'sS92S1FpZ')  # Set pointer to STATUS
time.sleep(0.1)
resp = ser.read(ser.in_waiting)
print(f"Set pointer 0x1F: {resp!r}")

# Now try 'b' command with read address
ser.reset_input_buffer()
ser.write(b'b93Z')
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"b93Z after pointer: {resp!r}")

# Maybe we need to do start, write, then 'b' for read in same transaction?
print("\n\nTrying different 'b' approaches:")

# Approach 1: b in middle of transaction
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)
ser.reset_input_buffer()
ser.write(b'sS92S1Fb93pZ')  # start, write 92, write 1F, b93 for read?, stop
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"sS92S1Fb93pZ: {resp!r}")

# Approach 2: Maybe 'b' starts a read byte
ser.reset_input_buffer()
ser.write(b'sS92S1Fs93b93pZ')  # repeated start?
time.sleep(0.2)
resp = ser.read(ser.in_waiting)
print(f"sS92S1Fs93b93pZ: {resp!r}")

# Let me check what 'b' does more carefully
# From the b93Z response "NFF", the N is probably NACK on addr, FF is default
# Maybe we need to set the read address differently

print("\n\nLet me try the basic read sequence step by step:")

# Do a fresh write
ser.write(b'w92Z')
time.sleep(0.05)
r = ser.read(ser.in_waiting)
print(f"1. w92Z: {r!r}")

ser.reset_input_buffer()
ser.write(b'sS92S1FpZ')
time.sleep(0.1)
r = ser.read(ser.in_waiting)
print(f"2. sS92S1FpZ: {r!r}")

# Now do a separate START with read address
# The issue might be we need START, not reusing previous state
ser.reset_input_buffer()
ser.write(b'sS93nNpZ')  # fresh start with read addr
time.sleep(0.2)
r = ser.read(ser.in_waiting)
print(f"3. sS93nNpZ (fresh start): {r!r}")

# What if the device needs a specific unlock or enable command?
# Let's try the BACKUP_WORD_ENABLE approach from the datasheet
# BACKUP_WORD_ENABLE is at address 0x3C, value 0xBF19 enables EEPROM writes

print("\n\nTrying BACKUP_WORD_ENABLE unlock:")
ser.write(b'w92Z')
time.sleep(0.05)
ser.read(ser.in_waiting)

# Write BACKUP_WORD_ENABLE = 0xBF19
ser.reset_input_buffer()
ser.write(b'sS92S3CS19SBFpZ')  # reg 0x3C, LSB=0x19, MSB=0xBF
time.sleep(0.1)
r = ser.read(ser.in_waiting)
print(f"Write 0xBF19 to 0x3C: {r!r}")

# Now try read
time.sleep(0.1)
ser.reset_input_buffer()
ser.write(b'sS92S1FsS93nNpZ')
time.sleep(0.2)
r = ser.read(ser.in_waiting)
print(f"Read after unlock: {r!r}")

ser.close()
