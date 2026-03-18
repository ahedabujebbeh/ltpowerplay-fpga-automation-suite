"""Full init and scan"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c):
    h.write(c.encode())
    time.sleep(0.15)
    rx = h.getQueueStatus()
    r = h.read(rx) if rx else b''
    h.purge(3)
    return r.decode('ascii', errors='replace').strip()

# FULL init from capture
print('Full init:')
for c in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    r = cmd(c)
    print(f'  {c}: {r}')

# Scan around 0x55
print('\nScan 0x50-0x60:')
for addr in range(0x50, 0x60):
    probe = cmd(f'sS{addr<<1:02X}pZ')
    if probe == '':
        print(f'  0x{addr:02X}: ACK')
    elif 'N' not in probe:
        print(f'  0x{addr:02X}: {probe}')

h.close()
print('Done')
