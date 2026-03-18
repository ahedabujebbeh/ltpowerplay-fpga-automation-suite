"""Test LTC3888 full word reads"""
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

# Full init
cmd('L012C14Z')
cmd(f'a{addr:02X}b00Z')
cmd('B0000Z')
time.sleep(0.1)

# Expected values from config
expected = {
    0x10: 0x0000, 0x21: 0x0DAE, 0x33: 0xFBE8, 0x35: 0xCB40, 
    0x36: 0xCB00, 0x45: 0x00B8, 0x55: 0xD3E0, 0x58: 0xCB26
}

print('Testing full word reads with w command:')
print('-' * 60)
passed = 0
failed = 0

for reg, exp in expected.items():
    r = cmd(f'w{reg:02X}Z', 0.1)
    hex_chars = [ch for ch in r if ch in '0123456789ABCDEFabcdef']
    if len(hex_chars) >= 4:
        lsb = int(hex_chars[0] + hex_chars[1], 16)
        msb = int(hex_chars[2] + hex_chars[3], 16)
        val = (msb << 8) | lsb
        match = 'PASS' if val == exp else 'FAIL'
        if val == exp:
            passed += 1
        else:
            failed += 1
        print(f'  0x{reg:02X}: read=0x{val:04X} exp=0x{exp:04X} {match}')
    else:
        failed += 1
        print(f'  0x{reg:02X}: FAILED (got [{r}])')

print('-' * 60)
print(f'Result: {passed} passed, {failed} failed')
h.close()
