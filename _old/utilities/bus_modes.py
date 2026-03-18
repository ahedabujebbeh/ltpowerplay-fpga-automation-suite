"""Try different bus modes and settings"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.2)

def send(cmd, wait=0.15):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

def read_byte(reg):
    send(f'sSAAS{reg:02X}pZ')
    return send('sSABRNpZ')

print("=== Try different 'b' bus modes ===")
# The 'b' command seems to set bus mode
# bD1 returned '69' earlier - let's explore this

modes = ['b0', 'b1', 'bD0', 'bD1', 'bD2', 'b00', 'b01', 'b10', 'b11']
for mode in modes:
    # Reset and try each mode
    send('L012C14Z')
    send('a55b00Z')
    resp = send(mode + 'Z')
    
    # Try a read
    send('sSAAS98pZ')
    read_resp = send('sSABRNpZ')
    
    print(f"  {mode}Z: mode_resp='{resp}', read='{read_resp}'")

print("\n=== Try different 'B' bus config ===")
# B0000Z was in the capture
configs = ['B0000', 'B0001', 'B0010', 'B0100', 'B1000', 'BFFFF', 'B00FF', 'BFF00']
for cfg in configs:
    send('L012C14Z')
    send('a55b00Z')
    send('bD1Z')
    resp = send(cfg + 'Z')
    
    # Try read
    send('sSAAS98pZ')
    read_resp = send('sSABRNpZ')
    
    print(f"  {cfg}Z: cfg_resp='{resp}', read='{read_resp}'")

print("\n=== Try different I2C speeds ===")
# L012C14 sets 100kHz, let's try others
speeds = ['L012C14', 'L006414', 'L003214', 'L001914', 'L000A14']  # Different clock dividers
for spd in speeds:
    send(spd + 'Z')
    send('a55b00Z')
    send('B0000Z')
    
    probe = send('sSAApZ')
    if probe == '':
        send('sSAAS98pZ')
        read_resp = send('sSABRNpZ')
        print(f"  {spd}Z: ACK, read='{read_resp}'")
    else:
        print(f"  {spd}Z: NACK")

print("\n=== Check 'a' address command response ===")
# The 'a' command might have important info
for cmd in ['a55b00Z', 'a55b01Z', 'a55b02Z', 'aAAb00Z']:
    resp = send(cmd)
    print(f"  {cmd}: '{resp}'")

h.close()
print("\nDone")
