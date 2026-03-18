"""Word read - find correct R count"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.15):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''

# Init  
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')
cmd('sSAAS00S00pZ')  # PAGE 0

print("=== R count test ===")
for num_R in range(1, 12):
    pattern = 'R' * num_R + 'N'
    full_cmd = f'sSAAS79sSAB{pattern}pZ'
    resp = cmd(full_cmd, 0.2)
    if resp and 'loader' not in resp.lower():
        print(f"  {num_R:2d} R's + N: '{resp}' (len={len(resp)}, bytes={len(resp)//2})")

print("\n=== Try different register with R count ===")
# MFR_SPECIAL_ID (0xE7) should be 2 bytes
for num_R in range(1, 12):
    pattern = 'R' * num_R + 'N'
    full_cmd = f'sSAASE7sSAB{pattern}pZ'
    resp = cmd(full_cmd, 0.2)
    if resp and 'loader' not in resp.lower():
        print(f"  E7 with {num_R:2d} R's + N: '{resp}'")

h.close()
