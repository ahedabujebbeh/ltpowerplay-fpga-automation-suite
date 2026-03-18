"""Fresh test of word read"""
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

print("Fresh word read test")
print("="*50)

# Full init
print(f"L012C14Z: '{cmd('L012C14Z')}'")
print(f"a55b00Z: '{cmd('a55b00Z')}'")
print(f"B0000Z: '{cmd('B0000Z')}'")

# Test word reads
print("\nWord reads:")
print(f"w79Z (STATUS_WORD): '{cmd('w79Z')}'")
print(f"w8BZ (READ_VOUT): '{cmd('w8BZ')}'")
print(f"w8CZ (READ_IOUT): '{cmd('w8CZ')}'")
print(f"w21Z (VOUT_CMD): '{cmd('w21Z')}'")

# Test byte reads with Q
print("\nByte reads with Q:")
print(f"sSAAS98sSABQZ: '{cmd('sSAAS98sSABQZ')}'")
print(f"sSAAS00sSABQZ: '{cmd('sSAAS00sSABQZ')}'")
print(f"sSAAS01sSABQZ: '{cmd('sSAAS01sSABQZ')}'")

h.close()
