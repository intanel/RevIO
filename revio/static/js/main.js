(function () {
    const uploadBtn = document.getElementById("openUploadBtn");
    const uploadDrawer = document.getElementById("uploadDrawer");
    const fileInput = document.getElementById("fileInput");
    const dropzone = document.getElementById("dropzone");
    const fileSelectionText = document.getElementById("fileSelectionText");
    const queryInput = document.getElementById("queryInput");
    const searchForm = document.getElementById("searchForm");
    const searchSubmitBtn = document.getElementById("searchSubmitBtn");

    if (uploadBtn && uploadDrawer) {
        uploadBtn.addEventListener("click", function () {
            const isOpen = uploadDrawer.classList.toggle("is-open");
            uploadBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
        });
    }

    function updateFileLabel(files) {
        if (!fileSelectionText) return;
        if (!files || files.length === 0) {
            fileSelectionText.textContent = "Format yang didukung: PDF, DOCX, atau TXT (bisa lebih dari satu file).";
            return;
        }
        const names = Array.from(files).map((f) => f.name);
        fileSelectionText.textContent =
            names.length === 1
                ? `Siap diunggah: ${names[0]}`
                : `${names.length} file dipilih: ${names.slice(0, 3).join(", ")}${names.length > 3 ? ", ..." : ""}`;
    }

    if (fileInput) {
        fileInput.addEventListener("change", function () {
            updateFileLabel(fileInput.files);
        });
    }

    if (dropzone && fileInput) {
        ["dragenter", "dragover"].forEach((evt) => {
            dropzone.addEventListener(evt, function (e) {
                e.preventDefault();
                dropzone.classList.add("is-dragover");
            });
        });
        ["dragleave", "drop"].forEach((evt) => {
            dropzone.addEventListener(evt, function (e) {
                e.preventDefault();
                dropzone.classList.remove("is-dragover");
            });
        });
        dropzone.addEventListener("drop", function (e) {
            if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                fileInput.files = e.dataTransfer.files;
                updateFileLabel(fileInput.files);
            }
        });
    }

    if (queryInput) {
        document.addEventListener("keydown", function (event) {
            const tag = document.activeElement ? document.activeElement.tagName : "";
            if (event.key === "/" && document.activeElement !== queryInput && tag !== "INPUT" && tag !== "TEXTAREA") {
                event.preventDefault();
                queryInput.focus();
                queryInput.select();
            }
        });
    }

    if (searchForm && searchSubmitBtn) {
        searchForm.addEventListener("submit", function () {
            searchSubmitBtn.classList.add("is-loading");
        });
    }

    function escapeRegex(str) {
        return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    document.querySelectorAll(".result-snippet[data-terms]").forEach(function (el) {
        const rawTerms = (el.getAttribute("data-terms") || "")
            .split(",")
            .map((t) => t.trim())
            .filter((t) => t.length >= 2);
        if (rawTerms.length === 0) return;

        const text = el.textContent || "";
        const pattern = new RegExp("(" + rawTerms.map(escapeRegex).join("|") + ")", "gi");
        const parts = text.split(pattern);
        if (parts.length <= 1) return;

        el.textContent = "";
        parts.forEach(function (part, idx) {
            if (idx % 2 === 1) {
                const mark = document.createElement("mark");
                mark.className = "hl";
                mark.textContent = part;
                el.appendChild(mark);
            } else if (part) {
                el.appendChild(document.createTextNode(part));
            }
        });
    });
})();
