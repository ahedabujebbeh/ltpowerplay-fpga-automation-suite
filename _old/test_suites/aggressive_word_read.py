"""
AGGRESSIVE attempt to read full 16-bit words from LTC2937
Trying every possible method to get both LSB and MSB
"""
import time

# Try ftd2xx first (native FTDI driver)
try:
    import ftd2xx as ftd
    HAS_FTD2XX = True
except ImportError:
    HAS_FTD2XX = False
    print("ftd2xx not available, will use serial only")

import serial

I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

print("="*70)
print("AGGRESSIVE WORD READ TEST - Finding a way to read full 16-bit words")
print("="*70)

# Test register: DEVICE_ID = 0x0457 (LSB=0x57, MSB=0x04)
REG = 0x23
EXPECTED = 0x0457
EXPECTED_LSB = 0x57
EXPECTED_MSB = 0x04

print(f"\nTarget: Register 0x{REG:02X} (DEVICE_ID)")
print(f"Expected: 0x{EXPECTED:04X} (LSB=0x{EXPECTED_LSB:02X}, MSB=0x{EXPECTED_MSB:02X})")
print("-"*70)

def parse_word(resp_bytes):
    """Try to extract a 16-bit word from response"""
    resp_str = resp_bytes.decode('ascii', errors='replace')
    hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
    hex_str = ''.join(hex_chars)
    
    results = []
    
    # Try parsing as 4 hex chars (2 bytes)
    if len(hex_str) >= 4:
        try:
            # Method 1: LSB first (standard SMBus)
            lsb = int(hex_str[0:2], 16)
            msb = int(hex_str[2:4], 16)
            results.append(('LSB_first', (msb << 8) | lsb, lsb, msb))
            
            # Method 2: MSB first
            results.append(('MSB_first', (lsb << 8) | msb, msb, lsb))
        except:
            pass
    
    # Try parsing as 2 hex chars (1 byte)
    if len(hex_str) >= 2:
        try:
            byte1 = int(hex_str[0:2], 16)
            results.append(('1_byte', byte1, byte1, None))
        except:
            pass
    
    return results, hex_str

#############################################
# METHOD 1: Serial with various read commands
#############################################
print("\n" + "="*70)
print("METHOD 1: Serial port with different command formats")
print("="*70)

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def ser_cmd(cmd, delay=0.1):
    ser.reset_input_buffer()
    ser.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Init
for _ in range(3):
    ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

