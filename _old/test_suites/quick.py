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

# Init
for c in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    cmd(c)

# Write then read
print("Write:", cmd('sSAAS98pZ'))
print("Read RN:", cmd('sSABRNpZ'))
print("Read R:", cmd('sSABRpZ'))
print("Read N:", cmd('sSABNpZ'))

# Try without extra S
cmd('sSAAS98pZ')  # Write again
print("sABRN:", cmd('sABRNpZ'))

h.close()
