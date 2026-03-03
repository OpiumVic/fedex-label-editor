"""
Barcode generator for FedEx shipping labels.

Top barcode: PDF417 2D barcode encoding full shipment data in ANSI MH10.8.3 format
Bottom barcode: Code 128 1D barcode encoding the routing/tracking string

Original template measurements:
  Top barcode: 209pt x 66pt on page (xref=23, 209x66px) - PDF417
  Bottom barcode: 237.6pt x 72pt on page (61 vector paths) - Code 128
"""

import io
import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageOps
import pdf417gen

# ANSI MH10.8.3 control characters
GS = "\x1d"   # Group Separator - field delimiter
RS = "\x1e"   # Record Separator - segment delimiter
EOT = "\x04"  # End of Transmission
FS = "\x1c"   # File Separator - sub-field delimiter

# ISO 3166 numeric country codes
COUNTRY_CODES = {
    "CA": "124",
    "US": "840",
}


def build_fedex_barcode_data(form_data: dict) -> str:
    """
    Build the ANSI MH10.8.3 / ISO 15434 data string for a FedEx Ground
    PDF417 barcode, matching the exact structure decoded from the original label.

    Structure:
      [)>{RS}01{GS}02{postal}{GS}{country}{GS}{service_type}{GS}{tracking}
      {GS}{scac}{GS}{meter}{GS}{package_type}{GS}{origin_postal}{GS}{pkg_count}
      {GS}{weight}{GS}{residential}{GS}{street}{GS}{city}{GS}{province}
      {GS}{company}
      {RS}06{GS}10Z{ground_svc}{GS}11Z{shipper_name}{GS}12Z{shipper_phone}
      {GS}20Z{FS}{date_code}{GS}31Z{routing_barcode}{GS}34Z{ref_qual}
      {GS}9K{rma_ref}
      {GS}{RS}{EOT}
    """
    # Extract fields from form data
    to_postal = form_data.get("to_postal", "").upper().replace(" ", "")
    to_country = form_data.get("to_country", "CA")
    country_code = COUNTRY_CODES.get(to_country, "124")
    tracking = form_data.get("trk", "").replace(" ", "").replace("-", "")
    to_street = form_data.get("to_street", "").upper()
    to_city = form_data.get("to_city", "").upper()
    to_province = form_data.get("to_province", "")
    to_company = form_data.get("to_name_line1", "")
    rma = form_data.get("rma", "")

    # Shipper (FROM) info for segment 06
    from_name = form_data.get("from_name", "")
    from_phone = form_data.get("from_phone", "").replace("(", "").replace(")", "").replace(" ", "").replace("-", "")

    # Shipment parameters (with defaults matching original label)
    service_type = form_data.get("service_type", "136")
    scac = form_data.get("scac", "FDEG")
    meter_number = form_data.get("meter_number", "204610528")
    package_type = form_data.get("package_type", "049")
    origin_postal = form_data.get("from_postal", "").upper().replace(" ", "")
    pkg_count = form_data.get("pkg_count", "1/1")
    weight = form_data.get("weight", "0.99KG")
    residential = form_data.get("residential", "N")
    ground_service = form_data.get("ground_service", "GD009")
    date_code = form_data.get("date_code", "150")
    ref_qualifier = form_data.get("ref_qualifier", "01")

    # Build the routing barcode string (31Z field)
    routing_barcode = form_data.get("routing_barcode", "")
    if not routing_barcode:
        # Auto-build: routing_code + meter + "200" + tracking
        routing_code = form_data.get("routing_postal", "").replace(" ", "")
        # Format: 9632013650 + meter + 200 + tracking
        bottom_data = form_data.get("bottom_barcode_data", "")
        if bottom_data:
            routing_barcode = bottom_data.replace(" ", "")
        else:
            routing_barcode = f"9632013650{meter_number}200{tracking}"

    # === Segment 1: Format 01 (Transportation) ===
    seg1_fields = [
        f"02{to_postal}",     # Destination postal
        country_code,          # ISO country code
        service_type,          # Service type
        tracking,              # Tracking number
        scac,                  # SCAC code (FDEG = FedEx Ground)
        meter_number,          # Shipper meter/account
        package_type,          # Package type code
        "",                    # Origin postal (empty placeholder)
        pkg_count,             # Package count (e.g. 1/1)
        weight,                # Weight with unit
        residential,           # N=commercial, Y=residential
        to_street,             # Destination street
        to_city,               # Destination city
        to_province,           # Destination state/province
        to_company,            # Recipient company name
    ]
    seg1 = "01" + GS + GS.join(seg1_fields)

    # === Segment 2: Format 06 (Carrier-specific extensions) ===
    seg2_fields = [
        f"10Z{ground_service}",         # Ground service code
        f"11Z{from_name}",              # Shipper company/name
        f"12Z{from_phone}",             # Shipper phone
        f"20Z{FS}{date_code}",          # Date code (with FS sub-separator)
        f"31Z{routing_barcode}",        # Full routing barcode string
        f"34Z{ref_qualifier}",          # Reference qualifier type
        f"9K{rma}",                     # Customer RMA/reference
    ]
    seg2 = "06" + GS + GS.join(seg2_fields) + GS

    # === Assemble full barcode data ===
    data = f"[)>{RS}{seg1}{RS}{seg2}{RS}{EOT}"

    return data


