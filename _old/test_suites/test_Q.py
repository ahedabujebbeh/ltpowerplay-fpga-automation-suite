"""Test Q command for byte reads discovered in Wireshark capture"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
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

# Init exactly like capture
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("Testing Q command for byte reads")
print("="*50)

# Test with our known format first
print("\n1) Our format (sSAAS{reg}sSABRNpZ):")
cmd('a55b00Z')
r = cmd('sSAAS98sSABRNpZ')
print(f"  PMBUS_REV: '{r}'")

# Now test with Q instead of RN
print("\n2) Try Q instead of RN (sSAAS{reg}sSABQpZ):")
cmd('a55b00Z')
r = cmd('sSAAS98sSABQpZ')
print(f"  PMBUS_REV: '{r}'")

# Try Q without p at end
print("\n3) Try Q without p (sSAAS{reg}sSABQZ):")
cmd('a55b00Z')
r = cmd('sSAAS98sSABQZ')
print(f"  PMBUS_REV: '{r}'")

# Try the exact format from capture (but with our address)
# Capture: sSAAS1BS01S7EsSABQ (but different address scheme)
print("\n4) Try with 1B prefix (sSAAS1BS01S{reg}sSABQZ):")
cmd('a55b00Z')
r = cmd('sSAAS1BS01S98sSABQZ')
print(f"  PMBUS_REV: '{r}'")

# The capture uses address 0x55, so write addr should be AA, read AB
# Let's try exact capture format
print("\n5) Try different Q positions:")
test_cmds = [
    'sSAAS98sSABQZ',      # Q only
    'sSAAS98sSABQpZ',     # Q then p
    'sSAAS98sSABQNpZ',    # Q then N then p
    'sS1BS01S98sS1BQZ',   # Using 1B as address like capture
]
for c in test_cmds:
    cmd('a55b00Z')
    r = cmd(c)
    print(f"  '{c}': '{r}'")

# Let's try WW for word read (since w works)
print("\n6) Try WW for word read:")
cmd('a55b00Z')
r = cmd('sSAAS79sSABWWpZ')
print(f"  STATUS_WORD with WW: '{r}'")

cmd('a55b00Z')
r = cmd('sSAAS79sSABWpZ')
print(f"  STATUS_WORD with W: '{r}'")

# The working 'w' command might be different from inline W
print("\n7) Verify 'w' command still works:")
cmd('a55b00Z')
r = cmd('w79Z')
print(f"  STATUS_WORD with w79Z: '{r}'")

h.close()
print("\nDone")
