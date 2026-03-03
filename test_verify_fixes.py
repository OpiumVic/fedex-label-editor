import sys, importlib
sys.path.insert(0, r"C:\Users\user\deepwork_claude\fedex-label-editor")

# Force fresh imports
for mod in ['barcode_generator', 'pdf_processor']:
    if mod in sys.modules:
        del sys.modules[mod]

from pdf_processor import generate_label
import fitz

test_data = {
    "from_name": "TristanPoupard",
    "from_street": "424 Brunmar Cres",
    "from_city": "Belle River",
    "from_province": "ON",
    "from_postal": "N8L 0Y2",
    "from_phone": "(226) 280-5300",
    "from_country": "CA",
    "to_name_line1": "SBE Canada Ltd",
    "to_name_line2": "SBE Canada Ltd",
    "to_street": "2300 Hogan Dr",
    "to_city": "Mississauga",
    "to_province": "ON",
    "to_postal": "L5N 0C8",
    "to_phone": "(818) 235-0792",
    "to_phone_ext": "240",
    "to_country": "CA",
    "rma": "CAS-30292374-Q0P8W5-RMA",
    "trk": "792184108959",
    "routing_postal": "L5N 0C8",
    "bottom_barcode_data": "9632013650204610528200792184108959",
    "bottom_barcode_text": "9632 0136 5 (079) 418 4108 959",
    "weight": "0.99KG",
    "meter_number": "204610528",
}

template = r"C:\Users\user\Downloads\OGFEDEX.pdf"
output = r"C:\Users\user\deepwork_claude\fedex-label-editor\output\test_output13_fixes.pdf"

result = generate_label(template, test_data, output)
print(f"Generated: {result}")

# Verify
doc = fitz.open(output)
page = doc[0]
td = page.get_text("dict")

# Check country code text
print("\n=== Country code text (x>280, y=125-155) ===")
for block in td["blocks"]:
    if block["type"] == 0:
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"]
                bbox = span["bbox"]
                if bbox[0] > 280 and 125 < bbox[1] < 155:
                    print(f"  '{text}' bbox=({bbox[0]:.1f},{bbox[1]:.1f},{bbox[2]:.1f},{bbox[3]:.1f})")

# Check top barcode image position
print("\n=== Image positions ===")
for block in td["blocks"]:
    if block["type"] == 1:
        bbox = block["bbox"]
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        if 180 < bbox[1] < 260:
            print(f"  TOP BARCODE: ({bbox[0]:.1f}, {bbox[1]:.1f}, {bbox[2]:.1f}, {bbox[3]:.1f}) w={w:.1f} h={h:.1f}")

doc.close()
