"""Parse pcap to find read operations"""
import dpkt

# pcapng needs special handling - let's convert or read differently
# Try pyshark with fix for event loop

import asyncio
asyncio.set_event_loop(asyncio.new_event_loop())

import pyshark

cap = pyshark.FileCapture(r'C:\ITXR_Validation\part2.pcapng', include_raw=True, use_json=True)

print("Looking for operations with rSAB (read from 0x55)...")
count = 0
for pkt in cap:
    try:
        if hasattr(pkt, 'data'):
            raw = bytes.fromhex(pkt.data.data.replace(':', ''))
            text = raw.decode('ascii', errors='replace')
            # Looking for read operations to address 0x55 (read addr = 0xAB)
            if 'rSAB' in text or 'RSAB' in text or ('AB' in text and ('r' in text or 'R' in text)):
                count += 1
                print(f"Pkt: {text!r}")
                if count > 25:
                    break
    except Exception as e:
        pass

cap.close()
print(f"\nFound {count} packets")
