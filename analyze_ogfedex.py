import fitz
import sys

doc = fitz.open(r"C:/Users/user/Downloads/OGFEDEX.pdf")
page = doc[0]

# Get all text blocks with details
print("=== TEXT DICT (detailed) ===")
td = page.get_text("dict")
for block in td["blocks"]:
    if block["type"] == 0:  # text block
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if text:
                    bbox = span["bbox"]
                    origin = span["origin"]
                    font = span["font"]
                    size = span["size"]
                    flags = span["flags"]
                    print(f"  text='{text}' origin=({origin[0]:.1f},{origin[1]:.1f}) bbox=({bbox[0]:.1f},{bbox[1]:.1f},{bbox[2]:.1f},{bbox[3]:.1f}) font={font} size={size:.2f} flags={flags}")

# Also get the text transformation matrices
print("\n=== RAW TEXT (rawdict) - checking for transforms ===")
rd = page.get_text("rawdict")
for block in rd["blocks"]:
    if block["type"] == 0:
        for line in block["lines"]:
            wmode = line.get("wmode", 0)
            ldir = line.get("dir", (1,0))
            for span in line["spans"]:
                text = span["text"].strip()
                if text and ("CA" in text or "(CA" in text or "FROM" in text or "TO" == text):
                    bbox = span["bbox"]
                    origin = span["origin"]
                    font = span["font"]
                    size = span["size"]
                    flags = span["flags"]
                    print(f"  text='{text}' origin=({origin[0]:.1f},{origin[1]:.1f}) font={font} size={size:.2f} flags={flags} wmode={wmode} dir={ldir}")

doc.close()
