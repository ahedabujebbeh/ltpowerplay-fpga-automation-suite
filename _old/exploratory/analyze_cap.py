"""Read pcapng and find read patterns"""
import asyncio
asyncio.set_event_loop(asyncio.new_event_loop())
import pyshark

cap = pyshark.FileCapture(r'C:\ITXR_Validation\part2.pcapng')

print("Listing all unique data patterns...")
patterns = {}
count = 0
for pkt in cap:
    count += 1
    try:
        for layer in pkt.layers:
            if hasattr(layer, 'get_field_value'):
                # Try to get any data field
                for field_name in ['usb.capdata', 'data', 'usb_capdata']:
                    try:
                        data = layer.get_field_value(field_name)
                        if data:
                            text = bytes.fromhex(data.replace(':', '')).decode('ascii', errors='replace')
                            if text not in patterns:
                                patterns[text] = 0
                            patterns[text] += 1
                    except:
                        pass
    except:
        pass
    if count > 200:
        break

cap.close()

print(f"Processed {count} packets")
print(f"\nUnique patterns found ({len(patterns)}):")
for p, cnt in sorted(patterns.items(), key=lambda x: -x[1])[:50]:
    print(f"  {cnt}x: {p!r}")
