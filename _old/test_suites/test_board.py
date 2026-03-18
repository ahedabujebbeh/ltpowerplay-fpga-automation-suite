"""
Test I2C communication with board connected
"""
import ctypes
import libusb

VISHAY_VID = 0x205F
VISHAY_PID = 0x0001
EP_IN = 0x81
EP_OUT = 0x02
I2C_ADDR = 0x14

def send_recv(handle, data, timeout=500):
    buf_out = (ctypes.c_ubyte * len(data))(*data)
    transferred = ctypes.c_int()
    
    result = libusb.bulk_transfer(handle, EP_OUT, buf_out, len(data), ctypes.byref(transferred), timeout)
    if result != 0:
        return None, f"Send err: {result}"
    
    buf_in = (ctypes.c_ubyte * 64)()
    result = libusb.bulk_transfer(handle, EP_IN, buf_in, 64, ctypes.byref(transferred), timeout)
    if result != 0:
        return None, f"Recv err: {result}"
    
    return bytes(buf_in[:transferred.value]), None

def main():
    ctx = ctypes.POINTER(libusb.context)()
    libusb.init(ctypes.byref(ctx))
    
    handle = libusb.open_device_with_vid_pid(ctx, VISHAY_VID, VISHAY_PID)
    if not handle:
        print("Device not found!")
        return
    
    libusb.claim_interface(handle, 0)
    libusb.set_interface_alt_setting(handle, 0, 2)
    
    print("=" * 60)
    print("I2C Test with Board Connected")
    print("=" * 60)
    
    # Test 1: Check device presence at 0x14
    print("\n1. Device presence check at 0x14:")
    resp, err = send_recv(handle, [I2C_ADDR])
    print(f"   [{I2C_ADDR:02X}] -> {resp.hex() if resp else err}")
    
    # Test 2: Try STATUS_BYTE (0x78) with various formats
    print("\n2. STATUS_BYTE (0x78) with different packet formats:")
    
    test_packets = [
        ([I2C_ADDR, 0x78], "addr + cmd"),
        ([0x11, I2C_ADDR, 0x01, 0x01, 0x78], "0x11 + addr + wlen=1 + rlen=1 + cmd"),
        ([0x11, I2C_ADDR, 0x01, 0x00, 0x78], "0x11 + addr + wlen=1 + rlen=0 + cmd"),
        ([0x11, I2C_ADDR, 0x00, 0x01], "0x11 + addr + wlen=0 + rlen=1 (read only)"),
        ([0x12, I2C_ADDR, 0x01], "0x12 + addr + len=1"),
        ([0x12, I2C_ADDR, 0x02], "0x12 + addr + len=2"),
        ([0x13, I2C_ADDR, 0x78, 0x01], "0x13 + addr + cmd + rlen"),
        ([0x13, I2C_ADDR, 0x78, 0x02], "0x13 + addr + cmd + rlen=2"),
    ]
    
    for pkt, desc in test_packets:
        resp, err = send_recv(handle, pkt)
        print(f"   {desc:45} -> {resp.hex() if resp else err}")
    
    # Test 3: Try write then read as two operations
    print("\n3. Two-step: Write register pointer, then Read:")
    
    # Write register address
    resp1, _ = send_recv(handle, [0x11, I2C_ADDR, 0x01, 0x00, 0x78])
    print(f"   Write [0x78] -> {resp1.hex() if resp1 else 'ERR'}")
    
    # Read data
    resp2, _ = send_recv(handle, [0x12, I2C_ADDR, 0x01])
    print(f"   Read 1 byte -> {resp2.hex() if resp2 else 'ERR'}")
    
    resp3, _ = send_recv(handle, [0x12, I2C_ADDR, 0x02])
    print(f"   Read 2 bytes -> {resp3.hex() if resp3 else 'ERR'}")
    
    # Test 4: I2C Scan for all devices
    print("\n4. I2C Bus Scan (checking all addresses):")
    found = []
    for addr in range(0x08, 0x78):
        resp, _ = send_recv(handle, [addr], timeout=50)
        if resp and len(resp) >= 2 and resp[1] != 0xC9:
            found.append((addr, resp.hex()))
    
    if found:
        print(f"   Found {len(found)} devices:")
        for addr, resp in found:
            print(f"      0x{addr:02X} -> {resp}")
    else:
        print("   No devices responded!")
    
    # Test 5: Try STATUS_WORD (2 bytes)
    print("\n5. STATUS_WORD (0x79) - 2 byte read:")
    
    word_packets = [
        ([0x11, I2C_ADDR, 0x01, 0x02, 0x79], "0x11 wlen=1 rlen=2"),
        ([0x13, I2C_ADDR, 0x79, 0x02], "0x13 cmd+rlen=2"),
        ([I2C_ADDR, 0x79, 0x02], "addr+cmd+len"),
    ]
    
    for pkt, desc in word_packets:
        resp, err = send_recv(handle, pkt)
        print(f"   {desc:30} -> {resp.hex() if resp else err}")
    
    # Test 6: Try READ_VOUT (0x8B)
    print("\n6. READ_VOUT (0x8B) - actual measurement:")
    resp, _ = send_recv(handle, [0x11, I2C_ADDR, 0x01, 0x02, 0x8B])
    print(f"   Response: {resp.hex() if resp else 'ERR'}")
    
    # Cleanup
    libusb.release_interface(handle, 0)
    libusb.close(handle)
    libusb.exit(ctx)
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()
