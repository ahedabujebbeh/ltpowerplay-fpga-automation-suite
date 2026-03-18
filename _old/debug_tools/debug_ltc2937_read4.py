"""
Final debug - we can read LSB, now let's get MSB too
"""
import serial
import time

I2C_ADDR = 0x49
WRITE_ADDR = I2C_ADDR << 1        # 0x92
READ_ADDR = (I2C_ADDR << 1) | 1   # 0x93

ser = serial.Serial('COM4', 460800, timeout=1.0)
time.sleep(0.3)

def send_cmd(cmd, delay=0.1):
    ser.reset_input_buffer()
    if isinstance(cmd, str):
        cmd = cmd.encode()
    ser.write(cmd)
    time.sleep(delay)
    return ser.read(ser.in_waiting)

# Initialize
for _ in range(3):
    send_cmd(b'MI', 0.2)
send_cmd(b'X4', 0.1)

print("LTC2937 Word Read - Final Tests")
print("="*60)

REG = 0x23  # DEVICE_ID, expect 0x0457

print(f"\nTarget: Reg 0x{REG:02X} (DEVICE_ID) = 0x0457")
print("  LSB should be 0x57")
print("  MSB should be 0x04")

# Method A: Two R's with ACK then NACK
print("\n--- Method A: R (ACK) then N (NACK) ---")
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  RN: {resp!r} → '{resp.decode('ascii', errors='replace').strip()}'")

# Method B: Use longer read buffer indicator
print("\n--- Method B: Tell adapter to read 2 bytes ---")
# The 'C02' seemed to work - let's understand it
# C might be "count" - set byte count to read

# First set count
send_cmd(b'C02Z', 0.05)
# Then do normal read
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  After C02: {resp!r}")

# Reset and try inline
send_cmd(b'MI', 0.1)
send_cmd(b'X4', 0.05)

# Method C: Inline C02
cmd = f'C02sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  C02 inline: {resp!r}")

# Method D: Read two bytes with R then R (both ACK) then stop
print("\n--- Method D: RR (both ACK) then stop ---")
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RRpZ'
resp = send_cmd(cmd, 0.1)
print(f"  RR: {resp!r}")

# Method E: Do TWO complete transactions to read LSB and MSB
print("\n--- Method E: Increment register for MSB ---")
# LTC2937 has word registers, so we can't just read reg+1
# But let's see what's at reg+1
cmd_lsb = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
cmd_msb = f'sS{WRITE_ADDR:02X}S{REG+1:02X}sS{READ_ADDR:02X}RNpZ'
lsb = send_cmd(cmd_lsb, 0.1)
msb = send_cmd(cmd_msb, 0.1)
print(f"  Reg 0x{REG:02X}: {lsb!r}")
print(f"  Reg 0x{REG+1:02X}: {msb!r}")

print("\n--- Method F: Full verification read sequence ---")
# Let's do what works and read LSB only for now, but for ALL registers
test_regs = [
    (0x23, "DEVICE_ID", 0x0457),
    (0x00, "WRITE_PROT", 0x3AA8),
    (0x10, "V1_SEQ_UP_DOWN", 0x0000),
    (0x01, "SPECIAL_LOT", 0x2313),
]

print(f"{'REG':<6} {'NAME':<20} {'EXPECTED':<10} {'LSB_READ':<10} {'LSB_OK'}")
print("-"*60)
for reg, name, expected in test_regs:
    cmd = f'sS{WRITE_ADDR:02X}S{reg:02X}sS{READ_ADDR:02X}RNpZ'
    resp = send_cmd(cmd, 0.08)
    resp_str = resp.decode('ascii', errors='replace').strip()
    
    expected_lsb = expected & 0xFF
    try:
        if len(resp_str) >= 2 and resp_str[0:2].isalnum():
            read_lsb = int(resp_str[0:2], 16)
            ok = "✓" if read_lsb == expected_lsb else "✗"
            print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     0x{read_lsb:02X}       {ok} (expect 0x{expected_lsb:02X})")
        else:
            print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     ERROR      ✗")
    except Exception as e:
        print(f"0x{reg:02X}   {name:<20} 0x{expected:04X}     PARSE ERR  ✗ ({e})")

print("\n--- Method G: SMBus Word Read Protocol ---")
# Standard SMBus word read:
# [S] [Addr+W] [A] [Cmd] [A] [Sr] [Addr+R] [A] [DataLow] [A] [DataHigh] [N] [P]
# 
# In DC1613A language:
# s = start
# S = send, device should ACK
# r or s = repeated start
# R = receive byte, master sends ACK
# N = receive byte, master sends NACK (last byte)
# p = stop

# The issue: RN should give us 2 bytes but only gives 1
# Maybe we need to tell it to expect 2 bytes BEFORE the transaction

# Try setting up a "word read" mode
send_cmd(b'MI', 0.1)  # Reset
send_cmd(b'X4', 0.05) # Speed

# Try 'W' command for word
cmd = f'W{WRITE_ADDR:02X}{REG:02X}Z'
resp = send_cmd(cmd, 0.15)
print(f"  W (word?) command: {resp!r}")

# Try 'w' then read
send_cmd(f'w{WRITE_ADDR:02X}Z'.encode(), 0.05)
cmd = f'sS{WRITE_ADDR:02X}S{REG:02X}sS{READ_ADDR:02X}RNpZ'
resp = send_cmd(cmd, 0.1)
print(f"  After w{WRITE_ADDR:02X}: {resp!r}")

print("\n" + "="*60)
print("CONCLUSION: We can reliably read the LSB.")
print("For full word read, we may need a different approach.")
print("="*60)

ser.close()
