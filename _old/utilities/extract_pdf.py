import subprocess
import sys

# Install PyMuPDF if not available
try:
    import fitz
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'PyMuPDF', '-q'])
    import fitz

doc = fitz.open('c:/fpga_automation/ltc2937_datasheet.pdf')

# Search for register table and SEQ_UP_POSITION info
search_terms = ['SEQ_UP_POSITION', 'SEQ_DOWN_POSITION', 'POSITION', 'Register Map', 'EEPROM']
found_pages = set()

for page_num in range(len(doc)):
    page = doc[page_num]
    text = page.get_text()
    
    # Look for register addresses
    if '0x16' in text or '0x1C' in text or 'POSITION' in text.upper():
        if page_num not in found_pages:
            found_pages.add(page_num)
            print(f"\n{'='*60}")
            print(f"PAGE {page_num + 1}")
            print('='*60)
            print(text[:3000])  # Print first 3000 chars

doc.close()
