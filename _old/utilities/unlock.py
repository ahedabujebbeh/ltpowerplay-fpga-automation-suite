"""Try unlocking device for reads"""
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
print("Init...")
for c in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    cmd(c)

# Try disabling write protect
# WRITE_PROTECT is 0x10
print("\nDisable write protect (0x10):")
print("  Write 0x00 to 0x10:", cmd('sSAAS10S00pZ'))  # Disable protection

# Try clearing faults
# CLEAR_FAULTS is 0x03
print("\nClear faults (0x03):")
print("  Send CLEAR_FAULTS:", cmd('sSAAS03pZ'))

# Try setting PAGE explicitly
print("\nSet PAGE=0 (0x00):")
print("  Write PAGE=0:", cmd('sSAAS00S00pZ'))

# Now try read
print("\nTry reading PMBUS_REVISION (0x98):")
cmd('sSAAS98pZ')
print("  Read:", cmd('sSABRNpZ'))

# Maybe the issue is we need SMBus block protocol?
# Try block read: write command, restart, read count + data
print("\nTry different read format - write then restart-read in one cmd:")
# The 'r' should be repeated start
result = cmd('sSAAS98rSABRpZ')
print("  sSAAS98rSABRpZ:", result)

# What about the 'e' command that returned 'e' earlier?
print("\nTest 'e' command:")
print("  e:", cmd('e'))
print("  e0:", cmd('e0'))
print("  e1:", cmd('e1'))

# What if we need to use the 'B' commands for bus transactions?
print("\nTry 'B' (bus) commands:")
cmd('B0000Z')  # Some bus setup
print("  After B0000Z, h=", cmd('h'))
print("  After B0000Z, y=", cmd('y'))

# Check bus status with different commands
print("\nBus status commands:")
for c in ['y', 'Y', 'h', 'H', 'v', 'V']:
    r = cmd(c)
    if r and 'xxx' not in r:
        print(f"  {c}: {r}")

h.close()
print("\nDone")
