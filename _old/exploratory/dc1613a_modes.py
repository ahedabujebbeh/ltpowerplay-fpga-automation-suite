"""
DC1613A Mode Investigation
'M' command triggers "go to loader end" - likely mode switch
"""
import ftd2xx as ftd
import time


def investigate_modes():
    handle = ftd.open(0)
    handle.resetDevice()
    time.sleep(0.2)
    
    # Configure for 460800 baud
    handle.setBitMode(0, 0)
    handle.setBaudRate(460800)
    handle.setDataCharacteristics(ftd.defines.BITS_8, ftd.defines.STOP_BITS_1, ftd.defines.PARITY_NONE)
    handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
    handle.setLatencyTimer(2)
    handle.setTimeouts(1000, 1000)
    
    def send_and_read(data, wait=0.3):
        handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        if isinstance(data, str):
            data = data.encode()
        handle.write(data)
        time.sleep(wait)
        rx = handle.getQueueStatus()
        if rx > 0:
            resp = handle.read(rx)
            # Filter modem bytes
            filtered = bytearray()
            i = 0
            while i < len(resp):
                if i + 1 < len(resp) and resp[i] == 0x4E:
                    i += 2
                else:
                    filtered.append(resp[i])
                    i += 1
            return filtered
        return b''
    
    print("="*60)
    print("DC1613A Mode Investigation")
    print("="*60)
    
    # First get info
    resp = send_and_read(b'i')
    print(f"Initial info: {resp.decode('ascii', errors='replace')[:50]}")
    
    # Let's try the 'M' command variations
    print("\n--- Mode Commands ---")
    
    mode_cmds = [
        'M',
        'M0', 'M1', 'M2', 'M3', 'M4',
        'm',
        'm0', 'm1', 'm2', 'm3',
        'mode',
        'MODE',
    ]
    
    for cmd in mode_cmds:
        resp = send_and_read(cmd, 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  '{cmd}': {text[:60]}")
    
    # After mode change, what's the new protocol?
    print("\n--- After potential mode change, test commands again ---")
    
    # Send 'i' again
    resp = send_and_read(b'i')
    print(f"Info after: {resp.decode('ascii', errors='replace')[:50]}")
    
    # Try simple byte commands
    print("\n--- Testing 'sXX' format (common for SMBus) ---")
    
    # Many adapters use sXX format where XX is hex address
    s_cmds = [
        's55',      # Address 55
        'sAA',      # 0xAA = 0x55<<1 write
        'sAB',      # 0xAB = 0x55<<1 | 1 read
        's55r99',   # Read 99 from 55
        's55w99',   # Write to 99 on 55
        's55,99',   # Comma format
    ]
    
    for cmd in s_cmds:
        resp = send_and_read(cmd, 0.2)
        if resp:
            text = resp.decode('ascii', errors='replace')
            print(f"  '{cmd}': {text[:60]}")
    
    # Try lowercase hex commands
    print("\n--- Testing address:register format ---")
    
    colon_cmds = [
        '55:99',
        '55:99r',
        '55:99w',
        '55:99:r',
        '0x55:0x99',
        'r55:99',
        'w55:99',
        'read:55:99',
        'rr 55 99',    # Read register
        'wr 55 99',    # Write register
    ]
    
    for cmd in colon_cmds:
        resp = send_and_read(cmd, 0.2)
        if resp and len(resp) > 1:
            text = resp.decode('ascii', errors='replace')
            print(f"  '{cmd}': {text[:60]}")
    
    # Try 'K' commands (sometimes used for I2C/SMBus)
    print("\n--- Testing 'K' commands ---")
    
    k_cmds = [
        'K',
        'K55',
        'KAA',
        'K 55',
        'K 55 99',
        'K55 99',
        'K:55:99',
    ]
    
    for cmd in k_cmds:
        resp = send_and_read(cmd, 0.2)
        if resp and len(resp) > 0:
            text = resp.decode('ascii', errors='replace')
            print(f"  '{cmd}': {text[:60]}")
    
    # Try 'x' or 'X' for transfer
    print("\n--- Testing 'x' transfer commands ---")
    
    x_cmds = [
        'x',
        'X',
        'x55',
        'X55',
        'xAA',
        'x 55 99',
        'X 55 99',
        'xfer 55 99',
    ]
    
    for cmd in x_cmds:
        resp = send_and_read(cmd, 0.2)
        if resp and len(resp) > 0:
            text = resp.decode('ascii', errors='replace')
            print(f"  '{cmd}': {text[:60]}")
    
    # Now let's try pure binary I2C sequence
    print("\n--- Pure Binary I2C Commands ---")
    
    # Common binary SMBus protocol:
    # Some adapters use: <opcode><length><data...>
    
    # Try opcode-based binary
    for opcode in [0x00, 0x01, 0x02, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xB0]:
        # Try opcode alone
        resp = send_and_read(bytes([opcode]), 0.1)
        if resp and len(resp) > 1:
            print(f"  0x{opcode:02X}: {resp.hex()[:30]} = {resp[:20]}")
    
    # Try two-byte commands
    print("\n--- Two-byte binary commands ---")
    for cmd in [b'\x00\x55', b'\x01\x55', b'\x02\x55', b'\x10\x55', b'\x20\x55', 
                b'\x55\x00', b'\x55\x01', b'\x55\x99', b'\xAA\x99', b'\xAB\x99']:
        resp = send_and_read(cmd, 0.1)
        if resp and len(resp) > 0:
            print(f"  {cmd.hex()}: {resp.hex()[:30]}")
    
    handle.close()
    print("\n" + "="*60)
    print("Done")
    print("="*60)


if __name__ == "__main__":
    investigate_modes()
