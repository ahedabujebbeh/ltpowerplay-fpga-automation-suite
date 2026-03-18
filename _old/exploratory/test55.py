"""Focused test on 0x55"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.1)

def send(cmd, wait=0.15):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

print("Device:", send('i'))

print('\n--- Init ---')
for cmd in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    print(f"  {cmd}: '{send(cmd)}'")

print('\n--- Test addresses 0x54, 0x55, 0x56 individually ---')
for addr in [0x54, 0x55, 0x56, 0x5A, 0x5B]:
    cmd = f'sS{addr<<1:02X}pZ'
    resp = send(cmd, 0.1)
    print(f"  0x{addr:02X} ({cmd}): '{resp}' - {'NACK' if 'N' in resp else 'ACK!' if resp == '' else resp}")

print('\n--- Try SMBus Write then Read at 0x55 ---')
# Write PAGE command (0x00) with value 0x00
print("Write PAGE=0x00:")
resp = send('sSAAS00S00pZ', 0.2)
print(f"  sSAAS00S00pZ: '{resp}'")

# Try reading 2 bytes 
print("\nRead 2 bytes with restart:")
resp = send('sSABRRpZ', 0.2)
print(f"  sSABRRpZ: '{resp}'")

print('\n--- Try PMBus block read format ---')
# MFR_SPECIAL_ID is at 0xE7
# Format: Start, write_addr(0xAA), reg(0xE7), Restart, read_addr(0xAB), read bytes
# Let's try: sS{write}S{reg}rS{read}R...pZ
print("Read MFR_SPECIAL_ID (0xE7):")
resp = send('sSAASE7rSABRRpZ', 0.2)  # Write reg, restart, read 2 bytes
print(f"  sSAASE7rSABRRpZ: '{resp}'")

print('\n--- Try SMBus read byte format ---')
# Maybe it expects write-reg, stop, then start-read
resp = send('sSAASE7pZ', 0.1)  # Write register address
print(f"  sSAASE7pZ: '{resp}'")
resp = send('sSABRpZ', 0.1)   # Read one byte
print(f"  sSABRpZ: '{resp}'")

print('\n--- Try different read commands ---')
# Maybe 'R' means read with ACK, 'N' means read with NACK (last byte)
resp = send('sSAASE7rSABRNpZ', 0.2)  # R=ack, N=nack for last byte
print(f"  sSAASE7rSABRNpZ: '{resp}'")

h.close()
print('\nDone')
