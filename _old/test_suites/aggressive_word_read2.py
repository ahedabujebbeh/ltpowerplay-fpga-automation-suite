"""
AGGRESSIVE attempt to read full 16-bit words from LTC2937
Trying every possible method to get both LSB and MSB
"""
import time
import sys

# Try ftd2xx first (native FTDI driver)
try:
    import ftd2xx as ftd
    HAS_FTD2XX = True
except ImportError:
    HAS_FTD2XX = False
    print("ftd2xx not available")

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

def open_serial_with_retry(port='COM4', max_retries=10):
    """Open serial port with retries"""
    for i in range(max_retries):
        try:
            ser = serial.Serial(port, 460800, timeout=1.0)
            return ser
        except serial.SerialException:
            print(f"  Port busy, waiting... ({i+1}/{max_retries})")
            time.sleep(1)
    raise Exception(f"Could not open {port} after {max_retries} retries")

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

ser = open_serial_with_retry()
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
    
    # Block read 'B'
    (f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}B02pZ', "Block B02"),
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

#############################################
# METHOD 4: Manual step-by-step I2C
#############################################
print("\n" + "="*70)
print("METHOD 2: Step-by-step I2C with individual commands")
print("="*70)

# Reset and init
ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

print("\nStep-by-step read (checking each byte):")

# Build read sequence step by step
ser.reset_input_buffer()
ser.write(b'sZ')  # Start
time.sleep(0.03)

ser.write(f'S{WRITE_ADDR:02X}Z'.encode())  # Write address
time.sleep(0.03)
r1 = ser.read(ser.in_waiting)
print(f"  After write addr: {r1!r}")

ser.write(f'S{REG:02X}Z'.encode())  # Register
time.sleep(0.03)
r2 = ser.read(ser.in_waiting)
print(f"  After register:   {r2!r}")

ser.write(b'sZ')  # Repeated start
time.sleep(0.03)

ser.write(f'S{READ_ADDR:02X}Z'.encode())  # Read address
time.sleep(0.03)
r3 = ser.read(ser.in_waiting)
print(f"  After read addr:  {r3!r}")

ser.write(b'RZ')  # Read byte 1 with ACK
time.sleep(0.05)
r4 = ser.read(ser.in_waiting)
print(f"  Read byte 1:      {r4!r}  <- This should be LSB")

ser.write(b'NZ')  # Read byte 2 with NACK
time.sleep(0.05)
r5 = ser.read(ser.in_waiting)
print(f"  Read byte 2:      {r5!r}  <- This should be MSB")

ser.write(b'pZ')  # Stop
time.sleep(0.03)
r6 = ser.read(ser.in_waiting)
print(f"  After stop:       {r6!r}")

# Parse results
all_hex = ''.join([r.decode('ascii', errors='replace') for r in [r4, r5]])
hex_only = ''.join([c for c in all_hex if c in '0123456789ABCDEFabcdef'])
print(f"\n  Combined hex chars: '{hex_only}'")

if len(hex_only) >= 4:
    lsb = int(hex_only[0:2], 16)
    msb = int(hex_only[2:4], 16)
    word = (msb << 8) | lsb
    print(f"  Parsed: LSB=0x{lsb:02X}, MSB=0x{msb:02X}, Word=0x{word:04X}")
    if word == EXPECTED:
        print(f"  ✓✓✓ PERFECT MATCH! We can read full words! ✓✓✓")

#############################################
# METHOD 3: Multiple R commands in sequence
#############################################
print("\n" + "="*70)
print("METHOD 3: Multiple R commands - collect all responses")
print("="*70)

ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

# Try with 5 R commands and see what we get
print("\nTrying RRRRN (5 reads):")
ser.reset_input_buffer()
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRRRNpZ'
ser.write(cmd.encode())
time.sleep(0.3)  # Longer wait
resp = ser.read(ser.in_waiting)
print(f"  Response: {resp!r}")
print(f"  Hex chars: {''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])}")

#############################################
# METHOD 4: Try the K command (SMBus word read)
#############################################
print("\n" + "="*70) 
print("METHOD 4: Specialized SMBus commands")
print("="*70)

ser_cmd('MI', 0.2)
ser_cmd('X4', 0.1)

# Some FTDI I2C bridges have special commands for word operations
special_cmds = [
    f'k{WRITE_ADDR:02X}{REG:02X}Z',  # k = word read?
    f'K{WRITE_ADDR:02X}{REG:02X}Z',  # K = word read?
    f'w{WRITE_ADDR:02X}r{READ_ADDR:02X}S{REG:02X}RRNpZ',  # Set addresses then read
    f'a{WRITE_ADDR:02X}b{READ_ADDR:02X}sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ',  # a/b set addrs
]

for cmd in special_cmds:
    resp = ser_cmd(cmd, 0.15)
    if resp and resp not in [b'\n', b'N', b'NN']:
        hex_chars = ''.join([c for c in resp.decode('ascii', errors='replace') if c in '0123456789ABCDEFabcdef'])
        print(f"  '{cmd[:30]:<30}': {resp[:20]!r} hex='{hex_chars}'")

ser.close()

#############################################
# FINAL: Try ftd2xx if available
#############################################
if HAS_FTD2XX:
    print("\n" + "="*70)
    print("METHOD 5: ftd2xx direct access")
    print("="*70)
    
    time.sleep(1)  # Wait for serial to fully release
    
    try:
        h = ftd.open(0)
        h.resetDevice()
        time.sleep(0.5)
        h.setBaudRate(460800)
        h.setDataCharacteristics(8, 0, 0)
        h.setTimeouts(1000, 1000)
        h.purge(3)
        time.sleep(0.2)
        
        def ftd_cmd(cmd, delay=0.2):
            h.purge(3)
            h.write(cmd.encode() if isinstance(cmd, str) else cmd)
            time.sleep(delay)
            rx = h.getQueueStatus()
            return h.read(rx) if rx > 0 else b''
        
        # Init
        for _ in range(3):
            ftd_cmd('MI', 0.2)
        ftd_cmd('X4', 0.1)
        
        # Step by step via ftd2xx
        print("\nStep-by-step via ftd2xx:")
        ftd_cmd('sZ', 0.05)
        ftd_cmd(f'S{WRITE_ADDR:02X}Z', 0.05)
        ftd_cmd(f'S{REG:02X}Z', 0.05)
        ftd_cmd('sZ', 0.05)
        ftd_cmd(f'S{READ_ADDR:02X}Z', 0.05)
        
        r1 = ftd_cmd('RZ', 0.1)
        print(f"  Byte 1: {r1!r}")
        
        r2 = ftd_cmd('NZ', 0.1)
        print(f"  Byte 2: {r2!r}")
        
        ftd_cmd('pZ', 0.05)
        
        h.close()
        
    except Exception as e:
        print(f"  ftd2xx error: {e}")

print("\n" + "="*70)
print("TEST COMPLETE")
print("="*70)
