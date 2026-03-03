"""
PDF Processing Engine for FedEx shipping label editing.
Uses PyMuPDF (fitz) to strip original content and replace with user-provided data.
"""

import fitz
import json
import os
from barcode_generator import generate_top_barcode, generate_bottom_barcode

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

with open(CONFIG_PATH, "r") as f:
    CONFIG = json.load(f)


def _load_config():
    """Reload config (useful during development)."""
    global CONFIG
    with open(CONFIG_PATH, "r") as f:
        CONFIG = json.load(f)


def _redact_zones(page):
    """Add redaction annotations for all editable zones and apply them."""
    for zone_name, zone in CONFIG["redaction_zones"].items():
        rect = fitz.Rect(zone["rect"])
        page.add_redact_annot(rect, fill=[1, 1, 1])

    page.apply_redactions(
        images=fitz.PDF_REDACT_IMAGE_REMOVE,
        graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED
    )


def _redraw_structural_lines(page):
    """Re-draw structural dividing lines destroyed by redaction."""
    for line in CONFIG["structural_lines"]:
        start = fitz.Point(line["start"])
        end = fitz.Point(line["end"])
        page.draw_line(start, end, color=(0, 0, 0), width=line["width"])


def _insert_text(page, field_name, text):
    """Insert text at the configured position for a named field.

    Supports optional vertical stretch via 'morph' to match the original
    template's slightly elongated text rendering (original embedded fonts
    have taller ascent/descent than PyMuPDF Base14 substitutes).
    """
    if not text:
        return
    field = CONFIG["fields"][field_name]
    point = fitz.Point(field["insert_point"])
    rotation = field.get("rotation", 0)
    v_stretch = field.get("stretch_v", None)

    kwargs = dict(
        fontname=field["font"],
        fontsize=field["size"],
        color=(0, 0, 0),
        rotate=rotation,
    )

    if v_stretch and rotation == 0:
        # Apply vertical stretch using morph=(fixpoint, matrix)
        # Matrix(1.0, 0, 0, v_stretch, 0, 0) scales Y without affecting X
        kwargs["morph"] = (point, fitz.Matrix(1.0, 0, 0, v_stretch, 0, 0))

    page.insert_text(point, text, **kwargs)


def _insert_image(page, image_bytes, rect_key):
    """Insert a PNG image at the configured rect position, stretching to fill."""
    rect = fitz.Rect(CONFIG["images"][rect_key]["rect"])
    page.insert_image(rect, stream=image_bytes, keep_proportion=False)


def generate_label(template_path: str, form_data: dict, output_path: str) -> str:
    """
    Main pipeline: generate an edited FedEx label PDF.

    Preserved from template (NOT redacted, NOT re-inserted):
    - CAD / DIMMED info (top right section)
    - Rotated sidebar text (58KJ5/... and J261026...)
    - FedEx Ground logo and G icon
    - Right panel (folding instructions, T&C)
    """
    _load_config()
    doc = fitz.open(template_path)
    page = doc[0]

    # === Step 1: Redact only the editable zones ===
    _redact_zones(page)

    # === Step 2: Re-draw structural lines ===
    _redraw_structural_lines(page)

    # === Step 3: Insert FROM section ===
    from_name = form_data.get("from_name", "")
    _insert_text(page, "from_label_and_name", f"FROM:\n{from_name}")
    _insert_text(page, "from_street", form_data.get("from_street", ""))

    from_city = form_data.get("from_city", "").upper()
    from_prov = form_data.get("from_province", "")
    from_postal = form_data.get("from_postal", "").upper().replace(" ", "")
    _insert_text(page, "from_city_prov_postal", f"{from_city} {from_prov} {from_postal}")

    _insert_text(page, "from_phone", form_data.get("from_phone", ""))

    # FROM country code (CA/US) under the city line
    from_country = form_data.get("from_country", "CA")
    _insert_text(page, "from_country_code", from_country)

    # CAD/DIMMED info is preserved from template — not redacted, not re-inserted

    # === Step 4: Insert TO section ===
    _insert_text(page, "to_label", "TO")
    _insert_text(page, "to_name_line1", form_data.get("to_name_line1", ""))
    _insert_text(page, "to_name_line2", form_data.get("to_name_line2", ""))
    _insert_text(page, "to_street", form_data.get("to_street", "").upper())

    to_city = form_data.get("to_city", "").upper()
    to_prov = form_data.get("to_province", "")
    to_postal = form_data.get("to_postal", "").upper().replace(" ", "")
    _insert_text(page, "to_city_prov_postal", f"{to_city} {to_prov} {to_postal}")

    to_country = form_data.get("to_country", "CA")
    # Insert "(CA" without closing bracket — the original ")" at x=302-305
    # survives redaction and serves as the closing bracket, matching the original
    _insert_text(page, "to_country_code", f"({to_country}")

    # Phone with optional extension
    to_phone = form_data.get("to_phone", "")
    to_phone_ext = form_data.get("to_phone_ext", "")
    phone_text = to_phone
    if to_phone_ext:
        phone_text += f"    X {to_phone_ext}"
    _insert_text(page, "to_phone", phone_text)

    # REF line (positioned after phone, at x=148.4)
    # If user enabled custom REF, use that; otherwise derive from RMA
    has_ref = form_data.get("has_ref", False)
    ref_number = form_data.get("ref_number", "").strip()
    if has_ref and ref_number:
        ref_text = f"REF: {ref_number}"
    else:
        rma_val = form_data.get("rma", "")
        ref_text = f"REF: {rma_val}" if rma_val else "REF:"
    _insert_text(page, "ref_line", ref_text)

    # INV, PO, DEPT on separate lines
    _insert_text(page, "inv_line", "INV:")
    _insert_text(page, "po_line", "PO:")
    _insert_text(page, "dept_label", "DEPT:")

    # === Step 5: Insert RMA label ===
    _insert_text(page, "rma_label", "RMA:")

    # === Step 6: Insert Tracking section ===
    _insert_text(page, "trk_label", "TRK#")

    trk = form_data.get("trk", "")
    trk_clean = trk.replace(" ", "").replace("-", "")
    trk_formatted = " ".join([trk_clean[i:i+4] for i in range(0, len(trk_clean), 4)])
    _insert_text(page, "trk_number", trk_formatted)

    _insert_text(page, "return_text", "RETURN")
    _insert_text(page, "routing_postal", form_data.get("routing_postal", ""))
    _insert_text(page, "bottom_barcode_text", form_data.get("bottom_barcode_text", ""))

    # Sidebar rotated text is preserved from template — not redacted, not re-inserted

    # === Step 7: Generate and insert barcodes ===
    # Top barcode: PDF417 2D barcode encoding full shipment data
    # Uses form_data directly to build ANSI MH10.8.3 data structure
    try:
        top_png = generate_top_barcode(form_data)
        _insert_image(page, top_png, "top_barcode")
    except Exception as e:
        print(f"Warning: Failed to generate top PDF417 barcode: {e}")

    # Bottom barcode: Code 128 1D barcode for routing/tracking
    bottom_data = form_data.get("bottom_barcode_data", "")
    if bottom_data:
        try:
            bottom_png = generate_bottom_barcode(bottom_data)
            _insert_image(page, bottom_png, "bottom_barcode")
        except Exception as e:
            print(f"Warning: Failed to generate bottom barcode: {e}")

    # === Step 8: Save ===
    doc.save(output_path)
    doc.close()
    return output_path
