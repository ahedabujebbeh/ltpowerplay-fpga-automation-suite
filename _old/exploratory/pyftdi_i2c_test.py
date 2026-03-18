"""
Try pyftdi library for proper I2C/SMBus word read support
pyftdi provides direct MPSSE access to FTDI chips with proper I2C protocol
"""
import time
import sys

print("="*70)
print("PYFTDI I2C TEST - Proper SMBus Word Read")
print("="*70)

try:
    from pyftdi.i2c import I2cController, I2cNackError
    from pyftdi.ftdi import Ftdi
    
    # List available FTDI devices
    print("\nSearching for FTDI devices...")
    devices = Ftdi.list_devices()
    print(f"Found {len(devices)} device(s):")
    for dev in devices:
        print(f"  {dev}")
    
    if not devices:
        print("No FTDI devices found!")
        sys.exit(1)
    
    # Try to open I2C controller
    print("\nInitializing I2C controller...")
    i2c = I2cController()
    
    # Try different URL formats
    urls_to_try = [
        'ftdi://ftdi:232h/1',
        'ftdi://ftdi:2232/1', 
        'ftdi://ftdi:4232/1',
        'ftdi:///1',
        'ftdi://ftdi:ft232h/1',
    ]
    
    connected = False
    for url in urls_to_try:
        try:
            print(f"  Trying {url}...")
            i2c.configure(url, frequency=100000)  # 100kHz
            connected = True
            print(f"  ✓ Connected via {url}")
            break
        except Exception as e:
            print(f"    Failed: {e}")
    
    if not connected:
        # Try with explicit device
        print("\n  Trying explicit device configuration...")
        try:
            i2c.configure('ftdi://ftdi:232h:FT6V1CP2/1', frequency=100000)
            connected = True
        except:
            pass
    
    if connected:
        # Get I2C port for LTC2937 at address 0x49
        print("\nGetting I2C port for address 0x49...")
        ltc2937 = i2c.get_port(0x49)
        
        # Try to read DEVICE_ID register (0x23)
        print("\nReading DEVICE_ID register (0x23)...")
        print("Expected: 0x0457")
        
        try:
            # SMBus word read: write register address, then read 2 bytes
            data = ltc2937.read_from(0x23, 2)  # Read 2 bytes from register 0x23
            
            if len(data) >= 2:
                lsb = data[0]
                msb = data[1]
                word = (msb << 8) | lsb
                print(f"\n✓ SUCCESS! Read 2 bytes:")
                print(f"  LSB: 0x{lsb:02X}")
                print(f"  MSB: 0x{msb:02X}")
                print(f"  Word: 0x{word:04X}")
                
                if word == 0x0457:
                    print(f"\n✓✓✓ PERFECT MATCH! Full word read works! ✓✓✓")
            else:
                print(f"  Only got {len(data)} bytes: {data.hex()}")
                
        except I2cNackError:
            print("  Device NACK'd the read request")
        except Exception as e:
            print(f"  Read error: {e}")
        
        # Try reading other registers
        print("\n" + "-"*50)
        print("Reading multiple registers...")
        
        test_regs = [
            (0x23, "DEVICE_ID", 0x0457),
            (0x00, "WRITE_PROT", None),
            (0x10, "V1_SEQ", None),
        ]
        
        for reg, name, expected in test_regs:
            try:
                data = ltc2937.read_from(reg, 2)
                if len(data) >= 2:
                    word = (data[1] << 8) | data[0]
                    status = ""
                    if expected and word == expected:
                        status = " ✓ MATCH"
                    print(f"  0x{reg:02X} ({name}): 0x{word:04X}{status}")
            except Exception as e:
                print(f"  0x{reg:02X} ({name}): Error - {e}")
        
        i2c.terminate()
        
except ImportError as e:
    print(f"Import error: {e}")
    print("pyftdi may not be properly installed")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*70)
