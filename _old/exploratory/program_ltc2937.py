"""
Program LTC2937 with the correct register values from project files.
Uses simple serial commands.
"""
import serial
import time
import sys

PORT = "COM4"
BAUD = 460800

# ON configuration (sequencer enabled) - from 570XPS_LTC2937_0x49_settings_2019MAY10A.proj
ON_CONFIG = {
    0x00: 0x3AA8, 0x01: 0x2313, 0x02: 0x3A04, 0x03: 0x1000,
    0x04: 0x9B1E, 0x05: 0x9B1E, 0x06: 0x9B1E, 0x07: 0x9B1E,
    0x08: 0x9B1E, 0x09: 0x9B1E,
    0x0A: 0xE000, 0x0B: 0xE000, 0x0C: 0xE000, 0x0D: 0xE000,
    0x0E: 0xE000, 0x0F: 0xE000,
    0x10: 0x0000, 0x11: 0x0000, 0x12: 0x0000, 0x13: 0x0000,
    0x14: 0x0000, 0x15: 0x0000,
    0x16: 0x5801, 0x17: 0x5801, 0x18: 0xA802, 0x19: 0x0802,
    0x1A: 0x5803, 0x1B: 0x5800, 0x1C: 0xA803, 0x1D: 0xA803,
    0x1E: 0x5802, 0x1F: 0x5802, 0x20: 0xA801, 0x21: 0xA801,
    0x22: 0x101F, 0x23: 0x0457,
}

# OFF configuration (sequencer disabled) - from AXUS_LTC2937_0x49_sequencer_off_oct27.proj
OFF_CONFIG = {
    0x00: 0x3AA8, 0x01: 0x2313, 0x02: 0x3A08, 0x03: 0x1111,
    0x04: 0x4B19, 0x05: 0x9B1E, 0x06: 0x462A, 0x07: 0x9B1E,
    0x08: 0x5D3C, 0x09: 0x9B1E,
    0x0A: 0xE000, 0x0B: 0xE000, 0x0C: 0xE000, 0x0D: 0xE000,
    0x0E: 0xE000, 0x0F: 0xE000,
    0x10: 0x0000, 0x11: 0x0000, 0x12: 0x0000, 0x13: 0x0000,
    0x14: 0x0000, 0x15: 0x0000,
    0x16: 0x5801, 0x17: 0x5802, 0x18: 0xA802, 0x19: 0x0803,
    0x1A: 0x5803, 0x1B: 0x5804, 0x1C: 0xA804, 0x1D: 0xA803,
    0x1E: 0x5803, 0x1F: 0x5802, 0x20: 0xA802, 0x21: 0xA801,
    0x22: 0xB03F, 0x23: 0x0457,
}

def main():
    if len(sys.argv) < 2:
        print("Usage: python program_ltc2937.py [on|off]")
        print("  on  - Program ON config")
        print("  off - Program OFF config")
        sys.exit(1)
    
    mode = sys.argv[1].lower()
    if mode not in ['on', 'off']:
        print("Invalid mode. Use 'on' or 'off'")
        sys.exit(1)
    
    config = ON_CONFIG if mode == 'on' else OFF_CONFIG
    
    print(f"Connecting to DC1613A on {PORT}...")
    ser = serial.Serial(PORT, BAUD, timeout=1.0)
    time.sleep(0.3)
    
    # Initialize
    print("Initializing adapter...")
    for _ in range(3):
        ser.write(b'MI')
        time.sleep(0.2)
        ser.read(ser.in_waiting)
    
    # Set I2C speed
    ser.write(b'X4')
    time.sleep(0.1)
    ser.read(ser.in_waiting)
    
    # Set write address
    ser.write(b'w92Z')
    time.sleep(0.05)
    ser.read(ser.in_waiting)
    
    print(f"\nProgramming {mode.upper()} configuration to LTC2937...")
    print("="*50)
    
    errors = 0
    for reg, value in sorted(config.items()):
        lsb = value & 0xFF
        msb = (value >> 8) & 0xFF
        cmd = f'sS92S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        
        ser.reset_input_buffer()
        ser.write(cmd.encode())
        time.sleep(0.02)
        resp = ser.read(ser.in_waiting)
        
        ok = b'N' not in resp
        if not ok:
            errors += 1
        print(f"  Reg 0x{reg:02X} = 0x{value:04X}  {'OK' if ok else 'NACK'}")
    
    print("="*50)
    print(f"Wrote {len(config)} registers, {errors} errors")
    
    if errors == 0:
        print("\nStoring to EEPROM...")
        
        # STORE_USER command
        ser.reset_input_buffer()
        ser.write(b'sS92S25pZ')
        time.sleep(0.1)
        print("  STORE_USER (0x25) sent")
        time.sleep(5)  # Wait for EEPROM
        
        # Undocumented commands
        ser.reset_input_buffer()
        ser.write(b'sS92S2EpZ')
        time.sleep(0.5)
        print("  Command 0x2E sent")
        
        ser.reset_input_buffer()
        ser.write(b'sS92S2CpZ')
        time.sleep(0.5)
        print("  Command 0x2C sent")
        
        time.sleep(3)
        print("\nDone! Power cycle board to verify.")
    
    ser.close()

if __name__ == "__main__":
    main()
