"""Test if DC1613A has special commands for word/block reads"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)

def cmd(c, wait=0.2):
    h.purge(3)
    h.write(c.encode())
    time.sleep(wait)
    rx = h.getQueueStatus()
    return h.read(rx).decode('ascii', errors='replace') if rx else ''

# Init
cmd('L012C14Z')
cmd('a55b00Z')
cmd('B0000Z')

print("Testing DC1613A special commands")
print("="*60)

# Try single-letter commands to see what exists
print("\n1) Query available commands with '?' or 'h':")
for c in ['?Z', 'hZ', 'HZ', '?', 'h', 'H']:
    r = cmd(c)
    if r and len(r) > 0:
        print(f"  '{c}': {repr(r[:100])}")

print("\n2) Try 'r' command (read?) with different formats:")
test_cmds = [
    'r79Z',        # Direct register read?
    'rAA79Z',      # With address?
    'r5579Z',      # With short address?
    'r0179Z',      # Page + register?
    'R79Z',
    'RAA79Z',
]
for c in test_cmds:
    cmd('a55b00Z')
    r = cmd(c)
    if r:
        print(f"  '{c}': {repr(r[:80])}")

print("\n3) Try 'w' command (word?) with STATUS_WORD:")
test_cmds = [
    'wAA79ABZ',    # Write addr, reg, read addr
    'W79Z',
    'w79Z',
    'wS79Z',       # word read?
]
for c in test_cmds:
    cmd('a55b00Z')
    r = cmd(c)
    if r:
        print(f"  '{c}': {repr(r[:80])}")

print("\n4) Look at what happens with PMBus ARA (Alert Response Address):")
# ARA is 0x0C, used for getting alert source
cmd('a0Cb00Z')
r = cmd('sS19RNpZ')  # Read from ARA
print(f"  ARA read: {repr(r)}")

print("\n5) Try using Page command before read:")
cmd('a55b00Z')
# First write PAGE = 0
cmd('sSAAS00S00pZ')
time.sleep(0.05)
# Then read STATUS_WORD
r = cmd('sSAAS79sSABRNpZ')
print(f"  After PAGE=0, STATUS_WORD: {repr(r)}")

print("\n6) Try sending command and reading separately:")
cmd('a55b00Z')
# Just send the address+reg
cmd('sSAAS79pZ')
time.sleep(0.05)
# Now try to just read
r = cmd('sSABRNpZ')
print(f"  Separate write/read: {repr(r)}")

print("\n7) The 'e' command (extended?):")
for c in ['e79Z', 'eAA79Z', 'E79Z', 'EAA79Z']:
    cmd('a55b00Z')
    r = cmd(c)
    if r:
        print(f"  '{c}': {repr(r[:80])}")

print("\n8) Check multi-byte I2C transaction format:")
# Maybe we need to specify byte count somehow
# Try: address, reg, count, read
test_formats = [
    'sSAAS79X02sSABRRNpZ',  # X for count?
    'sSAAS79C02sSABRRNpZ',  # C for count?
    'sSAAS79#02sSABRRNpZ',  # # for count?
]
for c in test_formats:
    cmd('a55b00Z')
    r = cmd(c)
    if r:
        print(f"  '{c}': {repr(r[:80])}")

h.close()
print("\nDone")
