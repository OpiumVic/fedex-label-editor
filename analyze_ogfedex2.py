import fitz
import json

doc = fitz.open(r"C:/Users/user/Downloads/OGFEDEX.pdf")
page = doc[0]

# rawdict - checking for transforms
print("=== RAW TEXT (rawdict) - checking for transforms ===")
rd = page.get_text("rawdict")
for block in rd["blocks"]:
    if block["type"] == 0:
        for line in block["lines"]:
            wmode = line.get("wmode", 0)
            ldir = line.get("dir", (1,0))
            for span in line["spans"]:
                # rawdict spans have "chars" instead of "text"
                if "text" in span:
                    text = span["text"].strip()
                elif "chars" in span:
                    text = "".join(c["c"] for c in span["chars"]).strip()
                else:
                    continue
                if text and ("CA" in text or "(CA" in text or "FROM" in text or "TO" == text.strip()):
                    bbox = span["bbox"]
                    origin = span["origin"]
                    font = span["font"]
                    size = span["size"]
                    flags = span["flags"]
                    print(f"  text='{text}' origin=({origin[0]:.1f},{origin[1]:.1f}) font={font} size={size:.2f} flags={flags} wmode={wmode} dir={ldir}")

# Also check for rotated text (vertical barcode labels, etc.)
print("\n=== ALL LINES WITH NON-STANDARD DIRECTION ===")
for block in rd["blocks"]:
    if block["type"] == 0:
        for line in block["lines"]:
            ldir = line.get("dir", (1,0))
            if ldir != (1, 0) and ldir != [1, 0]:
                wmode = line.get("wmode", 0)
                for span in line["spans"]:
                    if "chars" in span:
                        text = "".join(c["c"] for c in span["chars"]).strip()
                    elif "text" in span:
                        text = span["text"].strip()
                    else:
                        continue
                    if text:
                        bbox = span["bbox"]
                        origin = span["origin"]
                        print(f"  text='{text}' origin=({origin[0]:.1f},{origin[1]:.1f}) bbox=({bbox[0]:.1f},{bbox[1]:.1f},{bbox[2]:.1f},{bbox[3]:.1f}) dir={ldir} wmode={wmode}")

doc.close()
