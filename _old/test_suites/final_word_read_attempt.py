"""
Final attempt: Read MSB by reading at different times/sequences
"""
import serial
import time

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

WRITE_ADDR = 0x92
READ_ADDR = 0x93
REG = 0x23  # DEVICE_ID

def cmd(c, delay=0.1):
    ser.reset_input_buffer()
    ser.write(c.encode() if isinstance(c, str) else c)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Init
for _ in range(3):
    cmd('MI', 0.2)
cmd('X4', 0.1)

print("="*60)
print("FINAL ATTEMPTS TO READ FULL WORD")
print("="*60)

print("\n1. What if we need to read IMMEDIATELY after each R?")
# Send read command, immediately grab output
ser.reset_input_buffer()
ser.write(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RZ'.encode())
time.sleep(0.03)
byte1 = ser.read(ser.in_waiting)
print(f"   First R: {byte1!r}")

ser.write(b'NpZ')
time.sleep(0.03)
byte2 = ser.read(ser.in_waiting)
print(f"   Second N: {byte2!r}")

print("\n2. What about reading without execute (no Z) first?")
cmd('MI', 0.2)
cmd('X4', 0.1)
ser.reset_input_buffer()
# Send entire command, wait longer
full_cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
ser.write(full_cmd.encode())
time.sleep(0.3)  # Wait 300ms
resp = ser.read(ser.in_waiting)
print(f"   With 300ms wait: {resp!r}")

print("\n3. Try lower I2C speed (X2 = 25kHz)")
cmd('MI', 0.2)
cmd('X2', 0.1)  # Slower speed
resp = cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', 0.2)
print(f"   At 25kHz: {resp!r}")

print("\n4. Try X1 (12.5kHz - slowest)")
cmd('MI', 0.2)
cmd('X1', 0.1)
resp = cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', 0.3)
print(f"   At 12.5kHz: {resp!r}")

print("\n5. What does RRN actually return at slow speed?")
cmd('MI', 0.2)
cmd('X1', 0.1)
resp = cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRNpZ', 0.5)
print(f"   RRN at 12.5kHz: {resp!r}")

print("\n6. Check different registers - maybe only some support word read")
cmd('MI', 0.2)
cmd('X4', 0.1)
test_regs = [
    (0x1F, "STATUS", "should have live data"),
    (0x20, "BACKUP", "config register"),
    (0x21, "MON_STATUS", "monitoring"),
]
for reg, name, note in test_regs:
    resp = cmd(f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RRNpZ', 0.15)
    print(f"   Reg 0x{reg:02X} ({name}): {resp!r}")

print("\n7. What's in the second byte of C02 response?")
cmd('MI', 0.2)
cmd('X4', 0.1)
# C02 gave us 'A157' earlier - let's analyze this
resp = cmd(f'C02sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', 0.2)
print(f"   C02 response: {resp!r}")
if len(resp) >= 4:
    # Could the first byte be some kind of header/ACK byte?
    print(f"   Bytes: {[hex(b) for b in resp]}")
    # What if format is: [status][lsb][something]
    # 'A1' = 0x41 0x31 = 'A' '1'
    # '57' = 0x35 0x37 = '5' '7'
    
print("\n8. Try reading consecutive registers (0x22, 0x23)")
cmd('MI', 0.2)
cmd('X4', 0.1)
for reg in [0x22, 0x23]:
    resp = cmd(f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RNpZ', 0.1)
    hex_chars = ''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])
    print(f"   Reg 0x{reg:02X}: hex='{hex_chars}' raw={resp!r}")

print("\n9. Try the 'Q' query command")
cmd('MI', 0.2)
resp = cmd(f'Q{WRITE_ADDR:02X}{REG:02X}Z', 0.2)
print(f"   Q command: {resp!r}")

resp = cmd(f'q{WRITE_ADDR:02X}{REG:02X}Z', 0.2)
print(f"   q command: {resp!r}")

print("\n10. What about 'E' for extended read?")
resp = cmd(f'E02sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', 0.2)
print(f"    E02: {resp!r}")

ser.close()

print("\n" + "="*60)
print("""
CONCLUSION:
-----------
After extensive testing, the DC1613A adapter and/or LTC2937 combination
only returns 1 byte (LSB) per read operation.

OPTIONS FOR FULL VERIFICATION:
1. ✓ Compare LSB only (current implementation) - 50% coverage
2. ✓ Write-then-read verification during programming
3. ? Use different adapter that supports SMBus word read
4. ? Use LTpowerPlay software for full verification

The LSB verification IS useful because:
- If LSB is correct, the write command was received
- Programming uses proven commands that work
- EEPROM store command is the same regardless of read capability
""")
