"""Analyze Wireshark capture to find DC1613A Go Online command sequence"""
import asyncio

async def main():
    import pyshark
    
    cap = pyshark.FileCapture(r'C:\ITXR_Validation\part2.pcapng')
    
    print("="*60)
    print("Analyzing Go Online capture from LTPowerPlay")
    print("="*60)
    
    count = 0
    usb_data = []
    
    for pkt in cap:
        count += 1
        if count > 500:
            break
        try:
            # Look for USB data in all layers
            for layer in pkt.layers:
                # Check for USB bulk data
                if hasattr(layer, 'usb_capdata'):
                    data = layer.usb_capdata
                    usb_data.append((count, 'capdata', data))
                    print(f"Pkt {count}: capdata = {data}")
        except Exception as e:
            pass
    
    cap.close()
    
    print(f"\n{'='*60}")
    print(f"Total packets scanned: {count}")
    print(f"USB data packets found: {len(usb_data)}")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