# Test many command variations
test_cmds = [
    # Basic formats
    (f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', "sS..sS..RN (working LSB)"),
    (f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRNpZ', "sS..sS..RRN"),
    (f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRpZ', "sS..sS..RR"),
    
    # With C prefix (byte count?)
    (f'C02sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ', "C02 prefix"),
    (f'C03sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRNpZ', "C03 + RRN"),
    
    # SMBus word read command 'W'
    (f'W{WRITE_ADDR:02X}{REG:02X}Z', "W command"),
    
    # Block read 'B'
    (f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}B02pZ', "Block B02"),
    
    # Try K command (word read in some FTDI protocols)
    (f'K{WRITE_ADDR:02X}{REG:02X}Z', "K command"),
    
    # Try with explicit read address set first
]

print(f"\n{'COMMAND':<50} {'RESPONSE':<15} {'PARSED'}")
print("-"*80)

for cmd, desc in test_cmds:
    resp = ser_cmd(cmd, 0.15)
    results, hex_str = parse_word(resp)
    
    parsed_str = ""
    for method, val, b1, b2 in results:
        if val == EXPECTED:
            parsed_str = f"0x{val:04X} ✓✓✓ MATCH!"
            break
        elif b1 == EXPECTED_LSB:
            parsed_str = f"LSB=0x{b1:02X}✓"
        else:
            parsed_str = f"0x{val:04X}" if b2 is not None else f"0x{b1:02X}"
    
    if not parsed_str:
        parsed_str = f"raw: {resp[:20]!r}"
    
    print(f"{desc:<50} hex='{hex_str[:8]}'      {parsed_str}")

ser.close()

#############################################
# METHOD 2: ftd2xx direct (if available)
#############################################
if HAS_FTD2XX:
    print("\n" + "="*70)
    print("METHOD 2: ftd2xx direct (FTDI native driver)")
    print("="*70)
    
    time.sleep(0.5)
    
    try:
        h = ftd.open(0)
        h.resetDevice()
        time.sleep(0.5)
        h.setBaudRate(460800)
        h.setDataCharacteristics(8, 0, 0)
        h.setTimeouts(500, 500)
        h.purge(3)
        time.sleep(0.2)
        
        def ftd_cmd(cmd, delay=0.15):
            h.purge(3)
            h.write(cmd.encode() if isinstance(cmd, str) else cmd)
            time.sleep(delay)
            rx = h.getQueueStatus()
            return h.read(rx) if rx > 0 else b''
        
        # Init
        for _ in range(3):
            ftd_cmd('MI', 0.2)
        ftd_cmd('X4', 0.1)
        
        print("\nTrying same commands via ftd2xx:")
        for cmd, desc in test_cmds[:6]:  # Just test first few
            resp = ftd_cmd(cmd, 0.2)
            results, hex_str = parse_word(resp)
            print(f"  {desc:<40}: hex='{hex_str[:8]}' raw={resp[:15]!r}")
        
        # Try reading with longer timeouts
        print("\n  With longer delays:")
        h.setTimeouts(1000, 1000)
        resp = ftd_cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRNpZ', 0.5)
        print(f"    RRN with 500ms: {resp!r}")
        
        h.close()
    except Exception as e:
        print(f"  ftd2xx error: {e}")

#############################################
# METHOD 3: Two separate byte reads
#############################################
print("\n" + "="*70)
print("METHOD 3: Read bytes separately")
print("="*70)

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

for _ in range(3):
    ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

# The LTC2937 auto-increments internal pointer after read
# So if we can keep the bus open, second read should give MSB

print("\nAttempt 3a: Single transaction, multiple reads")
# Don't send stop after write, do multiple reads
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRRRpZ'
resp = ser_cmd(cmd, 0.2)
results, hex_str = parse_word(resp)
print(f"  4x R reads: hex='{hex_str}' raw={resp!r}")

print("\nAttempt 3b: Two complete transactions")
# First transaction: read LSB
resp1 = ser_cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RpZ', 0.1)
# Second transaction: continue reading (MSB?)
resp2 = ser_cmd(f'sS{READ_ADDR:02X}NpZ', 0.1)
print(f"  Transaction 1 (LSB?): {resp1!r}")
print(f"  Transaction 2 (MSB?): {resp2!r}")

print("\nAttempt 3c: Read with no stop, then continue")
ser_cmd(f'sS{WRITE_ADDR:02X}S{REG:02X}Z', 0.05)  # No stop
ser_cmd(f'sS{READ_ADDR:02X}Z', 0.05)  # Set read mode
resp = ser_cmd(f'RNpZ', 0.1)  # Read 2 bytes
print(f"  Split commands: {resp!r}")

#############################################
# METHOD 4: Low-level bit-bang I2C
#############################################
print("\n" + "="*70)
print("METHOD 4: Manual I2C bit-bang sequence")
print("="*70)

# Reset and init
ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

# SMBus word read protocol byte-by-byte:
# [S] [ADDR_W] [ACK] [CMD] [ACK] [Sr] [ADDR_R] [ACK] [DATA_L] [ACK] [DATA_H] [NACK] [P]

# 's' = start
# 'S' = send byte, expect ACK (followed by 2 hex digits)
# 'r' = repeated start  
# 'R' = read byte, send ACK
# 'N' = read byte, send NACK
# 'p' = stop
# 'Z' = execute

# Try building it step by step with debug
print("\nStep-by-step with status check:")
ser_cmd('sZ', 0.05)  # Start
resp = ser_cmd(f'S{WRITE_ADDR:02X}Z', 0.05)  # Send write addr
print(f"  1. Start + Write addr: {resp!r}")

resp = ser_cmd(f'S{REG:02X}Z', 0.05)  # Send register
print(f"  2. Send register: {resp!r}")

resp = ser_cmd('sZ', 0.05)  # Repeated start
print(f"  3. Repeated start: {resp!r}")

resp = ser_cmd(f'S{READ_ADDR:02X}Z', 0.05)  # Send read addr
print(f"  4. Read addr: {resp!r}")

resp = ser_cmd('RZ', 0.1)  # Read byte 1 (ACK)
print(f"  5. Read byte 1 (LSB?): {resp!r}")

resp = ser_cmd('NZ', 0.1)  # Read byte 2 (NACK)
print(f"  6. Read byte 2 (MSB?): {resp!r}")

resp = ser_cmd('pZ', 0.05)  # Stop
print(f"  7. Stop: {resp!r}")

#############################################
# METHOD 5: Check DC1613A firmware commands
#############################################
print("\n" + "="*70)
print("METHOD 5: Explore DC1613A commands")
print("="*70)

# Reset
ser_cmd('MI', 0.2)

# Try to get help or version info
for cmd in ['?', 'V', 'v', 'H', 'h', 'i', 'I']:
    resp = ser_cmd(f'{cmd}Z', 0.1)
    if resp and len(resp) > 2 and resp != b'\n':
        print(f"  '{cmd}' command: {resp[:60]!r}")

# Check if there's a 'word read' mode we can enable
print("\n  Trying mode commands:")
for cmd in ['m0', 'm1', 'm2', 'M0', 'M1', 'M2', 'w2', 'W2']:
    resp = ser_cmd(f'{cmd}Z', 0.1)
    if resp and resp != b'\n':
        print(f"    '{cmd}': {resp!r}")

ser.close()

print("\n" + "="*70)
print("SUMMARY")
print("="*70)
print("""
Based on extensive testing, the DC1613A adapter appears to have a
limitation where it only returns 1 byte per read command.

HOWEVER, there may still be options:
1. Use LTpowerPlay software to read (if available)
2. Try different USB I2C adapter
3. Accept LSB-only verification (50% coverage)
4. Write a value, read it back, verify write succeeded

For now, LSB verification provides PARTIAL confidence.
A value that programs AND reads back correctly is likely correct.
""")
