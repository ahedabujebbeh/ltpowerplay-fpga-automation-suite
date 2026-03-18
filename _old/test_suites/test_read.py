"""
Test LTC3888 read methods - run AFTER closing GUI
"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

addr = 0x55
wa = addr << 1
ra = wa | 1

def cmd(c, wait=0.1):
    h.purge(3)
    time.sleep(0.01)
    h.write(c.encode())
    time.sleep(wait)
    for _ in range(3):
        rx = h.getQueueStatus()
        if rx > 0:
            break
        time.sleep(0.02)
    r = h.read(rx) if rx else b''
    return r.decode('ascii', errors='replace').strip()

print('=== Initializing DC1613A ===')
print('Init:', cmd('L012C14Z'))
print('Addr:', cmd(f'a{addr:02X}b00Z'))
print('Speed:', cmd('B0000Z'))
time.sleep(0.1)

print('\n=== Testing read methods ===')

# Test registers
test_regs = [0x00, 0x10, 0x21, 0x33, 0x45]

print('\nMethod 1: w shortcut')
for reg in test_regs:
    r = cmd(f'w{reg:02X}Z', 0.15)
    print(f'  0x{reg:02X}: [{r}] len={len(r)}')

print('\nMethod 2: SMBus RNpZ (read word)')
for reg in test_regs:
    c = f'sS{wa:02X}S{reg:02X}sS{ra:02X}RNpZ'
    r = cmd(c, 0.15)
    print(f'  0x{reg:02X}: [{r}] len={len(r)}')

print('\nMethod 3: SMBus QZ (read byte)')
for reg in test_regs:
    c = f'sS{wa:02X}S{reg:02X}sS{ra:02X}QZ'
    r = cmd(c, 0.15)
    print(f'  0x{reg:02X}: [{r}] len={len(r)}')

print('\nMethod 4: r block read')
for reg in test_regs:
    r = cmd(f'r{reg:02X}02Z', 0.15)
    print(f'  0x{reg:02X}: [{r}] len={len(r)}')

h.close()
print('\nDone - close this and tell me which method works best')
