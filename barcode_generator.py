"""
Barcode generator for FedEx shipping labels.
Uses python-barcode library for local generation (no external API dependency).

Original template measurements:
  Top barcode: 209pt x 66pt on page (xref=23, 209x66px)
  Bottom barcode: 237.6pt x 72pt on page (61 vector paths)
"""

import io
import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageOps


def _generate_code128_png(data: str, target_width_px: int, target_height_px: int,
                          module_width: float = 0.33, quiet_zone: float = 1.0) -> bytes:
    """
    Generate a Code 128 barcode PNG locally using python-barcode.

    Args:
        data: The string data to encode.
        target_width_px: Target width in pixels for the output image.
        target_height_px: Target height in pixels for the output image.
        module_width: Width of the narrowest bar in mm.
        quiet_zone: Quiet zone width in mm.

    Returns:
        PNG image bytes (trimmed, no text, fitted to target dimensions).
    """
    Code128 = barcode.get_barcode_class("code128")
    writer = ImageWriter()

    bc = Code128(data, writer=writer)

    # Render to buffer with no text, tight quiet zone
    buf = io.BytesIO()
    bc.write(buf, options={
        "module_width": module_width,
        "module_height": target_height_px * 0.085,
        "quiet_zone": quiet_zone,
        "write_text": False,
        "font_size": 0,
        "text_distance": 0,
        "dpi": 300,
    })
    buf.seek(0)

    # Open and convert to grayscale (matches original DeviceGray images)
    img = Image.open(buf).convert("L")

    # Crop whitespace: find bounding box of non-white content
    inverted = ImageOps.invert(img)
    bbox = inverted.getbbox()
    if bbox:
        img = img.crop(bbox)

    # Resize to exact target dimensions (NEAREST preserves crisp bar edges)
    img = img.resize((target_width_px, target_height_px), Image.NEAREST)

    # Save to PNG bytes
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def generate_top_barcode(tracking_data: str) -> bytes:
    """
    Generate the top/main shipping barcode.
    Target on page: 209pt x 66pt.
    Original was 209x66px at 72DPI (1px = 1pt), so we match that.
    """
    return _generate_code128_png(
        data=tracking_data,
        target_width_px=209,
        target_height_px=66,
        module_width=0.20,
        quiet_zone=0.3
    )


def generate_bottom_barcode(barcode_data: str) -> bytes:
    """
    Generate the bottom full-width barcode.
    Target on page: 238pt x 72pt.
    Original had 61 vector bars with 1.08pt min width across 238pt.
    Using 2x resolution for finer bars.
    """
    return _generate_code128_png(
        data=barcode_data,
        target_width_px=476,
        target_height_px=144,
        module_width=0.20,
        quiet_zone=0.3
    )


if __name__ == "__main__":
    png = generate_top_barcode("792184108959")
    with open("test_top_barcode.png", "wb") as f:
        f.write(png)
    print(f"Generated top barcode: {len(png)} bytes")

    png2 = generate_bottom_barcode("96320136500000000000079218410895")
    with open("test_bottom_barcode.png", "wb") as f:
        f.write(png2)
    print(f"Generated bottom barcode: {len(png2)} bytes")
