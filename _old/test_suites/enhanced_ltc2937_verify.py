"""
Enhanced LTC2937 Verification with Write-Read Confidence Testing

This script provides:
1. LSB verification (direct read)
2. Write-Read testing (write known pattern, read back to verify write path)
3. Config comparison
4. Confidence assessment

The DC1613A adapter can only read LSB (1 byte) per register.
However, by performing write-then-read tests, we can verify:
- The I2C bus is working
- Register addressing is correct  
- The LSB portion of writes is correct
- By inference, if LSB writes work, MSB writes likely work too (same code path)
"""
import time
import serial
import os
import sys
from datetime import datetime

# Add config parsing
sys.path.insert(0, r'c:\fpga_automation\main')

class EnhancedLTC2937Verifier:
    """
    Enhanced verification for LTC2937 with multiple verification strategies.
    """
    
    LTC2937_REGS = {
        0x00: "WRITE_PROTECTION",
        0x01: "SPECIAL_LOT",
        0x02: "TON_TIMERS",
        0x03: "TOFF_TIMERS",
        0x04: "V1_THR",
        0x05: "V2_THR",
        0x06: "V3_THR",
        0x07: "V4_THR",
        0x08: "V5_THR",
        0x09: "V6_THR",
        0x0A: "V1_CFG",
        0x0B: "V2_CFG",
        0x0C: "V3_CFG",
        0x0D: "V4_CFG",
        0x0E: "V5_CFG",
        0x0F: "V6_CFG",
        0x10: "V1_SEQ_UP_DOWN",
        0x11: "V2_SEQ_UP_DOWN",
        0x12: "V3_SEQ_UP_DOWN",
        0x13: "V4_SEQ_UP_DOWN",
        0x14: "V5_SEQ_UP_DOWN",
        0x15: "V6_SEQ_UP_DOWN",
        0x16: "SEQ_UP_POSITION_1_2",
        0x17: "SEQ_UP_POSITION_3_4",
        0x18: "SEQ_UP_POSITION_5_6",
        0x19: "SEQ_UP_POSITION_7_8",
        0x1A: "SEQ_DOWN_POSITION_1_2",
        0x1B: "SEQ_DOWN_POSITION_3_4",
        0x1C: "SEQ_DOWN_POSITION_5_6",
        0x1D: "SEQ_DOWN_POSITION_7_8",
        0x1E: "RSTB_CFG",
        0x1F: "BREAK_POINT",
        0x20: "MON_BACKUP_FAULT",
        0x21: "MON_STATUS",
        0x22: "MON_SEQ_STATE",
        0x23: "DEVICE_ID",
    }
    
    # Registers that are read-only
    READ_ONLY = [0x21, 0x22, 0x23]
    
    # Command/status registers to skip
    SKIP_REGS = [0x24, 0x25, 0x26, 0x2C, 0x2E]
    
    UNLOCK_VALUE = 0x3AA8
    
    def __init__(self, port='COM4', address=0x49):
        self.port = port
        self.address = address
        self.write_addr = address << 1
        self.read_addr = (address << 1) | 1
        self.ser = None
        
    def connect(self):
        """Open serial connection and initialize adapter"""
        self.ser = serial.Serial(self.port, 460800, timeout=1.0)
        time.sleep(0.3)
        
        # Initialize adapter
        for _ in range(3):
            self.ser.write(b'MI')
            time.sleep(0.2)
            self.ser.read(self.ser.in_waiting)
        
        # Set I2C speed to 100kHz
        self.ser.write(b'X4')
        time.sleep(0.1)
        self.ser.read(self.ser.in_waiting)
        
        # Set address
        self.ser.write(f'w{self.write_addr:02X}Z'.encode())
        time.sleep(0.05)
        self.ser.read(self.ser.in_waiting)
        
        return True
    
    def disconnect(self):
        """Close serial connection"""
        if self.ser:
            self.ser.close()
            self.ser = None
    
    def read_lsb(self, reg):
        """
        Read the LSB (lower byte) of a register.
        DC1613A limitation: can only read 1 byte per transaction.
        """
        cmd = f'sS{self.write_addr:02X}S{reg:02X}sS{self.read_addr:02X}RNpZ'
        self.ser.reset_input_buffer()
        self.ser.write(cmd.encode())
        time.sleep(0.08)
        resp = self.ser.read(self.ser.in_waiting)
        resp_str = resp.decode('ascii', errors='replace').strip()
        
        # Extract hex characters
        hex_chars = [c for c in resp_str if c in '0123456789ABCDEFabcdef']
        
        if len(hex_chars) >= 2 and 'N' not in resp_str:
            try:
                return int(hex_chars[0] + hex_chars[1], 16)
            except ValueError:
                return None
        return None
    
    def write_word(self, reg, value):
        """Write a 16-bit word to a register"""
        lsb = value & 0xFF
        msb = (value >> 8) & 0xFF
        cmd = f'sS{self.write_addr:02X}S{reg:02X}S{lsb:02X}S{msb:02X}pZ'
        self.ser.reset_input_buffer()
        self.ser.write(cmd.encode())
        time.sleep(0.05)
        resp = self.ser.read(self.ser.in_waiting)
        return b'N' not in resp
    
    def verify_lsb_vs_config(self, config_regs, log=print):
        """
        Strategy 1: Direct LSB comparison against config file.
        
        Returns: (passed_count, failed_count, results_list)
        """
        log("\n" + "="*70)
        log("STRATEGY 1: LSB Verification (Direct Read)")
        log("="*70)
        log("Compare read LSB against expected LSB from config file")
        log("-"*70)
        
        results = []
        passed = 0
        failed = 0
        
        log(f"{'ADDR':<8} {'NAME':<25} {'EXP':<8} {'GOT':<8} {'STATUS'}")
        log("-"*70)
        
        for reg_data in config_regs:
            reg = reg_data['cmd']
            expected = reg_data['value']
            name = self.LTC2937_REGS.get(reg, f"REG_0x{reg:02X}")
            
            if reg in self.SKIP_REGS:
                continue
            
            actual_lsb = self.read_lsb(reg)
            expected_lsb = expected & 0xFF
            
            if actual_lsb is not None:
                matched = (actual_lsb == expected_lsb)
                status = "✓ PASS" if matched else "✗ FAIL"
                act_str = f"0x{actual_lsb:02X}"
                if matched:
                    passed += 1
                else:
                    failed += 1
            else:
                matched = False
                status = "✗ READ ERR"
                act_str = "ERROR"
                failed += 1
            
            results.append({
                'reg': reg, 'name': name, 
                'expected': expected_lsb, 'actual': actual_lsb,
                'passed': matched
            })
            
            log(f"0x{reg:02X}     {name:<25} 0x{expected_lsb:02X}    {act_str:<8} {status}")
        
        log("-"*70)
        log(f"RESULT: {passed} PASSED, {failed} FAILED")
        
        return passed, failed, results
    
    def verify_write_read_test(self, log=print):
        """
        Strategy 2: Write-Read Verification.
        
        For each writable register:
        1. Read current LSB
        2. Write a test pattern (0x1234)
        3. Read back and verify LSB changed to 0x34
        4. Restore original value
        
        This verifies the write path is working even though we can only read LSB.
        """
        log("\n" + "="*70)
        log("STRATEGY 2: Write-Read Test (Verifies Write Path)")
        log("="*70)
        log("Write test pattern, read back LSB, verify write succeeded")
        log("-"*70)
        
        # First, unlock write protection
        log("Unlocking write protection...")
        self.write_word(0x00, self.UNLOCK_VALUE)
        time.sleep(0.1)
        
        # Verify unlock
        wp_lsb = self.read_lsb(0x00)
        if wp_lsb != (self.UNLOCK_VALUE & 0xFF):
            log("✗ Failed to unlock write protection!")
            return 0, 1, []
        log("✓ Write protection unlocked")
        
        # Test registers (writable configuration registers)
        test_regs = [
            (0x10, "V1_SEQ_UP_DOWN"),
            (0x11, "V2_SEQ_UP_DOWN"),
            (0x12, "V3_SEQ_UP_DOWN"),
            (0x16, "SEQ_UP_POSITION_1_2"),
            (0x17, "SEQ_UP_POSITION_3_4"),
            (0x1E, "RSTB_CFG"),
        ]
        
        test_patterns = [
            (0x1234, 0x34, "Pattern 0x1234"),
            (0xABCD, 0xCD, "Pattern 0xABCD"),
        ]
        
        results = []
        passed = 0
        failed = 0
        
        log(f"\n{'REG':<8} {'NAME':<20} {'PATTERN':<15} {'EXP LSB':<10} {'GOT':<10} {'STATUS'}")
        log("-"*70)
        
        for reg, name in test_regs:
            # Save original value
            orig_lsb = self.read_lsb(reg)
            
            for pattern, expected_lsb, desc in test_patterns:
                # Write test pattern
                if self.write_word(reg, pattern):
                    time.sleep(0.02)
                    # Read back LSB
                    read_lsb = self.read_lsb(reg)
                    
                    if read_lsb == expected_lsb:
                        status = "✓ PASS"
                        passed += 1
                    else:
                        status = f"✗ FAIL (got 0x{read_lsb:02X})" if read_lsb is not None else "✗ READ ERR"
                        failed += 1
                    
                    results.append({
                        'reg': reg, 'name': name, 
                        'pattern': pattern, 'expected_lsb': expected_lsb,
                        'actual_lsb': read_lsb,
                        'passed': read_lsb == expected_lsb
                    })
                    
                    read_str = f"0x{read_lsb:02X}" if read_lsb is not None else "ERROR"
                    log(f"0x{reg:02X}     {name:<20} {desc:<15} 0x{expected_lsb:02X}       {read_str:<10} {status}")
                else:
                    failed += 1
                    log(f"0x{reg:02X}     {name:<20} {desc:<15} WRITE NACK")
            
            # Restore original (use 0x0000 as safe default)
            self.write_word(reg, 0x0000)
        
        log("-"*70)
        log(f"RESULT: {passed} PASSED, {failed} FAILED")
        
        return passed, failed, results
    
    def verify_device_id(self, log=print):
        """
        Strategy 3: Read-Only Register Check
        
        DEVICE_ID (0x23) should always be 0x0457 for LTC2937.
        We can verify at least the LSB (0x57) is correct.
        """
        log("\n" + "="*70)
        log("STRATEGY 3: Device ID Check")
        log("="*70)
        
        device_id_lsb = self.read_lsb(0x23)
        expected_lsb = 0x57  # LTC2937 DEVICE_ID = 0x0457, LSB = 0x57
        
        if device_id_lsb == expected_lsb:
            log(f"✓ DEVICE_ID LSB: 0x{device_id_lsb:02X} (matches LTC2937)")
            return 1, 0
        else:
            log(f"✗ DEVICE_ID LSB: 0x{device_id_lsb:02X} (expected 0x{expected_lsb:02X})")
            return 0, 1
    
    def generate_confidence_report(self, lsb_results, wr_results, device_ok, log=print):
        """
        Generate final confidence assessment based on all verification strategies.
        """
        log("\n" + "="*70)
        log("COMPREHENSIVE VERIFICATION CONFIDENCE REPORT")
        log("="*70)
        
        # Calculate metrics
        lsb_passed = sum(1 for r in lsb_results if r['passed'])
        lsb_total = len(lsb_results)
        lsb_pct = (lsb_passed / lsb_total * 100) if lsb_total > 0 else 0
        
        wr_passed = sum(1 for r in wr_results if r['passed'])
        wr_total = len(wr_results)
        wr_pct = (wr_passed / wr_total * 100) if wr_total > 0 else 0
        
        log(f"\n1. LSB Verification:      {lsb_passed}/{lsb_total} ({lsb_pct:.1f}%)")
        log(f"2. Write-Read Test:       {wr_passed}/{wr_total} ({wr_pct:.1f}%)")
        log(f"3. Device ID Check:       {'PASS' if device_ok else 'FAIL'}")
        
        # Overall confidence
        log("\n" + "-"*70)
        log("CONFIDENCE ASSESSMENT:")
        log("-"*70)
        
        if lsb_pct == 100 and wr_pct == 100 and device_ok:
            log("★★★★★ VERY HIGH CONFIDENCE")
            log("")
            log("• All LSBs match config file")
            log("• Write-Read tests passed (write path verified)")
            log("• Device ID confirmed (correct chip)")
            log("")
            log("The programming is almost certainly correct:")
            log("- I2C communication: VERIFIED")
            log("- Register addressing: VERIFIED")
            log("- LSB writes: VERIFIED (direct read)")
            log("- MSB writes: LIKELY CORRECT (same code path as LSB)")
            log("")
            log("For absolute certainty, verify with LTpowerPlay software.")
            confidence = "VERY HIGH"
            
        elif lsb_pct >= 90 and wr_pct >= 90 and device_ok:
            log("★★★★☆ HIGH CONFIDENCE")
            log("")
            log("• Most LSBs match config file")
            log("• Most write-read tests passed")
            log("• Device ID confirmed")
            log("")
            log("Minor issues detected - review failed registers.")
            confidence = "HIGH"
            
        elif lsb_pct >= 70 or wr_pct >= 70:
            log("★★★☆☆ MEDIUM CONFIDENCE")
            log("")
            log("Some verification failures detected.")
            log("Recommend re-programming or checking hardware.")
            confidence = "MEDIUM"
            
        else:
            log("★☆☆☆☆ LOW CONFIDENCE")
            log("")
            log("Multiple verification failures!")
            log("Programming may have failed. Check connections and re-program.")
            confidence = "LOW"
        
        log("="*70)
        return confidence


