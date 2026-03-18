"""
DC1613A Protocol Analysis
Systematically discover command format by:
1. Testing single-character commands
2. Testing multi-byte patterns
3. Looking for ACK/NACK responses
"""
import ftd2xx as ftd
import time
import string


class DC1613A:
    def __init__(self):
        self.handle = None
        
    def connect(self):
        self.handle = ftd.open(0)
        self.handle.resetDevice()
        time.sleep(0.3)
        self.handle.setBitMode(0, 0)
        self.handle.setBaudRate(460800)
        self.handle.setDataCharacteristics(ftd.defines.BITS_8, ftd.defines.STOP_BITS_1, ftd.defines.PARITY_NONE)
        self.handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
        self.handle.setLatencyTimer(2)
        self.handle.setTimeouts(1000, 1000)
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.2)
        
    def close(self):
        if self.handle:
            self.handle.close()
            
    def send_raw(self, data, wait=0.15):
        """Send raw data, return raw (unfiltered) response"""
        if isinstance(data, str):
            data = data.encode()
        self.handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.02)
        self.handle.write(data)
        time.sleep(wait)
        rx = self.handle.getQueueStatus()
        if rx > 0:
            return self.handle.read(rx)
        return b''
    
    def send(self, data, wait=0.15):
        """Send data, return filtered response"""
        resp = self.send_raw(data, wait)
        # Filter modem status bytes (0x4E XX)
        filtered = bytearray()
        i = 0
        while i < len(resp):
            if i + 1 < len(resp) and resp[i] == 0x4E:
                i += 2
            elif i + 1 < len(resp) and resp[i] == 0x01:
                i += 2  # Also filter 0x01 status
            else:
                filtered.append(resp[i])
                i += 1
        return bytes(filtered)


def analyze_response_patterns():
    dc = DC1613A()
    dc.connect()
    
    print("="*70)
    print("DC1613A Protocol Analysis")
    print("="*70)
    
    # Get ID
    resp = dc.send(b'i')
    print(f"Device ID: {resp.decode('ascii', errors='replace').strip()}")
    
    # 1. Single printable character commands
    print("\n" + "="*70)
    print("SINGLE CHARACTER COMMANDS (filtered responses)")
    print("="*70)
    
    responses = {}
    for c in string.printable[:-5]:  # Skip whitespace at end
        resp = dc.send(c.encode())
        if resp and len(resp) > 0:
            # Categorize response
            resp_key = resp.hex()
            if resp_key not in responses:
                responses[resp_key] = []
            responses[resp_key].append(c)
    
    # Group by response
    print("\nGrouped by response:")
    for resp_hex, chars in sorted(responses.items(), key=lambda x: len(x[1]), reverse=True):
        try:
            resp_text = bytes.fromhex(resp_hex).decode('ascii', errors='replace')
        except:
            resp_text = "?"
        chars_str = ''.join(chars)
        print(f"  {resp_hex[:30]:32} ({resp_text[:15]:15}) <- {chars_str[:20]}")
    
    # 2. Look for specific responses
    print("\n" + "="*70)
    print("SPECIFIC RESPONSE ANALYSIS")
    print("="*70)
    
    # Commands that gave meaningful responses
    test_cmds = [
        (b'i', "Device ID"),
        (b'I', "Device ID upper"),
        (b'?', "Help/info"),
        (b'v', "Version"),
        (b'V', "Version upper"),
        (b'M', "Mode"),
        (b'm', "mode lower"),
        (b'A', "ACK"),
        (b'a', "ack lower"),
        (b'N', "NACK"),
        (b'n', "nack lower"),
        (b'S', "Start"),
        (b's', "start lower"),
        (b'P', "Stop"),
        (b'p', "stop lower"),
        (b'R', "Restart"),
        (b'r', "restart lower"),
        (b'W', "Write"),
        (b'w', "write lower"),
    ]
    
    for cmd, desc in test_cmds:
        resp = dc.send(cmd)
        if resp:
            try:
                text = resp.decode('ascii')
                print(f"  {cmd.decode():2} ({desc:15}): {text[:50]}")
            except:
                print(f"  {cmd.decode():2} ({desc:15}): {resp.hex()[:50]}")
    
    # 3. Test two-byte commands with 0x55 (LTC3888 address)
    print("\n" + "="*70)
    print("TWO-BYTE COMMANDS WITH 0x55 (LTC3888)")
    print("="*70)
    
    prefixes = list(string.ascii_uppercase) + list(string.ascii_lowercase) + list(string.digits)
    
    for prefix in prefixes:
        cmd = prefix.encode() + bytes([0x55])
        resp = dc.send(cmd)
        if resp and len(resp) > 0:
            try:
                text = resp.decode('ascii')
                print(f"  {prefix}55 (0x{prefix.encode().hex()}55): {text[:40]}")
            except:
                print(f"  {prefix}55 (0x{prefix.encode().hex()}55): {resp.hex()[:40]}")
    
    # 4. Test SMBus-style read/write commands
    print("\n" + "="*70)
    print("SMBUS-STYLE COMMANDS")
    print("="*70)
    
    smbus_cmds = [
        # Address + register byte sequences
        bytes([0x55, 0x99]),        # Direct addr+reg
        bytes([0xAA, 0x99]),        # 8-bit write addr + reg  
        b'55 99',                   # Space separated ASCII
        b'55,99',                   # Comma separated
        b'55.99',                   # Dot separated
        b'0x55 0x99',              # Hex prefix
        b'$55 $99',                # Dollar hex
        b'r55 99',                 # r prefix
        b'R55 99',                 # R prefix
        b'w55 99',                 # w prefix
        b'W55 99',                 # W prefix
    ]
    
    for cmd in smbus_cmds:
        resp = dc.send(cmd)
        if resp:
            try:
                text = resp.decode('ascii')
                if text.strip():
                    print(f"  {cmd}: {text[:40]}")
            except:
                print(f"  {cmd.hex()}: {resp.hex()[:40]}")
    
    # 5. Binary command format exploration
    print("\n" + "="*70)
    print("BINARY COMMAND STRUCTURE")
    print("="*70)
    
    # Try: <opcode><length><data...>
    print("\n<opcode><addr> format:")
    for opcode in [0x01, 0x02, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80, 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0, 0xF0]:
        cmd = bytes([opcode, 0x55])
        resp = dc.send(cmd)
        if resp and len(resp) > 0:
            print(f"  0x{opcode:02X} 55: {resp.hex()[:30]} = {resp[:15]}")
    
    # Try: <start><addr_w><reg><restart><addr_r><read>
    print("\n<start><addr><reg><restart><addr_r><read> format:")
    sequences = [
        bytes([ord('S'), 0xAA, 0x99, ord('R'), 0xAB, ord('r')]),
        bytes([ord('S'), 0xAA, 0x99, ord('s'), 0xAB, ord('r')]),
        bytes([ord('s'), 0xAA, 0x99, ord('r'), 0xAB, ord('r')]),
    ]
    for seq in sequences:
        resp = dc.send(seq, 0.3)
        print(f"  {seq.hex()}: {resp.hex() if resp else 'no response'}")
    
    dc.close()
    print("\n" + "="*70)
    print("Analysis Complete")
    print("="*70)


if __name__ == "__main__":
    analyze_response_patterns()
