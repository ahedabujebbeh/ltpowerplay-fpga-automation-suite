"""Test EXACT init sequence from capture"""
import ftd2xx as ftd
import time
import subprocess

print("DC1613A - Exact Init Sequence Test")
print("="*50)

# Check for LTPowerPlay
try:
    result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq LTpowerPlay.exe'], 
                          capture_output=True, text=True, timeout=5)
    if 'LTpowerPlay.exe' in result.stdout:
        print("!!! WARNING: LTPowerPlay.exe is RUNNING !!!")
        print("Close LTPowerPlay first!\n")
except:
    pass

try:
    h = ftd.open(0)
except Exception as e:
    print(f"ERROR: Cannot open device - {e}")
    print("Is LTPowerPlay still open?")
    exit(1)

h.resetDevice()
time.sleep(0.5)  # Longer reset delay
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(1000, 1000)
h.purge(3)
time.sleep(0.2)

def send(cmd, desc="", wait=0.2):
    h.purge(3)
    if isinstance(cmd, str):
        cmd = cmd.encode()
    h.write(cmd)
    time.sleep(wait)
    rx = h.getQueueStatus()
    resp = h.read(rx) if rx > 0 else b''
    text = resp.decode('ascii', errors='replace').strip()
    print(f"  {cmd.decode()}: '{text}' {desc}")
    return resp

# Get device ID
print("\nDevice identification:")
send('i', '(device ID)', 0.3)

# EXACT init sequence from capture
print("\n--- Init Sequence (from Wireshark) ---")
send('L012C14Z', '(I2C clock config)')
send('a55b01Z', '(addr 0x55, bus 1)')
send('bD1Z', '(bus mode)')
send('a55b00Z', '(addr 0x55, bus 0)')
send('B0000Z', '(bus config)')

# Now probe
print("\n--- Probing 0x55 ---")
h.purge(3)
h.write(b'sSAApZ')
time.sleep(0.15)
rx = h.getQueueStatus()
resp = h.read(rx) if rx > 0 else b''
text = resp.decode('ascii', errors='replace').strip()
ack = text and 'N' not in text
print(f"  Probe result: '{text}' - {'ACK!' if ack else 'NACK'}")

if ack:
    print("\n--- Reading LTC3888 ---")
    # Try the exact command from capture
    send('sSAAS00S00SCFpZ', '(write PAGE=0)')
else:
    # Try I2C scan
    print("\n--- Scanning I2C bus ---")
    for addr in range(0x08, 0x78):
        h.purge(3)
        h.write(f'sS{addr<<1:02X}pZ'.encode())
        time.sleep(0.03)
        rx = h.getQueueStatus()
        resp = h.read(rx) if rx > 0 else b''
        text = resp.decode('ascii', errors='replace').strip()
        if text and 'N' not in text:
            print(f"  Found 0x{addr:02X}: {text[:30]}")

h.close()
print("\nDone")
