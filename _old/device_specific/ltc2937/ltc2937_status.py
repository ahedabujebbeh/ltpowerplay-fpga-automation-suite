"""LTC2937 Quick Status Check"""
import time
import ftd2xx as ftd

class DC1613A:
    def __init__(self, addr=0x49):
        self.addr = addr
        self.wa = addr << 1
        self.ra = (addr << 1) | 1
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
        c = f'w{reg:02X}Z'
        r = self._cmd(c)
        if len(r) == 4:
            lsb = int(r[0:2], 16)
            msb = int(r[2:4], 16)
            return (msb << 8) | lsb
        return None

dev = DC1613A(0x49)
dev.open()

print('LTC2937 Status After Power Cycle')
print('='*50)

dev_id = dev.read_word(0x23)
print(f'Device ID (0x23):     0x{dev_id:04X}' if dev_id else 'Device ID: ERROR')

wp = dev.read_word(0x00)
if wp:
    status = "UNLOCKED" if wp == 0x3AA8 else "LOCKED"
    print(f'Write Prot (0x00):    0x{wp:04X}  {status}')

seq = dev.read_word(0x22)
if seq:
    state = (seq >> 8) & 0x0F
    states = {0:'IDLE', 1:'SEQ_UP', 2:'SEQ_UP_TIMEOUT', 3:'SEQ_UP_DONE', 
              4:'RUNNING', 5:'SEQ_DOWN', 6:'SEQ_DOWN_TIMEOUT', 7:'SEQ_DOWN_DONE', 8:'FAULT'}
    print(f'Seq State (0x22):     0x{seq:04X}  State={states.get(state, state)}')

v1 = dev.read_word(0x04)
print(f'V1_THR (0x04):        0x{v1:04X}' if v1 else 'V1_THR: ERROR')

ton = dev.read_word(0x02)
print(f'TON_TIMERS (0x02):    0x{ton:04X}' if ton else 'TON: ERROR')

dev.close()
print('='*50)
