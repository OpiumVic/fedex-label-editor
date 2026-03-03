"""
Flask server for the FedEx Shipping Label PDF Editor.
"""

import os
import json
import uuid
from flask import Flask, render_template, request, send_file, jsonify
from pdf_processor import generate_label

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config")
def get_config():
    """Return province/state lists for the frontend."""
    with open(CONFIG_PATH, "r") as f:
        config = json.load(f)
    return jsonify({"provinces": config["provinces"]})


@app.route("/api/generate", methods=["POST"])
def generate():
    """Accept form data + uploaded PDF, return edited PDF."""
    # Get uploaded PDF
    pdf_file = request.files.get("pdf")
    if not pdf_file:
        return jsonify({"error": "No PDF file uploaded"}), 400

    # Save uploaded template
    file_id = str(uuid.uuid4())[:8]
    template_path = os.path.join(UPLOAD_DIR, f"{file_id}_template.pdf")
    pdf_file.save(template_path)

    # Parse form data from the 'data' field (JSON string)
    form_json = request.form.get("data", "{}")
    try:
        form_data = json.loads(form_json)
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid form data"}), 400

    # Generate edited PDF
    output_path = os.path.join(OUTPUT_DIR, f"{file_id}_edited.pdf")
    try:
        generate_label(template_path, form_data, output_path)
    except Exception as e:
        return jsonify({"error": f"PDF generation failed: {str(e)}"}), 500

    # Clean up template
    try:
        os.remove(template_path)
    except OSError:
        pass

    return send_file(
        output_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"FedEx_Label_{file_id}.pdf"
    )


if __name__ == "__main__":
    app.run(debug=True, port=8080)
