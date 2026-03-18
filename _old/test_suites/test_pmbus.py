"""
Vishay Com Bridge - Protocol Decoder
Based on analysis:
- 0xC9 = NAK/Error
- 0xD0 = ACK/Success (no data)
- 0x01 at addr 0x14 = device present/ready
- Alt Setting 2 required
"""

import ctypes
import libusb
import time

VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02
I2C_ADDR = 0x14

def send_receive(handle, data, timeout=500):
    """Send data and receive response."""
    buf_out = (ctypes.c_ubyte * len(data))(*data)
    transferred = ctypes.c_int()
    
    result = libusb.bulk_transfer(
        handle, EP_OUT, buf_out, len(data),
        ctypes.byref(transferred), timeout
    )
    if result != 0:
        return None
    
    buf_in = (ctypes.c_ubyte * 64)()
    result = libusb.bulk_transfer(
        handle, EP_IN, buf_in, 64,
        ctypes.byref(transferred), timeout
    )
    if result != 0:
        return None
    
    return bytes(buf_in[:transferred.value])


def test_pmbus_read():
    """Test PMBus read operations."""
    ctx = ctypes.POINTER(libusb.context)()
    libusb.init(ctypes.byref(ctx))
    
    handle = libusb.open_device_with_vid_pid(ctx, VISHAY_VID, VISHAY_PID)
    if not handle:
        print("Device not found!")
        return
    
    libusb.claim_interface(handle, 0)
    libusb.set_interface_alt_setting(handle, 0, 2)
    
    print("=" * 60)
    print("PMBus Read Protocol Testing")
    print("=" * 60)
    
    # The response pattern suggests:
    # - First byte echoed
    # - Second byte is status/data
    # 
    # For PMBus read, typical sequence is:
    # 1. Write: [addr_W, cmd]
    # 2. Read:  [addr_R] -> data
    
    print("\n1. Testing write-then-read sequence:")
    
    # Try: Send write address + command, then read address
    addr_w = I2C_ADDR << 1        # 0x28 (write)
    addr_r = (I2C_ADDR << 1) | 1  # 0x29 (read)
    
    sequences = [
        # Format: (description, [packets])
        ("Write cmd, then Read", [[addr_w, 0x78], [addr_r]]),
        ("Single packet W+R", [[addr_w, 0x78, addr_r]]),
        ("Addr + Cmd + ReadLen", [[I2C_ADDR, 0x78, 0x01]]),
        ("Addr + Cmd + ReadLen 2", [[I2C_ADDR, 0x78, 0x02]]),
    ]
    
    for desc, packets in sequences:
        print(f"\n   {desc}:")
        for pkt in packets:
            resp = send_receive(handle, pkt)
            print(f"      {[f'{x:02X}' for x in pkt]} -> {resp.hex() if resp else 'None'}")
    
    # Test 2: Try different command structures
    print("\n2. Testing longer read requests:")
    
    # Maybe the format is: [addr, cmd, num_bytes_to_read]
    for read_len in [1, 2, 3, 4, 8]:
        packet = [I2C_ADDR, 0x78] + [0x00] * read_len
        resp = send_receive(handle, packet)
        print(f"   Addr+Cmd+{read_len} zeros -> {resp.hex() if resp else 'None'}")
    
    # Test 3: Try with explicit read flag
    print("\n3. Testing with read flag in address:")
    
    for cmd in [0x78, 0x79, 0x8B]:  # STATUS_BYTE, STATUS_WORD, READ_VOUT
        # Standard I2C/SMBus read sequence
        packets = [
            [I2C_ADDR, cmd],              # Simple
            [I2C_ADDR | 0x80, cmd],       # With read flag?
            [addr_w, cmd, addr_r, 0x01],  # W-addr, cmd, R-addr, len
        ]
        print(f"\n   Command 0x{cmd:02X}:")
        for pkt in packets:
            resp = send_receive(handle, pkt)
            print(f"      {[f'{x:02X}' for x in pkt]} -> {resp.hex() if resp else 'None'}")
    
    # Test 4: Look for initialization/config commands
    print("\n4. Testing init/config sequences:")
    
    init_sequences = [
        [0x00, 0x00],              # Reset?
        [0x01, 0x00],              # Mode 1?
        [0x02, 0x00],              # Mode 2?
        [0x10, 0x00],              # Config?
        [0x10, 0x01],              # Enable?
        [0x10, 0x64],              # Set speed 100kHz?
        [0x10, 0x90, 0x01],        # Set speed + enable?
        [0x20, I2C_ADDR],          # Set target addr?
        [0x30, I2C_ADDR],          
        [0x40, I2C_ADDR],
        [0x50, I2C_ADDR],
    ]
    
    for seq in init_sequences:
        resp = send_receive(handle, seq)
        print(f"   {[f'{x:02X}' for x in seq]} -> {resp.hex() if resp else 'None'}")
    
    # Test 5: Try a known working pattern from earlier
    print("\n5. Re-testing successful patterns:")
    
    # [0x14, ...] with various suffixes
    for suffix in [[], [0x00], [0x01], [0x78], [0x00, 0x78], [0x78, 0x00], [0x78, 0x01], [0x78, 0x02]]:
        packet = [I2C_ADDR] + suffix
        resp = send_receive(handle, packet)
        status = "OK" if resp and resp[-1] != 0xC9 else "NAK"
        print(f"   {[f'{x:02X}' for x in packet]:30} -> {resp.hex() if resp else 'None':15} [{status}]")
    
    # Test 6: Multi-byte response handling
    print("\n6. Testing for multi-byte responses:")
    
    # Send longer packets to trigger longer responses
    for length in range(1, 17):
        packet = [I2C_ADDR] + [0x78] + [0x00] * (length - 2) if length > 2 else [I2C_ADDR, 0x78][:length]
        if len(packet) > 0:
            resp = send_receive(handle, packet)
            if resp and len(resp) > 2:
                print(f"   Len {length}: {resp.hex()} ({len(resp)} bytes)")
    
    libusb.release_interface(handle, 0)
    libusb.close(handle)
    libusb.exit(ctx)
    print("\n" + "=" * 60)


if __name__ == "__main__":
    test_pmbus_read()