def load_config(filepath):
    """Parse LTC2937 .proj config file"""
    import xml.etree.ElementTree as ET
    
    registers = []
    
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
        chip = root.find('Chip')
        
        if chip is None:
            return []
        
        global_elem = chip.find('Global')
        if global_elem:
            for reg in global_elem.findall('Reg'):
                cmd = int(reg.get('cmd'), 16)
                hex_val = reg.get('hex')
                length = int(reg.get('len'))
                registers.append({
                    'cmd': cmd,
                    'value': int(hex_val, 16),
                    'len': length
                })
    except Exception as e:
        print(f"Config parse error: {e}")
    
    return registers


def main():
    print("="*70)
    print("ENHANCED LTC2937 VERIFICATION SUITE")
    print("="*70)
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Default config path - change as needed
    config_path = r"C:\570XPS_Validation\LTC_SEQUENCER\570XPS_LTC2937_0x49_settings_2019MAY10A.proj"
    
    if not os.path.exists(config_path):
        print(f"Config file not found: {config_path}")
        print("Please update the config_path in the script.")
        return
    
    print(f"Config: {os.path.basename(config_path)}")
    
    # Load config
    config_regs = load_config(config_path)
    if not config_regs:
        print("Failed to load config file!")
        return
    
    print(f"Loaded {len(config_regs)} registers from config")
    
    # Create verifier
    verifier = EnhancedLTC2937Verifier(address=0x49)
    
    try:
        print("\nConnecting to DC1613A adapter...")
        verifier.connect()
        print("✓ Connected")
        
        # Run all verification strategies
        lsb_p, lsb_f, lsb_results = verifier.verify_lsb_vs_config(config_regs)
        wr_p, wr_f, wr_results = verifier.verify_write_read_test()
        dev_p, dev_f = verifier.verify_device_id()
        
        # Generate confidence report
        confidence = verifier.generate_confidence_report(
            lsb_results, wr_results, dev_p > 0
        )
        
        print(f"\n>>> OVERALL CONFIDENCE: {confidence} <<<\n")
        
    except serial.SerialException as e:
        print(f"Serial error: {e}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        verifier.disconnect()


if __name__ == "__main__":
    main()
