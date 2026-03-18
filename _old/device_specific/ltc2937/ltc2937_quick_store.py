"""
LTC2937 - Quick Program + Undocumented Store Test
"""
import time
import ftd2xx as ftd
import xml.etree.ElementTree as ET

ON_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"

def load_config(filename):
    tree = ET.parse(filename)
    regs = {}
    for r in tree.findall('.//Reg'):
        regs[int(r.get('cmd'), 16)] = int(r.get('hex'), 16)
    return regs

h = ftd.open(0)
h.resetDevice()
time.sleep(0.3)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(500, 500)
h.purge(3)
h.write(b'L012C14Z')
time.sleep(0.1)
h.purge(3)
h.write(b'a49b00Z')
time.sleep(0.1)
h.read(h.getQueueStatus())
h.purge(3)

def write_word(reg, data):
    lsb = data & 0xFF
    msb = (data >> 8) & 0xFF
    cmd = f'sS92S{reg:02X}S{lsb:02X}S{msb:02X}pZ'.encode()
    h.write(cmd)
    time.sleep(0.05)
    h.purge(3)

def send_byte(cmd):
    h.write(f'sS92S{cmd:02X}pZ'.encode())
    time.sleep(0.5)
    h.purge(3)

def read_word(reg):
    h.write(f'w{reg:02X}Z'.encode())
    time.sleep(0.1)
    r = h.read(h.getQueueStatus())
    h.purge(3)
    if len(r) >= 4:
        return (int(r[2:4], 16) << 8) | int(r[0:2], 16)
    return None

# Load config
on_regs = load_config(ON_FILE)

print("="*60)
print("LTC2937 Quick Program + Store")
print("="*60)

# Check current
v1 = read_word(0x04)
print(f"\nCurrent V1_THR = 0x{v1:04X}")
print(f"Target V1_THR = 0x{on_regs[0x04]:04X}")

# Program
print("\n[1] Programming ON config...")
write_word(0x00, 0x3AA8)  # Unlock
for reg in range(0x01, 0x24):
    if reg in on_regs:
        write_word(reg, on_regs[reg])

v1 = read_word(0x04)
print(f"    V1_THR now = 0x{v1:04X}")

# Undocumented store sequence
print("\n[2] Undocumented store sequence (0x2E, 0x2E, 0x2D, 0x2C)...")
send_byte(0x2E)
send_byte(0x2E)
send_byte(0x2D)
send_byte(0x2C)

print("    Waiting 3 seconds...")
time.sleep(3)

# Also try the standard store just in case
print("\n[3] Also trying standard STORE_USER (0x25)...")
send_byte(0x25)
time.sleep(3)

# Final read
v1 = read_word(0x04)
print(f"\n[4] Final V1_THR = 0x{v1:04X}")

h.close()

print("\n" + "="*60)
print("POWER CYCLE NOW!")
print(f"Expected V1_THR after: 0x{on_regs[0x04]:04X}")
print("="*60)
