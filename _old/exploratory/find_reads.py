"""Examine capture for read format"""
from scapy.all import *

pkts = rdpcap(r'C:\ITXR_Validation\part2.pcapng')

print("Looking for READ operations...")
for i, p in enumerate(pkts):
    if hasattr(p, 'load'):
        data = bytes(p.load).decode('ascii', errors='replace')
        # Look for read operations (should have 'r' for restart or 'R' for read)
        if 'R' in data or 'r' in data:
            print(f"Pkt {i}: {data[:80]!r}")
