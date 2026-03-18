"""Examine capture for read format using pyshark"""
import pyshark

cap = pyshark.FileCapture(r'C:\ITXR_Validation\part2.pcapng', include_raw=True, use_json=True)

print("Looking for READ operations (r or R in data)...")
count = 0
for pkt in cap:
    try:
        if hasattr(pkt, 'data'):
            raw = bytes.fromhex(pkt.data.data.replace(':', ''))
            text = raw.decode('ascii', errors='replace')
            if 'R' in text or 'r' in text:
                count += 1
                print(f"Pkt: {text[:100]!r}")
                if count > 30:
                    break
    except:
        pass

cap.close()
print(f"\nFound {count} packets with read operations")
