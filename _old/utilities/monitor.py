"""Monitor all responses during read sequence"""
import ftd2xx as ftd
import time

h = ftd.open(0)
h.resetDevice()
time.sleep(0.5)
h.setBaudRate(460800)
h.setDataCharacteristics(8, 0, 0)
h.setTimeouts(100, 100)  # Short timeout for faster polling
h.purge(3)
time.sleep(0.2)

def monitor_send(cmd):
    """Send command and monitor all responses"""
    print(f"\n>>> Sending: {cmd}")
    h.purge(3)
    h.write(cmd.encode() if isinstance(cmd, str) else cmd)
    
    # Poll for responses
    all_resp = []
    for i in range(20):  # Poll for 1 second
        time.sleep(0.05)
        rx = h.getQueueStatus()
        if rx > 0:
            data = h.read(rx)
            all_resp.append((i*50, data))
            print(f"  [{i*50}ms] {data}")
    return all_resp

# Initialize
print("=== Initialize ===")
for cmd in ['L012C14Z', 'a55b00Z', 'B0000Z']:
    h.purge(3)
    h.write(cmd.encode())
    time.sleep(0.15)
    rx = h.getQueueStatus()
    if rx: h.read(rx)

# Write PAGE = 0
h.write(b'sSAAS00S00pZ')
time.sleep(0.1)
h.purge(3)

print("\n=== Monitor read sequence ===")

# Method 1: Two-transaction read for PMBUS_REVISION
print("\n--- Method 1: Two transactions ---")
monitor_send('sSAAS98pZ')  # Write register
monitor_send('sSABRNpZ')   # Read

# Method 2: Single transaction with restart
print("\n--- Method 2: Single with restart ---")
monitor_send('sSAAS98rSABRNpZ')

# Method 3: What about just RN without the S before AB?
print("\n--- Method 3: Different restart format ---")  
monitor_send('sSAAS98rABRNpZ')

# Method 4: Check the 'N' response - is it NACK or data?
# If I write a known value and read it back...
print("\n--- Method 4: Write and read back ---")
monitor_send('sSAAS00S00pZ')  # Write PAGE=0
monitor_send('sSAAS00pZ')     # Read PAGE command
monitor_send('sSABRNpZ')      # Read result

# The empty responses suggest the command isn't executing
# Maybe we need to check with 'y' for status
print("\n--- Check status ---")
monitor_send('y')

h.close()
print('\nDone')
