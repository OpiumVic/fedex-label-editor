import fitz
import re
import os

# Found at Downloads
path = r"C:\Users\user\Downloads\OGFEDEX.pdf"
print(f"Using PDF at: {path}")
doc = fitz.open(path)

page = doc[0]
contents = page.get_contents()
print(f"\nContent streams: {len(contents)}")

for idx, content_xref in enumerate(contents):
    stream = doc.xref_stream(content_xref).decode('latin-1')
    # Find all Tm operations (text matrix)
    # Format: a b c d e f Tm
    tm_pattern = re.findall(r'([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+Tm', stream)
    if tm_pattern:
        print(f"\n--- Stream {idx} (xref {content_xref}) Tm operations ---")
        for tm in tm_pattern:
            a, b, c, d, e, f = [float(x) for x in tm]
            # a=horizontal scale, d=vertical scale, b,c=rotation/skew
            if a != d or b != 0 or c != 0:
                print(f"  NON-UNIFORM Tm: a={a} b={b} c={c} d={d} e={e} f={f}")
                if a != 0 and d != 0:
                    print(f"    -> hscale={a}, vscale={d}, ratio v/h={d/a:.3f}")
            else:
                print(f"  Tm: a={a} b={b} c={c} d={d} e={e} f={f}")
doc.close()
