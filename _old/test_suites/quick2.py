"""Quick test of critical read behavior"""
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

print("Probe:", 'ACK' if cmd('sSAApZ') == '' else 'NACK')

# The key question: why does the two-transaction read return FF?
# Theory: maybe the adapter doesn't hold the bus between transactions
# and the device loses the register pointer

# Let's try keeping everything in one Z execution
print("\n=== Single Z execution tests ===")

# Build up command without sending Z until the end
tests = [
    'sSAAS98psSABRNpZ',      # write, stop, start, read (two trans in one Z)
    'sSAAS98sSABRNpZ',       # write, start again (no explicit stop), read
    'sSAAS98rSABRNpZ',       # write, restart, read (standard SMBus)
    'sSAAS98sABRNpZ',        # write, s (new start?), read addr without S
]
for t in tests:
    resp = cmd(t, 0.3)
    print(f"  {t}: '{resp}'")

# What if R and N are supposed to output something?
print("\n=== Check R output ===")
# Write register address first
cmd('sSAAS98pZ')
# Just do start, read address, then R
resp = cmd('sSABpZ')  # Just send read address, stop
print(f"  sSABpZ (send read addr): '{resp}'")

# Maybe R reads the last received byte from a buffer?
resp = cmd('RZ')
print(f"  RZ alone: '{resp}'")

resp = cmd('NZ')
print(f"  NZ alone: '{resp}'")

h.close()
print("Done")
