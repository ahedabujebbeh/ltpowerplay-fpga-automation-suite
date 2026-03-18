"""
Test the read sequence from ltc2937_part6_store.py
"""
import serial
import time

I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def send_cmd(cmd, delay=0.05):
    ser.reset_input_buffer()
    if isinstance(cmd, str):
        cmd = cmd.encode()
    ser.write(cmd)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
print("Initializing...")
for _ in range(3):
    send_cmd(b'MI', 0.2)
send_cmd(b'X4', 0.1)

print("\nTesting read sequence from ltc2937_part6_store.py")
print("="*60)

def read_word_part6_style(reg):
    """Read using the Part6 sequence"""
    # Set write address
    send_cmd(f'w{WRITE_ADDR:02X}Z', 0.05)
    # Send register (no stop - just Z)
    send_cmd(f'sS{WRITE_ADDR:02X}S{reg:02X}Z', 0.05)
    # Set read address
    send_cmd(f'r{READ_ADDR:02X}Z', 0.05)
    # Read with nN (read+ACK then read+NACK)
    resp = send_cmd(f'sS{READ_ADDR:02X}nNpZ', 0.1)
    return resp

print("\n--- Part6-style read ---")
for reg, name, expected in [(0x23, "DEVICE_ID", 0x0457),
                             (0x00, "WRITE_PROT", 0x3AA8),
                             (0x10, "V1_SEQ", 0x0000)]:
    resp = read_word_part6_style(reg)
    resp_str = resp.decode('ascii', errors='replace').strip()
    
    # Parse - look for hex digits
    hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
    hex_str = ''.join(hex_chars[:4])
    
    print(f"\nReg 0x{reg:02X} ({name}):")
    print(f"  Expected: 0x{expected:04X}")
    print(f"  Raw resp: {resp!r}")
    print(f"  Hex chars: '{hex_str}'")
    
    if len(hex_str) >= 4:
        lsb = int(hex_str[0:2], 16)
        msb = int(hex_str[2:4], 16)
        value = (msb << 8) | lsb
        print(f"  Parsed: LSB=0x{lsb:02X}, MSB=0x{msb:02X} → 0x{value:04X}")
        if value == expected:
            print(f"  ✓ MATCH!")
        else:
            print(f"  ✗ MISMATCH (expected 0x{expected:04X})")

print("\n" + "="*60)
print("Now testing all registers for verification...")
print("="*60)

test_regs = [
    (0x23, "DEVICE_ID", 0x0457),
    (0x00, "WRITE_PROT", 0x3AA8),
    (0x01, "SPECIAL_LOT", 0x2313),
    (0x10, "V1_SEQ_UP_DOWN", 0x0000),
    (0x02, "TON_TIMERS", 0x3A04),
    (0x04, "V1_THR", 0x9B1E),
]

passed = 0
failed = 0

print(f"\n{'REG':<6} {'NAME':<20} {'EXPECTED':<10} {'ACTUAL':<10} {'STATUS'}")
print("-"*60)

for reg, name, expected in test_regs:
    resp = read_word_part6_style(reg)
    resp_str = resp.decode('ascii', errors='replace').strip()
    
    hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
    hex_str = ''.join(hex_chars[:4])
    
    if len(hex_str) >= 4:
        try:
            lsb = int(hex_str[0:2], 16)
            msb = int(hex_str[2:4], 16)
            actual = (msb << 8) | lsb
            status = "✓ PASS" if actual == expected else "✗ FAIL"
            if actual == expected:
                passed += 1
            else:
                failed += 1
            print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     0x{actual:04X}     {status}")
        except:
            failed += 1
            print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     PARSE ERR  ✗ FAIL")
    else:
        failed += 1
        print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     READ ERR   ✗ FAIL")

print("-"*60)
print(f"RESULT: {passed} passed, {failed} failed")

ser.close()
print("\nDone!")
