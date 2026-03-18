"""
Search PowerUP's Java modules for STORE protocol information
"""
with open(r'C:\fpga_automation\modules.jimage', 'rb') as f:
    data = f.read()

import re

print("=== Searching for STORE/NVM patterns ===\n")

# Look for PMBus command references
patterns = [
    b'STORE_USER',
    b'STORE_DEFAUL',
    b'storeUser',
    b'StoreUser',
    b'writeNvm',
    b'burnNvm',
    b'saveToNvm',
    b'PMBUS_STORE',
    b'nvm_store',
    b'nvmStore',
]

for p in patterns:
    matches = list(re.finditer(p, data, re.IGNORECASE))
    if matches:
        print(f"Found {len(matches)} matches for {p.decode()}")
        for m in matches[:3]:
            start = max(0, m.start()-30)
            end = min(len(data), m.end()+30)
            context = data[start:end]
            # Try to make it readable
            readable = ''.join(chr(b) if 32 <= b < 127 else '.' for b in context)
            print(f"  ...{readable}...")
        print()

# Also search for hex patterns that might be command bytes
print("\n=== Looking for 0x15 byte patterns ===")
# Search for sequence 0x15 near text patterns
pmbus_idx = data.find(b'PMBus')
if pmbus_idx >= 0:
    # Look around PMBus mentions for byte 0x15
    for i in range(max(0, pmbus_idx-100), min(len(data), pmbus_idx+500)):
        if data[i] == 0x15:
            context = data[max(0,i-20):min(len(data),i+20)]
            readable = ''.join(chr(b) if 32 <= b < 127 else f'[{b:02X}]' for b in context)
            print(f"  0x15 found at offset {i}: {readable}")
            
# Search for "store" method signatures in class files
print("\n=== Looking for store method signatures ===")
# In Java class files, method names are stored as UTF-8 strings
store_refs = list(re.finditer(b'store[A-Za-z]*', data))
unique_stores = set()
for m in store_refs:
    unique_stores.add(m.group())
print(f"Unique store-related names: {[s.decode() for s in list(unique_stores)[:20]]}")

# Look for VishayChannel or similar
print("\n=== Looking for USB/I2C protocol classes ===")
protocol_patterns = [b'Channel', b'I2C', b'SMBus', b'PMBus', b'Write', b'sendCmd', b'sendCommand']
for p in protocol_patterns:
    matches = list(re.finditer(b'com/vishay.*' + p, data))
    if matches:
        for m in matches[:3]:
            end_idx = data.find(b'\x00', m.start())
            if end_idx > 0:
                classname = data[m.start():end_idx]
                try:
                    print(f"  {classname.decode()}")
                except:
                    pass

print("\nDone!")
