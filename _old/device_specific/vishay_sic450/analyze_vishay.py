"""
Vishay Com Bridge Protocol - Deep Analysis
Alt Setting 2 works!
"""

import ctypes
import libusb
import time

VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02
I2C_ADDR = 0x14  # SiC450 address

def send_receive(handle, data, timeout=500):
    """Send data and receive response."""
    buf_out = (ctypes.c_ubyte * len(data))(*data)
    transferred = ctypes.c_int()
    
    result = libusb.bulk_transfer(
        handle, EP_OUT, buf_out, len(data),
        ctypes.byref(transferred), timeout
    )
    
    if result != 0:
        return None, f"Send error: {result}"
    
    # Read response
    buf_in = (ctypes.c_ubyte * 64)()
    result = libusb.bulk_transfer(
        handle, EP_IN, buf_in, 64,
        ctypes.byref(transferred), timeout
    )
    
    if result != 0:
        return None, f"Recv error: {result}"
    
    return bytes(buf_in[:transferred.value]), None


def deep_analysis():
    # Initialize
    ctx = ctypes.POINTER(libusb.context)()
    libusb.init(ctypes.byref(ctx))
    
    handle = libusb.open_device_with_vid_pid(ctx, VISHAY_VID, VISHAY_PID)
    if not handle:
        print("Device not found!")
        return
    
    libusb.claim_interface(handle, 0)
    libusb.set_interface_alt_setting(handle, 0, 2)  # Alt 2 works!
    
    print("=" * 60)
    print("Vishay Com Bridge Protocol Analysis")
    print("=" * 60)
    
    # Test 1: Simple byte sends
    print("\n1. Simple byte echo test:")
    for b in [0x00, 0x14, 0x28, 0x29, 0xFF]:
        resp, err = send_receive(handle, [b])
        if resp:
            print(f"   0x{b:02X} -> {resp.hex()}")
    
    # Test 2: Address + PMBus command (potential I2C transaction)
    print("\n2. I2C Address + PMBus commands:")
    pmbus_cmds = {
        0x78: 'STATUS_BYTE',
        0x79: 'STATUS_WORD',
        0x88: 'READ_VIN',
        0x8B: 'READ_VOUT',
        0x8C: 'READ_IOUT',
        0x8D: 'READ_TEMP',
        0x01: 'OPERATION',
        0x21: 'VOUT_COMMAND',
    }
    
    for cmd, name in pmbus_cmds.items():
        # Try format: [addr, cmd]
        resp, err = send_receive(handle, [I2C_ADDR, cmd])
        if resp:
            print(f"   [{I2C_ADDR:02X}, {cmd:02X}] {name:15} -> {resp.hex()}")
    
    # Test 3: Try different packet structures
    print("\n3. Testing different packet formats:")
    
    test_formats = [
        # [header?, addr, cmd, len?]
        ([0x00, I2C_ADDR, 0x78], "Header 0x00"),
        ([0x01, I2C_ADDR, 0x78], "Header 0x01"),
        ([0x02, I2C_ADDR, 0x78], "Header 0x02"),
        ([0x10, I2C_ADDR, 0x78], "Header 0x10"),
        ([0x20, I2C_ADDR, 0x78], "Header 0x20"),
        ([0x52, I2C_ADDR, 0x78], "Header 0x52 (R)"),
        ([0x53, I2C_ADDR, 0x78], "Header 0x53 (S)"),
        
        # Write address (shifted)
        ([I2C_ADDR << 1, 0x78], "AddrW + cmd"),
        ([(I2C_ADDR << 1) | 1, 0x78], "AddrR + cmd"),
        
        # With length
        ([I2C_ADDR, 0x78, 0x01], "Addr + cmd + len1"),
        ([I2C_ADDR, 0x78, 0x02], "Addr + cmd + len2"),
        ([0x01, I2C_ADDR, 0x78, 0x01], "01 + addr + cmd + len"),
        
        # Longer packets
        ([0x00, 0x00, I2C_ADDR, 0x78], "00 00 addr cmd"),
        ([I2C_ADDR, 0x01, 0x78], "addr 01 cmd"),
        ([I2C_ADDR, 0x00, 0x01, 0x78], "addr 00 01 cmd"),
    ]
    
    for packet, desc in test_formats:
        resp, err = send_receive(handle, packet)
        if resp:
            print(f"   {desc:30} {[f'{x:02X}' for x in packet]} -> {resp.hex()}")
    
    # Test 4: I2C scan
    print("\n4. I2C Bus Scan (looking for devices):")
    found_addrs = []
    for addr in range(0x08, 0x78):
        resp, err = send_receive(handle, [addr, 0x78], timeout=100)
        if resp and len(resp) >= 2:
            # Check if second byte is not 0xC9 (NAK)
            if resp[1] != 0xC9:
                found_addrs.append(addr)
                print(f"   Found device at 0x{addr:02X} -> {resp.hex()}")
    
    if not found_addrs:
        print("   No devices found with STATUS_BYTE scan")
        
        # Try simpler presence detection
        print("\n   Trying presence detection with empty write:")
        for addr in [0x14, 0x20, 0x50, 0x54, 0x55, 0x60]:
            resp, err = send_receive(handle, [addr], timeout=100)
            if resp:
                print(f"   0x{addr:02X} -> {resp.hex()}")
    
    # Test 5: Try reading with explicit read command
    print("\n5. Explicit read formats:")
    read_formats = [
        ([0x52, I2C_ADDR], "0x52 + addr (read marker?)"),
        ([I2C_ADDR | 0x80, 0x78], "addr|0x80 + cmd"),
        ([0x80 | I2C_ADDR, 0x78, 0x01], "0x80|addr + cmd + len"),
        ([0xFF, I2C_ADDR, 0x78], "0xFF + addr + cmd"),
        ([I2C_ADDR, 0xFF, 0x78], "addr + 0xFF + cmd"),
    ]
    
    for packet, desc in read_formats:
        resp, err = send_receive(handle, packet)
        if resp:
            print(f"   {desc:35} -> {resp.hex()}")
    
    # Cleanup
    libusb.release_interface(handle, 0)
    libusb.close(handle)
    libusb.exit(ctx)
    print("\n" + "=" * 60)


if __name__ == "__main__":
    deep_analysis()
