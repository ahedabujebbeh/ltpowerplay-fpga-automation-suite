"""Try different bus/mode configurations"""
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

def send(cmd, wait=0.2):
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx > 0 else ''

def test_read():
    """Test reading PMBUS_REVISION"""
    # Write register
    r1 = send('sSAAS98pZ')
    # Read
    r2 = send('sSABRNpZ')
    return r1, r2

print("=== Test different bus modes ===")
# The 'b' command seems to set bus mode
# From capture: bD1Z

for mode in ['0', '1', '2', '3', 'D0', 'D1', 'D2', 'D3', 'E0', 'E1']:
    # Initialize fresh
    send('L012C14Z')  # I2C speed
    send('a55b00Z')   # Address
    resp = send(f'b{mode}Z')  # Set mode
    send('B0000Z')    # Bus config
    
    # Test read
    w, r = test_read()
    print(f"  b{mode}Z: mode_resp='{resp}', write='{w}', read='{r}'")

print("\n=== Test different B (bus config) values ===")
for bval in ['0000', '0001', '0010', '0100', '1000', '00FF', 'FF00', 'FFFF']:
    send('L012C14Z')
    send('a55b00Z')
    send('bD1Z')
    resp = send(f'B{bval}Z')
    
    w, r = test_read()
    print(f"  B{bval}Z: config_resp='{resp}', write='{w}', read='{r}'")

print("\n=== Try different I2C speeds ===")
# L command format: L<param>Z
# From capture: L012C14Z which might be "0x012C" and "0x14" = 300 and 20
for speed in ['012C14', '006414', 'C804', '190004']:  # Various speeds
    send(f'L{speed}Z')
    send('a55b00Z')
    send('bD1Z')
    send('B0000Z')
    
    w, r = test_read()
    print(f"  L{speed}Z: write='{w}', read='{r}'")

h.close()
print('\nDone')
