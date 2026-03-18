"""Simple test - reinit before each word read"""
import ftd2xx as ftd
import time

def fresh_word_read(reg):
    """Do a completely fresh connection for each word read"""
    h = ftd.open(0)
    h.resetDevice()
    time.sleep(0.4)
    h.setBaudRate(460800)
    h.setDataCharacteristics(8, 0, 0)
    h.setTimeouts(500, 500)
    h.purge(3)
    
    def cmd(c, wait=0.12):
        h.purge(3)
        h.write(c.encode())
        time.sleep(wait)
        rx = h.getQueueStatus()
        return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    cmd('L012C14Z')
    cmd('a55b00Z')
    cmd('B0000Z')
    
    resp = cmd(f'w{reg:02X}Z')
    h.close()
    return resp

def fresh_byte_read(reg):
    """Fresh connection for byte read"""
    h = ftd.open(0)
    h.resetDevice()
    time.sleep(0.4)
    h.setBaudRate(460800)
    h.setDataCharacteristics(8, 0, 0)
    h.setTimeouts(500, 500)
    h.purge(3)
    
    def cmd(c, wait=0.12):
        h.purge(3)
        h.write(c.encode())
        time.sleep(wait)
        rx = h.getQueueStatus()
        return h.read(rx).decode('ascii', errors='replace').strip() if rx else ''
    
    cmd('L012C14Z')
    cmd('a55b00Z')
    cmd('B0000Z')
    
    resp = cmd(f'sSAAS{reg:02X}sSABRNpZ')
    h.close()
    return resp

print("Fresh connection for each read:")
print("="*50)

# Byte reads
print("\nByte reads:")
for reg, name in [(0x98, 'PMBUS_REV'), (0x00, 'PAGE'), (0x01, 'OPERATION')]:
    r = fresh_byte_read(reg)
    print(f"  {name}: '{r}'")

# Word reads
print("\nWord reads:")
for reg, name in [(0x79, 'STATUS_WORD'), (0x8B, 'READ_VOUT'), (0x21, 'VOUT_CMD')]:
    r = fresh_word_read(reg)
    print(f"  {name}: '{r}'")

print("\nDone")
