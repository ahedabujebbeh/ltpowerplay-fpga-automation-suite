"""
Test read with nN (lowercase n = read+ACK, uppercase N = read+NACK)
"""
import serial
import time

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def cmd(c, delay=0.1):
    ser.reset_input_buffer()
    ser.write(c.encode())
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
cmd('MI', 0.3)
cmd('MI', 0.3) 
cmd('X4', 0.1)
cmd('w92Z', 0.05)

print("Testing different read byte commands")
print("="*60)

REG = 0x23  # DEVICE_ID = 0x0457

print(f"\nReading reg 0x{REG:02X} (DEVICE_ID, expect 0x0457)")
print("-"*60)

# Test different read commands
tests = [
    # (description, command)
    ("RN (R=read+ACK, N=read+NACK)", f'sS92S{REG:02X}sS93RNpZ'),
    ("nN (n=read+ACK, N=read+NACK)", f'sS92S{REG:02X}sS93nNpZ'),
    ("nn (both read+ACK)", f'sS92S{REG:02X}sS93nnpZ'),
    ("NN (both read+NACK)", f'sS92S{REG:02X}sS93NNpZ'),
    ("Nn (N=read+NACK, n=read+ACK)", f'sS92S{REG:02X}sS93NnpZ'),
    ("rR (r=?, R=read+ACK)", f'sS92S{REG:02X}sS93rRpZ'),
    ("RR (both R)", f'sS92S{REG:02X}sS93RRpZ'),
]

for desc, c in tests:
    resp = cmd(c, 0.15)
    resp_str = resp.decode('ascii', errors='replace').strip()
    print(f"  {desc:35}: '{resp_str}' raw={resp!r}")

print("\n" + "="*60)
print("Testing the nN format on multiple registers")
print("="*60)

regs = [
    (0x23, "DEVICE_ID", 0x0457),
    (0x00, "WRITE_PROT", 0x3AA8),
    (0x10, "V1_SEQ", 0x0000),
    (0x01, "SPECIAL_LOT", 0x2313),
]

print(f"\n{'REG':<6} {'NAME':<15} {'EXPECTED':<10} {'RAW RESP':<20} {'PARSED'}")
print("-"*65)

for reg, name, expected in regs:
    c = f'sS92S{reg:02X}sS93nNpZ'
    resp = cmd(c, 0.15)
    resp_str = resp.decode('ascii', errors='replace').strip()
    
    # Parse hex chars
    hex_chars = [ch for ch in resp_str if ch in '0123456789ABCDEFabcdef']
    
    parsed = "?"
    if len(hex_chars) >= 4:
        try:
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            msb = int(hex_chars[2] + hex_chars[3], 16)
            val = (msb << 8) | lsb
            parsed = f"0x{val:04X}"
        except:
            pass
    elif len(hex_chars) >= 2:
        try:
            lsb = int(hex_chars[0] + hex_chars[1], 16)
            parsed = f"0x{lsb:02X} (LSB only)"
        except:
            pass
    
    print(f"0x{reg:02X}   {name:<15} 0x{expected:04X}     '{resp_str}'           {parsed}")

ser.close()
print("\nDone!")
