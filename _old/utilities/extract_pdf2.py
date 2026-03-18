import subprocess
import sys

# Install PyMuPDF if not available
try:
    import fitz
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'PyMuPDF', '-q'])
    import fitz

doc = fitz.open('c:/fpga_automation/ltc2937_datasheet.pdf')

# Search for register table
for page_num in range(len(doc)):
    page = doc[page_num]
    text = page.get_text()
    
    # Look for REGISTER DESCRIPTION or command table
    if 'REGISTER DESCRIPTION' in text.upper() or 'COMMAND SUMMARY' in text.upper() or 'REGISTER TABLE' in text.upper():
        print(f"\n{'='*60}")
        print(f"PAGE {page_num + 1} - REGISTER INFO")
        print('='*60)
        print(text[:4000])

# Also search for STORE, RESTORE, EEPROM
for page_num in range(len(doc)):
    page = doc[page_num]
    text = page.get_text()
    
    if 'STORE' in text and 'EEPROM' in text:
        print(f"\n{'='*60}")
        print(f"PAGE {page_num + 1} - STORE/EEPROM")
        print('='*60)
        print(text[:4000])
        break

doc.close()
