"""
LTC2937 Full Programming Sequence
1. Load "sequencer_off" to disable sequencer
2. Store to EEPROM (should work when sequencer is off)
3. Load actual settings
4. Store to EEPROM again
"""
import time
import ftd2xx as ftd
import xml.etree.ElementTree as ET

# Config files
OFF_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\Sequencer_off\AXUS_LTC2937_0x49_sequencer_off_oct27.proj"
ON_FILE = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"

class DC1613A:
    def __init__(self, addr=0x49):
        self.addr = addr
        self.wa = addr << 1
        self.h = None
        
    def open(self):
        self.h = ftd.open(0)
        self.h.resetDevice()
        time.sleep(0.3)
        self.h.setBaudRate(460800)
        self.h.setDataCharacteristics(8, 0, 0)
        self.h.setTimeouts(500, 500)
        self.h.purge(3)
        self._cmd('L012C14Z')
        self._cmd(f'a{self.addr:02X}b00Z')
        self._cmd('B0000Z')
        return True
        
    def close(self):
        if self.h: self.h.close()
            
    def _cmd(self, c, wait=0.15):
        self.h.write(c.encode())
        time.sleep(wait)
        rx = self.h.getQueueStatus()
        r = self.h.read(rx) if rx else b''
        self.h.purge(3)
        return r.decode('ascii', errors='replace').strip()
    
    def read_word(self, reg):
        r = self._cmd(f'w{reg:02X}Z', wait=0.1)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None
    
    def write_word(self, reg, data):
        lsb = data & 0xFF
        msb = (data >> 8) & 0xFF
        return self._cmd(f'sS{self.wa:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ')
    
    def send_byte(self, cmd):
        return self._cmd(f'sS{self.wa:02X}S{cmd:02X}pZ', wait=0.5)
    
    def get_status(self):
        status = self.read_word(0x1D)
        return {
            'raw': status,
            'device_ready': (status >> 15) & 1,
            'eebusy': (status >> 14) & 1,
            'alertb': (status >> 13) & 1,
            'seq_state': (status >> 12) & 1
        }
    
    def wait_eeprom_ready(self, timeout=30):
        """Wait for EEBUSY to clear"""
        for i in range(timeout * 2):
            status = self.get_status()
            if status['eebusy'] == 0:
                return True
            time.sleep(0.5)
        return False

def load_config(filename):
    """Load register values from .proj file"""
    tree = ET.parse(filename)
    root = tree.getroot()
    regs = {}
    for chip in root.findall('.//Chip'):
        for reg in chip.findall('.//Reg'):
            cmd = int(reg.get('cmd'), 16)
            val = int(reg.get('hex'), 16)
            regs[cmd] = val
    return regs

def program_registers(dev, regs, name=""):
    """Program all registers from config"""
    print(f"\n  Programming {name}...")
    
    # Unlock write protection first
    dev.write_word(0x00, 0x3AA8)
    time.sleep(0.1)
    
    # Write all registers except 0x00 (write protection)
    for reg in sorted(regs.keys()):
        if reg == 0x00:
            continue
        val = regs[reg]
        dev.write_word(reg, val)
        time.sleep(0.05)
    
    print(f"  Programmed {len(regs)} registers")

def store_to_eeprom(dev):
    """Store current RAM to EEPROM"""
    print("\n  Issuing STORE_USER command (0x25)...")
    dev.send_byte(0x25)
    
    print("  Waiting for EEPROM write to complete...")
    if dev.wait_eeprom_ready(timeout=30):
        print("  EEPROM write complete!")
        return True
    else:
        print("  WARNING: EEPROM still busy after timeout")
        return False

def main():
    print("="*60)
    print("LTC2937 Full Programming Sequence")
    print("="*60)
    
    dev = DC1613A(0x49)
    dev.open()
    
    # Initial status
    print("\n[1] Initial Status:")
    status = dev.get_status()
    print(f"    STATUS = 0x{status['raw']:04X}")
    print(f"    DEVICE_READY={status['device_ready']} EEBUSY={status['eebusy']} SEQ_STATE={status['seq_state']}")
    
    # Load config files
    print("\n[2] Loading config files...")
    off_regs = load_config(OFF_FILE)
    print(f"    Sequencer OFF: {len(off_regs)} registers")
    on_regs = load_config(ON_FILE)
    print(f"    Sequencer ON:  {len(on_regs)} registers")
    
    # Step 1: Program "OFF" config to disable sequencer
    print("\n" + "="*60)
    print("[3] STEP 1: Program SEQUENCER OFF config")
    print("="*60)
    program_registers(dev, off_regs, "Sequencer OFF")
    
    # Check status after programming off
    time.sleep(0.5)
    status = dev.get_status()
    print(f"\n    Status after OFF: EEBUSY={status['eebusy']} SEQ_STATE={status['seq_state']}")
    
    # Step 2: Store OFF config to EEPROM
    print("\n" + "="*60)
    print("[4] STEP 2: Store OFF config to EEPROM")
    print("="*60)
    store_to_eeprom(dev)
    
    # Step 3: Program actual settings
    print("\n" + "="*60)
    print("[5] STEP 3: Program ACTUAL settings")
    print("="*60)
    program_registers(dev, on_regs, "Actual Settings")
    
    # Check status
    time.sleep(0.5)
    status = dev.get_status()
    print(f"\n    Status after ON: EEBUSY={status['eebusy']} SEQ_STATE={status['seq_state']}")
    
    # Step 4: Store actual settings to EEPROM
    print("\n" + "="*60)
    print("[6] STEP 4: Store ACTUAL settings to EEPROM")
    print("="*60)
    store_to_eeprom(dev)
    
    # Final verification
    print("\n" + "="*60)
    print("[7] Final Verification")
    print("="*60)
    status = dev.get_status()
    print(f"    STATUS = 0x{status['raw']:04X}")
    print(f"    DEVICE_READY={status['device_ready']} EEBUSY={status['eebusy']} SEQ_STATE={status['seq_state']}")
    
    # Read a few key registers
    print("\n    Sample registers:")
    for reg in [0x04, 0x05, 0x22, 0x23]:
        val = dev.read_word(reg)
        expected = on_regs.get(reg, 0)
        match = "OK" if (val & 0x0FFF) == (expected & 0x0FFF) else "MISMATCH"
        print(f"      0x{reg:02X}: read=0x{val:04X} expected=0x{expected:04X} [{match}]")
    
    dev.close()
    
    print("\n" + "="*60)
    print("DONE! Now POWER CYCLE the board and verify settings persist.")
    print("="*60)

if __name__ == "__main__":
    main()
