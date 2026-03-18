"""
570XPS Cable Investigation
Checking device capabilities and trying different modes
"""
import ftd2xx as ftd
import time


def investigate_570xps():
    print("="*60)
    print("570XPS CABLE INVESTIGATION")
    print("="*60)
    
    # List devices
    devices = ftd.listDevices()
    print(f"\nDevices found: {devices}")
    
    if not devices:
        print("No devices found!")
        return
    
    # Open device
    handle = ftd.open(0)
    
    # Get detailed info
    info = handle.getDeviceInfo()
    print(f"\nDevice Info:")
    for key, value in info.items():
        if isinstance(value, bytes):
            value = value.decode()
        print(f"  {key}: {value}")
    
    # Get driver version
    try:
        drv_ver = handle.getDriverVersion()
        print(f"\nDriver Version: {drv_ver}")
    except:
        pass
    
    # Check device type
    # Type 0 = BM, 4 = 2232C, 5 = R, 6 = 2232H, 7 = 4232H, 8 = 232H
    dev_type = info.get('type', 0)
    type_names = {
        0: "FT_DEVICE_BM (FT232B)",
        1: "FT_DEVICE_AM (FT8U232AM)", 
        2: "FT_DEVICE_100AX",
        3: "FT_DEVICE_UNKNOWN",
        4: "FT_DEVICE_2232C",
        5: "FT_DEVICE_232R",
        6: "FT_DEVICE_2232H",
        7: "FT_DEVICE_4232H",
        8: "FT_DEVICE_232H",
    }
    print(f"\nDevice Type: {type_names.get(dev_type, f'Unknown ({dev_type})')}")
    
    # Check EEPROM for product string
    try:
        # Some devices have EEPROM with product info
        print("\nReading EEPROM...")
        handle.eeRead()
        print("  EEPROM read successful")
    except Exception as e:
        print(f"  EEPROM read failed: {e}")
    
    # Try MPSSE mode (for I2C/SPI capable devices)
    print("\n" + "="*60)
    print("TESTING MPSSE MODE")
    print("="*60)
    
    handle.resetDevice()
    time.sleep(0.1)
    
    # Try to enable MPSSE mode (bit-bang mode 2)
    try:
        # Reset to default mode first
        handle.setBitMode(0, 0)
        time.sleep(0.05)
        
        # Try MPSSE mode (0x02 = MPSSE)
        handle.setBitMode(0, 0x02)
        time.sleep(0.05)
        print("  MPSSE mode enabled!")
        
        # Send MPSSE sync command (0xAA)
        handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        handle.write(bytes([0xAA]))  # Sync byte
        time.sleep(0.1)
        
        rx = handle.getQueueStatus()
        if rx > 0:
            response = handle.read(rx)
            print(f"  MPSSE Sync response: {response.hex()}")
            
            # Check for bad command echo (0xFA 0xAA)
            if 0xFA in response:
                print("  Bad command response detected - MPSSE may not be fully supported")
        else:
            print("  No response to sync")
            
        # Try disable clock divide command
        handle.write(bytes([0x8A]))  # Disable clock div 5
        time.sleep(0.05)
        
        # Set clock divisor
        handle.write(bytes([0x86, 0x1D, 0x00]))  # ~100kHz
        time.sleep(0.05)
        
        # Set GPIO state
        handle.write(bytes([0x80, 0x03, 0x03]))  # Both high, both output
        time.sleep(0.05)
        
        print("  MPSSE configured for I2C")
        
    except Exception as e:
        print(f"  MPSSE mode failed: {e}")
    
    # Try Synchronous Bit Bang mode
    print("\n" + "="*60)
    print("TESTING SYNC BIT BANG MODE")
    print("="*60)
    
    handle.resetDevice()
    time.sleep(0.1)
    
    try:
        # Sync bit bang mode (0x04)
        handle.setBitMode(0x03, 0x04)  # Mask = 0x03 (D0,D1 output)
        time.sleep(0.05)
        print("  Sync bit bang mode enabled")
        
        # Write some data
        handle.write(bytes([0x03, 0x01, 0x03, 0x02, 0x03]))
        time.sleep(0.05)
        
        rx = handle.getQueueStatus()
        if rx > 0:
            response = handle.read(rx)
            print(f"  Bit bang response: {response.hex()}")
        
    except Exception as e:
        print(f"  Sync bit bang failed: {e}")
    
    # Reset to normal mode
    print("\n" + "="*60)
    print("TESTING SERIAL MODE")
    print("="*60)
    
    handle.resetDevice()
    time.sleep(0.1)
    handle.setBitMode(0, 0)  # Reset to async serial
    time.sleep(0.05)
    
    # The 570XPS might use a proprietary serial protocol
    # Try sending a query command
    
    baud_rates = [115200, 921600, 460800, 230400, 57600, 9600]
    
    for baud in baud_rates:
        print(f"\nTrying baud: {baud}")
        
        handle.setBaudRate(baud)
        handle.setDataCharacteristics(
            ftd.defines.BITS_8,
            ftd.defines.STOP_BITS_1,
            ftd.defines.PARITY_NONE
        )
        handle.setFlowControl(ftd.defines.FLOW_NONE, 0, 0)
        handle.setLatencyTimer(2)
        handle.setTimeouts(500, 500)
        
        handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
        time.sleep(0.05)
        
        # Try various query formats
        queries = [
            bytes([0x00]),  # Null
            bytes([0x55]),  # Address probe
            bytes([0xFF]),  # All ones
            bytes([0x49]),  # LTPowerPlay cmd byte
            bytes([0x49, 0x01]),  # Short cmd
            bytes([0x49, 0x06, 0x00, 0x01, 0x00]),  # LTPowerPlay init?
        ]
        
        for query in queries:
            handle.purge(ftd.defines.PURGE_RX | ftd.defines.PURGE_TX)
            handle.write(query)
            time.sleep(0.1)
            
            rx = handle.getQueueStatus()
            if rx > 0:
                response = handle.read(min(rx, 32))
                # Filter modem status
                filtered = []
                i = 0
                while i < len(response):
                    if i + 1 < len(response) and response[i] == 0x4E:
                        i += 2
                    else:
                        filtered.append(response[i])
                        i += 1
                
                if filtered and filtered != [0xFF] * len(filtered):
                    print(f"  Query {query.hex()}: Response {bytes(filtered).hex()}")
    
    handle.close()
    print("\n" + "="*60)
    print("INVESTIGATION COMPLETE")
    print("="*60)


if __name__ == "__main__":
    investigate_570xps()
