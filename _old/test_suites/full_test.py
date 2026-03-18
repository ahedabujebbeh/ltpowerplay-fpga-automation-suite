"""Full initialization test with LTPowerPlay detection"""
import ftd2xx as ftd
import time
import subprocess

print("DC1613A + LTC3888 Full Test")
print("="*50)

# Check if LTPowerPlay is running
try:
    result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq LTpowerPlay.exe'], 
                          capture_output=True, text=True, timeout=5)
    if 'LTpowerPlay.exe' in result.stdout:
        print("WARNING: LTPowerPlay.exe is running!")
        print("Please close it before running this script.")
        print("="*50)
except:
    pass

try:
    h = ftd.open(0)
except Exception as e:
    print(f"ERROR: Cannot open device: {e}")
    print("Another application may be using the DC1613A.")
    exit(1)

h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
time.sleep(0.1)

# Device ID
h.write(b'i')
time.sleep(0.2)
rx = h.getQueueStatus()
if rx > 0:
    print(f"Adapter: {h.read(rx).decode('ascii', errors='replace').strip()}")

print("\n--- Running full init sequence from capture ---")

# Full init sequence discovered from Wireshark
init_cmds = [
    ('L012C14Z', 'I2C clock config'),
    ('a55b01Z', 'Set address 0x55, bus 1'),
    ('bD1Z', 'Bus mode'),
    ('B0000Z', 'Bus config'),
]

for cmd, desc in init_cmds:
    h.purge(3)
    h.write(cmd.encode())
    time.sleep(0.15)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx > 0 else b''
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  {cmd}: {text} ({desc})")

print("\n--- Probing LTC3888 at 0x55 ---")

# Try probe
h.purge(3)
h.write(b'sSAApZ')
time.sleep(0.1)
rx = h.getQueueStatus()
resp = h.read(rx) if rx > 0 else b''
text = resp.decode('ascii', errors='replace').strip()
print(f"  Probe 0x55: '{text}' ({'ACK!' if text and 'N' not in text else 'NACK'})")

# Try reading registers
print("\n--- Reading LTC3888 registers ---")
regs = [
    (0x00, 'PAGE'),
    (0x20, 'VOUT_MODE'),
    (0x79, 'STATUS_WORD'),
    (0x8B, 'READ_VOUT'),
]

for reg, name in regs:
    h.purge(3)
    # Format: s + addr_w + reg + restart + addr_r + read + stop + Z
    cmd = f'sSAAS{reg:02X}rSABRpZ'
    h.write(cmd.encode())
    time.sleep(0.15)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx > 0 else b''
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  {name} (0x{reg:02X}): {text}")

# Full bus scan
print("\n--- Full I2C bus scan ---")
found = []
for addr in range(0x08, 0x78):
    addr_w = addr << 1
    h.purge(3)
    h.write(f'sS{addr_w:02X}pZ'.encode())
    time.sleep(0.03)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx > 0 else b''
    text = resp.decode('ascii', errors='replace').strip()
    if text and 'N' not in text:
        found.append(addr)
        print(f"  Found: 0x{addr:02X} - {text[:20]}")

h.close()

print(f"\n{'='*50}")
print(f"Total devices found: {len(found)}")
if 0x55 in found:
    print("SUCCESS: LTC3888 detected at 0x55!")
else:
    print("LTC3888 NOT detected at 0x55")
    if found:
        print(f"Found devices at: {[hex(a) for a in found]}")
print("="*50)
