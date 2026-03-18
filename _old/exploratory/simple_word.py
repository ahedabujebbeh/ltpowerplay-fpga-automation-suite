"""Simple word read test"""
import ftd2xx as ftd
import time

def fresh_read(reg, read_suffix='RRpZ'):
    """Do a fresh connection and single read"""
    h = ftd.open(0)
    h.resetDevice()
    time.sleep(0.3)
    h.setBaudRate(460800)
    h.setDataCharacteristics(8, 0, 0)
    h.setTimeouts(500, 500)
    h.purge(3)
    
    def cmd(c, wait=0.1):
        h.purge(3)
        h.write(c.encode())
        time.sleep(wait)
        rx = h.getQueueStatus()
        return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    cmd('L012C14Z')
    cmd('a55b00Z')
    cmd('B0000Z')
    
    full_cmd = f'sSAAS{reg:02X}sSAB{read_suffix}'
    resp = cmd(full_cmd)
    h.close()
    return resp

# Test key registers
print("Word read test (using RRpZ pattern)")
regs = [
    (0x98, 'PMBUS_REV'),
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
    (0xE6, 'IC_DEVICE_ID'),
    (0xE7, 'MFR_SPECIAL_ID'),
    (0x21, 'VOUT_CMD'),
]

for reg, name in regs:
    r = fresh_read(reg, 'RRpZ')
    print(f"{name:15s} 0x{reg:02X}: '{r}'")
    
print("\nUsing RNpZ:")
for reg, name in regs:
    r = fresh_read(reg, 'RNpZ')
    print(f"{name:15s} 0x{reg:02X}: '{r}'")

print("\nDone")
