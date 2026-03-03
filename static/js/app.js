document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("labelForm");
    const pdfInput = document.getElementById("pdfFile");
    const uploadArea = document.getElementById("uploadArea");
    const uploadText = document.getElementById("uploadText");
    const btnGenerate = document.getElementById("btnGenerate");
    const btnText = btnGenerate.querySelector(".btn-text");
    const btnLoading = btnGenerate.querySelector(".btn-loading");

    let provinceData = { CA: [], US: [] };

    // Load province/state data
    fetch("/api/config")
        .then(r => r.json())
        .then(data => {
            provinceData = data.provinces;
            updateProvinceDropdown("from");
            updateProvinceDropdown("to");
        });

    // Country radio change handlers
    document.querySelectorAll('input[name="from_country"]').forEach(radio => {
        radio.addEventListener("change", () => updateProvinceDropdown("from"));
    });
    document.querySelectorAll('input[name="to_country"]').forEach(radio => {
        radio.addEventListener("change", () => updateProvinceDropdown("to"));
    });

    // REF Number toggle (Yes/No)
    const refToggle = document.getElementById("refToggle");
    const refInputWrap = document.getElementById("refInputWrap");
    if (refToggle) {
        refToggle.querySelectorAll(".toggle-btn").forEach(btn => {
            btn.addEventListener("click", () => {
                // Update pressed state on all buttons
                refToggle.querySelectorAll(".toggle-btn").forEach(b => {
                    b.setAttribute("aria-pressed", "false");
                });
                btn.setAttribute("aria-pressed", "true");

                // Show/hide input
                if (btn.dataset.value === "yes") {
                    refInputWrap.style.display = "block";
                    document.getElementById("ref_number").focus();
                } else {
                    refInputWrap.style.display = "none";
                    document.getElementById("ref_number").value = "";
                }
            });
        });
    }

    function updateProvinceDropdown(prefix) {
        const country = document.querySelector(`input[name="${prefix}_country"]:checked`).value;
        const select = document.getElementById(`${prefix}_province`);
        const provinces = provinceData[country] || [];
        select.innerHTML = provinces.map(p => `<option value="${p}">${p}</option>`).join("");
    }

    // File upload handling
    pdfInput.addEventListener("change", () => {
        if (pdfInput.files.length > 0) {
            uploadText.textContent = pdfInput.files[0].name;
            uploadArea.classList.add("has-file");
        }
    });

    // Drag and drop
    uploadArea.addEventListener("dragover", e => {
        e.preventDefault();
        uploadArea.classList.add("dragover");
    });
    uploadArea.addEventListener("dragleave", () => {
        uploadArea.classList.remove("dragover");
    });
    uploadArea.addEventListener("drop", e => {
        e.preventDefault();
        uploadArea.classList.remove("dragover");
        if (e.dataTransfer.files.length > 0) {
            pdfInput.files = e.dataTransfer.files;
            uploadText.textContent = e.dataTransfer.files[0].name;
            uploadArea.classList.add("has-file");
        }
    });

    // Form submission
    form.addEventListener("submit", async (e) => {
        e.preventDefault();

        if (!pdfInput.files.length) {
            showToast("Please upload a PDF template first.", "error");
            return;
        }

        // Collect form data
        const data = {};
        const fields = [
            "from_name", "from_phone", "from_street", "from_city", "from_postal",
            "to_name_line1", "to_name_line2", "to_street", "to_city", "to_postal",
            "to_phone", "to_phone_ext",
            "rma", "trk", "ref_number",
            "routing_postal", "bottom_barcode_data", "bottom_barcode_text",
            "weight", "pkg_count", "meter_number", "service_type",
            "package_type", "ground_service", "date_code", "scac"
        ];

        fields.forEach(f => {
            const el = document.getElementById(f);
            if (el) data[f] = el.value.trim();
        });

        // Dropdowns and radios
        data.from_province = document.getElementById("from_province").value;
        data.to_province = document.getElementById("to_province").value;
        data.from_country = document.querySelector('input[name="from_country"]:checked').value;
        data.to_country = document.querySelector('input[name="to_country"]:checked').value;

        // Select fields
        const residentialEl = document.getElementById("residential");
        if (residentialEl) data.residential = residentialEl.value;

        // REF toggle state
        const refYesBtn = document.querySelector('#refToggle .toggle-btn[data-value="yes"]');
        data.has_ref = refYesBtn && refYesBtn.getAttribute("aria-pressed") === "true";

        // Build multipart form
        const formData = new FormData();
        formData.append("pdf", pdfInput.files[0]);
        formData.append("data", JSON.stringify(data));

        // UI loading state
        btnGenerate.disabled = true;
        btnText.style.display = "none";
        btnLoading.style.display = "inline";

        try {
            const response = await fetch("/api/generate", {
                method: "POST",
                body: formData
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.error || "Generation failed");
            }

            // Download the PDF
            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "FedEx_Label.pdf";
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);

            showToast("Label generated successfully!", "success");
        } catch (err) {
            showToast(err.message, "error");
        } finally {
            btnGenerate.disabled = false;
            btnText.style.display = "inline";
            btnLoading.style.display = "none";
        }
    });

    function showToast(message, type) {
        const existing = document.querySelector(".toast");
        if (existing) existing.remove();

        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => toast.remove(), 4000);
    }
});
