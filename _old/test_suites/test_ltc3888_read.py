"""
Test script to diagnose LTC3888 read issues with DC1613A adapter.
Run this AFTER closing the GUI (to free COM4).
"""
import serial
import time

def main():
    # Open via COM port
    ser = serial.Serial('COM4', 460800, timeout=1.0)
    time.sleep(0.3)

    def cmd(c, wait=0.1):
        ser.reset_input_buffer()
        ser.write(c.encode())
        time.sleep(wait)
        rx = ser.in_waiting
        r = ser.read(rx) if rx else b''
        return r.decode('ascii', errors='replace').strip()

    # Initialize
    for _ in range(3):
        cmd('MI', 0.1)

    print('Init:', cmd('L012C14Z'))
    print('Addr:', cmd('a55b00Z'))  
    print('Speed:', cmd('B0000Z'))
    print('Speed X4:', cmd('X4'))

    # LTC3888 at 0x55
    wa = 0xAA  # 0x55 << 1
    ra = 0xAB  # 0x55 << 1 | 1

    # Set target address
    cmd(f'w{wa:02X}Z')

    print()
    print('=== Testing read methods for 0x21 (VOUT_COMMAND) ===')

    # Method 1: Using 'w' shortcut
    print('Method 1 (w shortcut):', cmd('w21Z', 0.15))

    # Method 2: SMBus with R (ACK) and N (NACK)  
    c2 = f'sS{wa:02X}S21sS{ra:02X}RNpZ'
    print(f'Method 2 (RN): [{cmd(c2, 0.15)}]')

    # Method 3: SMBus with Q
    c3 = f'sS{wa:02X}S21sS{ra:02X}QZ'
    print(f'Method 3 (Q): [{cmd(c3, 0.15)}]')

    # Method 4: Block read with 'r' command
    print('Method 4 (r block):', cmd('r2102Z', 0.15))

    print()
    print('=== Testing known registers with w command ===')
    for reg in [0x00, 0x10, 0x21, 0x33, 0x45, 0xB8]:
        r = cmd(f'w{reg:02X}Z', 0.15)
        print(f'  0x{reg:02X}: [{r}] len={len(r)}')

    print()
    print('=== Testing with SMBus RN method ===')
    for reg in [0x00, 0x10, 0x21, 0x33, 0x45, 0xB8]:
        c = f'sS{wa:02X}S{reg:02X}sS{ra:02X}RNpZ'
        r = cmd(c, 0.15)
        print(f'  0x{reg:02X}: [{r}] len={len(r)}')

    ser.close()
    print('\nDone')

if __name__ == '__main__':
    main()
