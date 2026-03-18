import subprocess
import sys

# Install PyMuPDF if not available
try:
    import fitz
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'PyMuPDF', '-q'])
    import fitz

doc = fitz.open('c:/fpga_automation/ltc2937_datasheet.pdf')

# Search for SEQ_UP_POSITION register details (pages 24-25)
for page_num in range(22, 28):  # Pages around 24-25
    page = doc[page_num]
    text = page.get_text()
    print(f"\n{'='*60}")
    print(f"PAGE {page_num + 1}")
    print('='*60)
    print(text)

doc.close()
