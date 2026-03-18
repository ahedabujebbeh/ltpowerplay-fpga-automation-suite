"""
USB CAPTURE INSTRUCTIONS FOR VISHAY POWERUP STORE COMMAND
=========================================================

STEP 1: Find the USB device in Wireshark
-----------------------------------------
1. Open Wireshark
2. You should see USBPcap interfaces listed (e.g., "USBPcap1", "USBPcap2", etc.)
3. Start capturing on the interface where your Vishay Com Bridge is connected
   (You may need to try each one)

STEP 2: Filter the traffic
--------------------------
In the Wireshark filter bar, use:
   usb.idVendor == 0x205f && usb.idProduct == 0x0001

Or to see all USB traffic on that bus:
   usb.device_address == X   (replace X with your device address)

STEP 3: Capture the STORE operation
-----------------------------------
1. Open PowerUP application
2. Connect to your SiC450 device
3. In Wireshark, click "Clear" to remove old packets (or note the packet number)
4. In PowerUP: Change VOUT_COMMAND to a test value (e.g., 1.0V)
5. In PowerUP: Click "Store" button
6. In Wireshark: Stop capture or mark the packets

STEP 4: Analyze the packets
---------------------------
Look for BULK OUT packets (these are commands sent TO the device)
The packets should show the raw USB data being sent.

We're looking for:
- The packet format when STORE is clicked
- Any special command bytes (not just 0x10)
- Any unlock/password sequence sent before STORE
- Timing between packets

STEP 5: Export the capture
--------------------------
Save the capture as a .pcapng file so we can analyze it.

"""

# Quick script to check if device is back online
import usb.core
import usb.backend.libusb1

LIBUSB_PATH = r"C:\Users\aabujebbeh\.vishay\vs\vusb\libusb-1.0.dll"
backend = usb.backend.libusb1.get_backend(find_library=lambda x: LIBUSB_PATH)
dev = usb.core.find(idVendor=0x205F, idProduct=0x0001, backend=backend)

if dev:
    print("Vishay Com Bridge FOUND!")
    print(f"  Bus: {dev.bus}, Address: {dev.address}")
    print(f"\nUse this in Wireshark filter:")
    print(f"  usb.device_address == {dev.address}")
else:
    print("Device not found - please replug the USB cable")
