"""
570XPS / DC1613A Command Protocol Test
The cable uses text-based commands at 460800 baud
"""
import ftd2xx as ftd
import time


def test_570xps_commands():
    print("="*60)
    print("570XPS / DC1613A COMMAND TEST")
    print("="*60)
    
    # Open device
    handle = ftd.open(0)
    
    # Configure for 460800 baud
    handle.resetDevice()
    time.sleep(0.1)
    handle.setBitMode(0, 0)  # Serial mode
    handle.setBaudRate(460800)
    handle.setDataCharacteristics(
        ftd.defines.BITS_8,
        ftd.defines.STOP_BITS_1,
        ftd.defines.PARITY_NONE
    )
    handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
    handle.setLatencyTimer(2)
    handle.setTimeouts(1000, 1000)
    
    print("✓ Configured at 460800 baud")
    
    def send_command(cmd, wait=0.2):
        """Send command and read response"""
        handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        
        # Send command
        if isinstance(cmd, str):
            cmd = cmd.encode()
        handle.write(cmd)
        time.sleep(wait)
        
        # Read response
        rx = handle.getQueueStatus()
        if rx > 0:
            response = handle.read(rx)
            # Filter modem status bytes
            filtered = bytearray()
            i = 0
            while i < len(response):
                if i + 1 < len(response) and response[i] == 0x4E:
                    i += 2
                else:
                    filtered.append(response[i])
                    i += 1
            return filtered
        return b''
    
    # Test various text commands
    print("\n" + "="*60)
    print("TESTING TEXT COMMANDS")
    print("="*60)
    
    # Try common commands
    commands = [
        b'\r\n',           # Newline (get prompt)
        b'?\r\n',          # Help
        b'help\r\n',       # Help
        b'ver\r\n',        # Version
        b'version\r\n',    # Version
        b'status\r\n',     # Status
        b'info\r\n',       # Info
        b'scan\r\n',       # Scan I2C bus
        b'i2c\r\n',        # I2C mode
        b'smbus\r\n',      # SMBus mode
    ]
    
    for cmd in commands:
        response = send_command(cmd, 0.3)
        if response:
            # Try to decode as text
            try:
                text = response.decode('ascii', errors='replace')
                text = text.strip()
                if text and len(text) > 1:
                    print(f"\nCmd: {cmd.strip()}")
                    print(f"  Response: {text[:200]}")
            except:
                print(f"\nCmd: {cmd.strip()}")
                print(f"  Response (hex): {response.hex()[:100]}")
    
    # Try sending just Enter to get a prompt
    print("\n" + "="*60)
    print("GETTING COMMAND PROMPT")
    print("="*60)
    
    # Clear and wait
    handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
    time.sleep(0.5)
    
    # Send newlines
    handle.write(b'\r\n\r\n')
    time.sleep(0.5)
    
    rx = handle.getQueueStatus()
    if rx > 0:
        response = handle.read(rx)
        # Filter
        filtered = bytearray()
        i = 0
        while i < len(response):
            if i + 1 < len(response) and response[i] == 0x4E:
                i += 2
            else:
                filtered.append(response[i])
                i += 1
        
        try:
            text = filtered.decode('ascii', errors='replace')
            print(f"Prompt/Response:\n{text}")
        except:
            print(f"Response (hex): {filtered.hex()}")
    
    # Try SMBus read command formats
    print("\n" + "="*60)
    print("TRYING SMBus COMMANDS")
    print("="*60)
    
    smbus_commands = [
        # Common command formats for SMBus tools
        b'r 55 79\r\n',        # Read addr 0x55, reg 0x79
        b'read 55 79\r\n',     # Read
        b'rb 55 79\r\n',       # Read byte
        b'rw 55 79\r\n',       # Read word  
        b'smbus r 55 79\r\n',  # SMBus read
        b'i2c r 55 79\r\n',    # I2C read
        b's55r79\r\n',         # Short format
        b'55 79 r\r\n',        # Another format
        b'k 55 79\r\n',        # K format
        b'$55$79\r\n',         # $ format
    ]
    
    for cmd in smbus_commands:
        response = send_command(cmd, 0.3)
        if response:
            try:
                text = response.decode('ascii', errors='replace').strip()
                if text:
                    print(f"Cmd: {cmd.strip().decode()}")
                    print(f"  -> {text[:100]}")
            except:
                print(f"Cmd: {cmd.strip()}")
                print(f"  -> {response.hex()[:50]}")
    
    handle.close()
    print("\n" + "="*60)
    print("TEST COMPLETE")
    print("="*60)


if __name__ == "__main__":
    test_570xps_commands()
