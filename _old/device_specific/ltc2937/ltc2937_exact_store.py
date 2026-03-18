"""
LTC2937 - Exact store sequence from capture
Sequence: 0x2E, read 0x28, 0x2D, 0x2C
"""
import time
import ftd2xx as ftd
import xml.etree.ElementTree as ET

ON_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"

def load_config(f):
    tree = ET.parse(f)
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

def cmd(c, w=0.15):
    h.write(c.encode())
    time.sleep(w)
    rx = h.getQueueStatus()
    r = h.read(rx) if rx else b''
    h.purge(3)
    return r

def read_word(reg):
    r = cmd(f'w{reg:02X}Z', 0.1)
    if len(r) >= 4:
        return (int(r[2:4], 16) << 8) | int(r[0:2], 16)
    return None

def write_word(reg, data):
    cmd(f'sS92S{reg:02X}S{data&0xFF:02X}S{(data>>8)&0xFF:02X}pZ')

def send_byte(c):
    cmd(f'sS92S{c:02X}pZ', 0.5)

# Init
cmd('L012C14Z')
cmd('a49b00Z')
cmd('B0000Z')

on_regs = load_config(ON_FILE)

print("="*60)
print("LTC2937 - Exact Capture Store Sequence")
print("="*60)

v1 = read_word(0x04)
print(f"\nCurrent V1_THR = 0x{v1:04X}")
print(f"Target = 0x{on_regs[0x04]:04X}")

# Program
if v1 != on_regs[0x04]:
    print("\n[1] Programming...")
    write_word(0x00, 0x3AA8)
    for reg in range(0x01, 0x24):
        if reg in on_regs:
            write_word(reg, on_regs[reg])
    v1 = read_word(0x04)
    print(f"    V1_THR = 0x{v1:04X}")

# Exact store sequence from capture
print("\n[2] Executing exact store sequence from capture...")
print("    send_byte(0x2E)")
send_byte(0x2E)

print("    read_word(0x28)")
val = read_word(0x28)
print(f"    -> 0x{val:04X}")

print("    send_byte(0x2D)")
send_byte(0x2D)

# There's a long gap in capture before 0x2C
print("    Waiting 3 seconds...")
time.sleep(3)

print("    send_byte(0x2C)")
send_byte(0x2C)

print("    Waiting 3 seconds...")
time.sleep(3)

v1 = read_word(0x04)
print(f"\n[3] V1_THR = 0x{v1:04X}")

h.close()

print("\n" + "="*60)
print(f"POWER CYCLE and check V1_THR = 0x{on_regs[0x04]:04X}")
print("="*60)
