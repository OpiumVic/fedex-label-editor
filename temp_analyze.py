import fitz

doc = fitz.open(r"C:\Users\user\deepwork_claude\fedex-label-editor\OGFEDEX.pdf")
page = doc[0]

# Get the page contents as string
xref = page.xref
contents = page.get_contents()
print(f"Page xref: {xref}")
print(f"Number of content streams: {len(contents)}")

for idx, content_xref in enumerate(contents):
    stream = doc.xref_stream(content_xref).decode('latin-1')
    # Look for text matrix operations (Tm) - these control text stretching
    lines = stream.split('\n')
    for i, line in enumerate(lines):
        if 'Tm' in line or 'TJ' in line or 'Tj' in line:
            # Print surrounding context
            start = max(0, i-2)
            end = min(len(lines), i+1)
            for j in range(start, end):
                print(f"  stream[{idx}] line {j}: {lines[j]}")
            print()

doc.close()
