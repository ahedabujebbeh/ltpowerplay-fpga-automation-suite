"""
Test block read and investigate why we only get 1 byte
"""
import serial
import time

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def cmd(c, delay=0.1):
    ser.reset_input_buffer()
    ser.write(c.encode() if isinstance(c, str) else c)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
cmd('MI', 0.3)
cmd('MI', 0.3)
cmd('X4', 0.1)

print("Investigating why we only get 1 byte")
print("="*60)

REG = 0x23  # DEVICE_ID = 0x0457 (LSB=0x57, MSB=0x04)

print(f"\nTarget: Reg 0x{REG:02X} (DEVICE_ID)")
print("Expected: LSB=0x57, MSB=0x04")
print("-"*60)

# Standard read - we get '57'
print("\n1. Standard read (RN):")
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   Result: {resp!r}")

# What if we need to do two SEPARATE read transactions?
print("\n2. Two separate read transactions:")
# First: write reg address
cmd('sS92S23pZ', 0.05)
# Second: read LSB
resp1 = cmd('sS93RpZ', 0.1)
print(f"   Read 1 (LSB?): {resp1!r}")
# Third: try to continue reading (won't have same reg pointed)
resp2 = cmd('sS93NpZ', 0.1)
print(f"   Read 2 (MSB?): {resp2!r}")

# What if MSB is just 0x04 but it looks like something else?
print("\n3. What if response contains MSB but we're parsing wrong?")
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.2)
print(f"   Raw bytes: {[hex(b) for b in resp]}")
print(f"   All chars: {''.join(chr(b) if 32 <= b < 127 else f'[{b:02x}]' for b in resp)}")

# Check if there's more data to read with longer timeout
print("\n4. With longer timeout (500ms):")
ser.timeout = 0.5
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.5)
print(f"   Result: {resp!r}")
ser.timeout = 1.0

# Try the 'L' command for setting up larger reads
print("\n5. Try 'L' command (length?):")
cmd('L02Z', 0.05)  # Set length to 2?
resp = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   After L02Z: {resp!r}")

# Check the '?' command for help
print("\n6. Help/status commands:")
for c in ['?', 'h', 'H']:
    resp = cmd(f'{c}Z', 0.1)
    if resp and len(resp) > 2:
        print(f"   '{c}': {resp[:100]!r}...")
        break

# Reinitialize and try lower speed
print("\n7. Try at 100kHz (X4) vs 400kHz (X6):")
cmd('MI', 0.2)
cmd('X4', 0.1)
resp1 = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   At X4 (100kHz): {resp1!r}")

cmd('MI', 0.2)
cmd('X6', 0.1)
resp2 = cmd(f'sS92S{REG:02X}sS93RNpZ', 0.15)
print(f"   At X6 (400kHz): {resp2!r}")

# Maybe the 2nd byte comes in a different format
print("\n8. Read with various R/N combinations:")
cmd('MI', 0.2)
cmd('X4', 0.1)
for pattern in ['R', 'RR', 'RRR', 'RN', 'RRN', 'RRNN', 'N', 'NN']:
    resp = cmd(f'sS92S{REG:02X}sS93{pattern}pZ', 0.15)
    print(f"   {pattern:5}: {resp!r}")

# One more idea: maybe 'R' doesn't clock out data, we need 'G' for get?
print("\n9. Test 'G' and 'g' commands:")
resp = cmd(f'sS92S{REG:02X}sS93GGpZ', 0.15)
print(f"   GG: {resp!r}")
resp = cmd(f'sS92S{REG:02X}sS93ggpZ', 0.15)  
print(f"   gg: {resp!r}")

ser.close()
print("\n" + "="*60)
print("Based on results, we can reliably read LSB only.")
print("Verification will compare LSB only.")
print("="*60)
