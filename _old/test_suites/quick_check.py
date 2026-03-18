"""Quick check if LTC3888 is present"""
import ftd2xx as ftd
import time

print("DC1613A + LTC3888 Quick Check")
print("="*50)

h = ftd.open(0)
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

# Init
h.write(b'L012C14Z')
time.sleep(0.15)
h.purge(3)

# Try various probe methods for 0x55
print("\nProbing address 0x55 (LTC3888)...")

# Method 1: Uppercase format
h.purge(3)
h.write(b'sS AApZ')  # 0xAA = 0x55 << 1
time.sleep(0.1)
rx = h.getQueueStatus()
resp = h.read(rx) if rx > 0 else b''
print(f"  Uppercase 'sSAApZ': {resp}")

# Method 2: Lowercase format
h.purge(3)
h.write(b'saap')
time.sleep(0.1)
rx = h.getQueueStatus()
resp = h.read(rx) if rx > 0 else b''
print(f"  Lowercase 'saap': {resp}")

# Try reading a register (VOUT_MODE = 0x20)
print("\nTrying to read VOUT_MODE (0x20)...")
h.purge(3)
h.write(b'sSAAS20rSABRpZ')
time.sleep(0.15)
rx = h.getQueueStatus()
resp = h.read(rx) if rx > 0 else b''
print(f"  Response: {resp}")

h.close()
print("\nDone")
print("\nIf all responses show 'N' or empty, the LTC3888 is not detected.")
print("Please check:")
print("  1. LTC3888 board is powered (VIN connected)")
print("  2. 570XPS cable is connected to J45")
print("  3. LTPowerPlay can see the device when clicking 'Go Online'")
