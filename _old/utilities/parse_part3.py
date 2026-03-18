"""Parse part3.pcapng to find word read commands"""
import pyshark
import asyncio

asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

cap = pyshark.FileCapture(r'C:\ITXR_Validation\part3.pcapng', include_raw=True, use_json=True)

print("Parsing part3.pcapng...")
print("="*70)

# Look for USB data packets
found_cmds = []
for i, pkt in enumerate(cap):
    try:
        if hasattr(pkt, 'usb') and hasattr(pkt, 'DATA_RAW'):
            raw = bytes.fromhex(pkt.DATA_RAW.value)
            if len(raw) > 0:
                try:
                    text = raw.decode('ascii', errors='ignore')
                    # Look for commands with 'Z' terminator or 'w' command
                    if 'Z' in text or text.startswith('w') or text.startswith('W'):
                        found_cmds.append((i, raw, text))
                except:
                    pass
    except:
        pass

cap.close()

print(f"Found {len(found_cmds)} potential commands\n")

# Show unique commands
unique_cmds = {}
for i, raw, text in found_cmds:
    clean = text.replace('\r', '').replace('\n', '').strip()
    if clean and len(clean) > 1:
        if clean not in unique_cmds:
            unique_cmds[clean] = 0
        unique_cmds[clean] += 1

print("Unique commands found:")
for cmd, count in sorted(unique_cmds.items(), key=lambda x: -x[1]):
    print(f"  [{count:3d}x] '{cmd}'")

# Look specifically for word-related commands
print("\n" + "="*70)
print("Looking for word read patterns (w, W, or multi-byte reads)...")

for i, raw, text in found_cmds[:100]:  # First 100
    clean = text.replace('\r', '').replace('\n', '').strip()
    # Look for 'w' commands or responses with 4+ hex chars
    if clean.startswith('w') or clean.startswith('W'):
        print(f"  Pkt {i}: '{clean}'")
    elif len(clean) == 4 and all(c in '0123456789ABCDEFabcdef' for c in clean):
        print(f"  Pkt {i}: response '{clean}' (possible word)")
