"""Fix word read format"""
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

print("=== Test word read formats ===")
# Try different word read formats for MFR_SPECIAL_ID (0xE7)

formats = [
    'sSAASE7sSABRRNpZ',    # RRN - read, read, nack (what we tried)
    'sSAASE7sSABRNRNpZ',   # RN RN - two separate read-nacks?
    'sSAASE7sSABRRpZ',     # RR only, no N
    'sSAASE7sSABNNpZ',     # NN - two nack reads?
    'sSAASE7sSABRNpZ',     # Just 1 byte read
]

for fmt in formats:
    resp = cmd(fmt, 0.3)
    print(f"  {fmt}: '{resp}'")

# The single byte read worked (RN)
# For word, maybe we need to read bytes separately?
print("\n=== Try reading 2 bytes as separate R commands ===")
# Setup register pointer
cmd('sSAASE7pZ')
# Try reading with the working format
resp1 = cmd('sSABRNpZ', 0.2)  # First byte with start
print(f"  First read: '{resp1}'")

# That won't work because we need to keep the transaction going
# Let's try variations with repeated start

print("\n=== Word read experiments ===")
# For SMBus read word: S, Addr+W, Cmd, Sr, Addr+R, DataLow, DataHigh, NACK, P
# In our protocol: s, SAA, SE7, s, SAB, R (low+ACK), N (high+NACK), p, Z

# Wait - R might mean "read with ACK" and N might mean "read with NACK"
# So for word read: R for first byte (ACK), N for last byte (NACK)
tests = [
    ('sSAASE7sSABRNpZ', 'R(ack) then N(nack)'),
    ('sSAASE7sSABRRpZ', 'R R (both ack)'),
    ('sSAASE7sSABNRpZ', 'N R (nack then ack?)'),
    ('sSAASE7sSABNNpZ', 'N N (both nack)'),
]

for fmt, desc in tests:
    resp = cmd(fmt, 0.3)
    print(f"  {fmt} [{desc}]: '{resp}'")

# Let me also check READ_VOUT which should have actual voltage data
print("\n=== Try READ_VOUT (0x8B) ===")
cmd('sSAAS00S00pZ')  # PAGE 0 first

for fmt in ['sSAAS8BsSABRNpZ', 'sSAAS8BsSABRRpZ', 'sSAAS8BsSABNRpZ', 'sSAAS8BsSABRRNpZ']:
    resp = cmd(fmt, 0.2)
    print(f"  {fmt}: '{resp}'")

h.close()
print("\nDone")
