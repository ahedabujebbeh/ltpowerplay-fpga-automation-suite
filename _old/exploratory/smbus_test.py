"""Test if there's an SMBus transaction command"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.2):
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    r = h.read(rx) if rx else b''
    h.purge(3)
    return r.decode('ascii', errors='replace').strip()

# Init
print('Init...')
for c in ['L012C14Z', 'a55b01Z', 'bD1Z', 'a55b00Z', 'B0000Z']:
    cmd(c)

# I wonder if we need to use a different approach entirely
# Looking at the capture, the 'sSAAS00S00SCFpZ' includes what looks like a PEC byte
# The format seems to be: s S<addr> S<cmd> S<data> S<pec> p Z

# What if the read format should be: s S<addr> S<cmd> r S<addr+1> R<count> p Z
# Where R<count> means read that many bytes

print('\nTrying read with count byte:')
# Write register, restart, read address, then read COUNT bytes
# Maybe: sSAAS98rSABR01pZ where 01 is "read 1 byte"
for n in ['R01', 'R1', 'R02', 'R2']:
    c = f'sSAAS98rSAB{n}pZ'
    r = cmd(c)
    print(f'  {c}: {r}')

# What about uppercase R followed by hex count?
print('\nTrying R with hex count:')
cmd('sSAAS98pZ')  # Write register first
for fmt in ['R1', 'R01', 'R1pZ', 'R01pZ', 'sR1pZ', 'sABR1pZ']:
    r = cmd(f's{fmt}')
    if r and 'loader' not in r:
        print(f'  s{fmt}: {r}')

# Maybe the way to read is completely different
# What if reads come back through a different channel?
print('\nCheck if there is a buffer to read:')

# Do a write-read transaction
cmd('sSAAS98pZ')  # Write register
cmd('sSABRNpZ')   # Read

# Now check various "get" commands
for c in ['g', 'G', 'get', 'GET', 'dZ', 'DZ', 'D']:
    r = cmd(c)
    if r and 'loader' not in r.lower():
        print(f'  {c}: {r}')

# What about the 'v' command that returned lots of 'x'?
# That might be a data buffer
print('\nCheck v command (data buffer?):')
cmd('sSAAS98pZ')  # Write register
cmd('sSABRNpZ')   # Read

r = cmd('v')
if r:
    # Check if it contains actual data mixed in
    unique_chars = set(r)
    print(f'  v returned {len(r)} chars, unique: {unique_chars}')

h.close()
print('Done')