def _generate_pdf417_png(data: str, target_width_px: int, target_height_px: int) -> bytes:
    """
    Generate a PDF417 2D barcode PNG using pdf417gen.

    Renders at high resolution (4x target) for scannability, then the PDF
    renderer scales it to fit the target rect on the page. This ensures
    each PDF417 module has enough pixels for reliable decoding at print DPI.

    Args:
        data: The full data string to encode (including control characters).
        target_width_px: Target width in points on the PDF page.
        target_height_px: Target height in points on the PDF page.

    Returns:
        PNG image bytes at high resolution (will be scaled by PDF renderer).
    """
    # Encode the data into PDF417 codewords
    # columns=8 produces a wider barcode matching the original's ~3.2:1 aspect ratio
    # security_level=2 provides adequate error correction
    codes = pdf417gen.encode(
        data,
        columns=8,
        security_level=2,
    )

    # Render at high resolution for scannability
    # scale=5, ratio=2 gives clear module definition (~625x172 natively)
    # PyMuPDF will scale this into the 209x66pt target rect on the PDF page
    img = pdf417gen.render_image(
        codes,
        scale=5,
        ratio=3,
        padding=10,
    )

    # Convert to grayscale
    img = img.convert("L")

    # Crop whitespace then re-add quiet zone padding (required for PDF417 decoding)
    inverted = ImageOps.invert(img)
    bbox = inverted.getbbox()
    if bbox:
        img = img.crop(bbox)
        # Re-add quiet zone padding so decoders can find the barcode boundaries
        pad = 10
        padded = Image.new('L', (img.width + 2 * pad, img.height + 2 * pad), 255)
        padded.paste(img, (pad, pad))
        img = padded

    # Do NOT resize to small target dimensions — keep high resolution
    # The PDF insert_image(rect) will scale it to fit the page rect
    # This preserves barcode module detail for scanning

    # Save to PNG bytes
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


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


def generate_top_barcode(form_data: dict) -> bytes:
    """
    Generate the top PDF417 2D barcode containing full shipment data.
    Target on page: 209pt x 66pt (matching original 209x66px at 72DPI).

    Args:
        form_data: Complete form data dict with all shipping fields.

    Returns:
        PNG image bytes of the PDF417 barcode.
    """
    data = build_fedex_barcode_data(form_data)
    return _generate_pdf417_png(
        data=data,
        target_width_px=209,
        target_height_px=66,
    )


def generate_bottom_barcode(barcode_data: str) -> bytes:
    """
    Generate the bottom full-width Code 128 barcode.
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
    # Test with sample data matching the original label
    test_form = {
        "from_name": "TristanPoupard",
        "from_phone": "(226) 280-5300",
        "from_street": "424 Brunmar Cres",
        "from_city": "Belle River",
        "from_province": "ON",
        "from_postal": "N8L 0Y2",
        "from_country": "CA",
        "to_name_line1": "SBE Canada Ltd",
        "to_name_line2": "SBE Canada Ltd",
        "to_street": "2300 Hogan Dr",
        "to_city": "Mississauga",
        "to_province": "ON",
        "to_postal": "L5N 0C8",
        "to_phone": "(818) 235-0792",
        "to_country": "CA",
        "rma": "CAS-30292374-Q0P8W5-RMA",
        "trk": "792184108959",
        "routing_postal": "L5N 0C8",
        "bottom_barcode_data": "9632013650204610528200792184108959",
    }

    # Test top barcode (PDF417)
    png = generate_top_barcode(test_form)
    with open("test_top_barcode_pdf417.png", "wb") as f:
        f.write(png)
    print(f"Generated top PDF417 barcode: {len(png)} bytes")

    # Show the encoded data for verification
    data = build_fedex_barcode_data(test_form)
    print(f"Encoded data ({len(data)} chars): {repr(data)}")

    # Test bottom barcode (Code 128)
    png2 = generate_bottom_barcode("9632013650204610528200792184108959")
    with open("test_bottom_barcode.png", "wb") as f:
        f.write(png2)
    print(f"Generated bottom Code 128 barcode: {len(png2)} bytes")
