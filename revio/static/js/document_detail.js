(() => {
    const { createEl, formatDec, renderPagination } = window.RevioUI;

    const readJsonScript = (id, fallback) => {
        const node = document.getElementById(id);
        if (!node) return fallback;
        const raw = typeof node.value === "string" ? node.value : node.textContent;
        try {
            return JSON.parse(raw || "null") ?? fallback;
        } catch {
            return fallback;
        }
    };

    const tabButtons = document.querySelectorAll("[data-analysis-tab]");
    const tabPanels = document.querySelectorAll("[data-analysis-panel]");
    const analysisSection = document.getElementById("analisis-dokumen");

    const activateTab = (target) => {
        if (!target) return;
        tabButtons.forEach((b) => {
            const active = b.dataset.analysisTab === target;
            b.classList.toggle("is-active", active);
            b.setAttribute("aria-selected", String(active));
        });
        tabPanels.forEach((panel) => {
            panel.hidden = panel.dataset.analysisPanel !== target;
        });
    };

    tabButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
            activateTab(btn.dataset.analysisTab);
        });
    });

    const jumpToTfidfBtn = document.getElementById("jumpToTfidfBtn");
    if (jumpToTfidfBtn) {
        jumpToTfidfBtn.addEventListener("click", () => {
            activateTab("tfidf");
            analysisSection?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }

    if (analysisSection?.dataset.initialTab === "tfidf") {
        activateTab("tfidf");
        requestAnimationFrame(() => {
            analysisSection.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }

    const copyBtn = document.getElementById("copyExtractedBtn");
    const extractedPre = document.getElementById("extractedTextPre");
    if (copyBtn && extractedPre) {
        copyBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(extractedPre.textContent || "");
                const label = copyBtn.querySelector("span");
                if (label) {
                    const prev = label.textContent;
                    label.textContent = "Teks Tersalin";
                    setTimeout(() => {
                        label.textContent = prev;
                    }, 1600);
                }
            } catch {

            }
        });
    }

    const pdfViewport = document.getElementById("pdfViewport");
    const zoomInBtn = document.getElementById("pdfZoomInBtn");
    const zoomOutBtn = document.getElementById("pdfZoomOutBtn");
    const zoomResetBtn = document.getElementById("pdfZoomResetBtn");
    const zoomLabel = document.getElementById("pdfZoomLabel");

    if (pdfViewport) {
        let zoomLevel = 1.0;
        const applyZoom = (nextZoom) => {
            zoomLevel = Math.max(0.6, Math.min(2.0, Math.round(nextZoom * 100) / 100));
            pdfViewport.style.setProperty("--pdf-zoom", String(zoomLevel));
            if (zoomLabel) zoomLabel.textContent = `${Math.round(zoomLevel * 100)}%`;
        };
        applyZoom(1.0);
        zoomInBtn?.addEventListener("click", () => applyZoom(zoomLevel + 0.15));
        zoomOutBtn?.addEventListener("click", () => applyZoom(zoomLevel - 0.15));
        zoomResetBtn?.addEventListener("click", () => applyZoom(1.0));
    }

    const initSearchableTable = ({
        data,
        searchInputId,
        tbodyId,
        displayInfoId,
        pageSummaryId,
        paginationControlsId,
        pageSize = 25,
        filterFn,
        renderRowFn,
        emptyText,
        colSpan,
        infoTextFn,
    }) => {
        const tbody = document.getElementById(tbodyId);
        if (!tbody) return;

        const searchInput = document.getElementById(searchInputId);
        const displayInfo = document.getElementById(displayInfoId);
        const pageSummary = document.getElementById(pageSummaryId);
        const paginationControls = document.getElementById(paginationControlsId);

        let keyword = "";
        let page = 1;

        const render = () => {
            const filtered = keyword ? data.filter((item) => filterFn(item, keyword)) : data;
            const total = filtered.length;
            const totalPages = Math.max(1, Math.ceil(total / pageSize));
            page = Math.min(Math.max(1, page), totalPages);
            const start = (page - 1) * pageSize;
            const slice = filtered.slice(start, start + pageSize);

            tbody.innerHTML = "";
            if (!slice.length) {
                const tr = document.createElement("tr");
                const td = createEl("td", "toolbar-info", emptyText);
                td.colSpan = colSpan;
                td.style.textAlign = "center";
                td.style.padding = "20px";
                tr.appendChild(td);
                tbody.appendChild(tr);
            } else {
                slice.forEach((item, idx) => {
                    tbody.appendChild(renderRowFn(item, start + idx + 1));
                });
            }

            if (displayInfo) {
                displayInfo.textContent = infoTextFn({ total, start, shown: slice.length });
            }

            renderPagination({
                container: paginationControls,
                summaryEl: pageSummary,
                page,
                totalItems: total,
                pageSize,
                onPageChange: (nextPage) => {
                    page = nextPage;
                    render();
                },
            });
        };

        searchInput?.addEventListener("input", () => {
            keyword = searchInput.value.trim().toLowerCase();
            page = 1;
            render();
        });

        render();
    };

    const stemmingPairs = readJsonScript("stemmingPairsData", []);
    if (stemmingPairs.length) {
        initSearchableTable({
            data: stemmingPairs,
            searchInputId: "stemSearchInput",
            tbodyId: "stemmingTableBody",
            displayInfoId: "stemDisplayInfo",
            pageSummaryId: "stemPageSummary",
            paginationControlsId: "stemPaginationControls",
            pageSize: 25,
            colSpan: 3,
            emptyText: "Tidak ada pasangan kata yang cocok dengan pencarian.",
            filterFn: (item, kw) =>
                item.original.toLowerCase().includes(kw) || item.stemmed.toLowerCase().includes(kw),
            renderRowFn: (pair, rowNumber) => {
                const tr = document.createElement("tr");
                const tdNo = createEl("td", "num-font", rowNumber);
                const tdOrig = createEl("td", "", pair.original);
                const tdStem = document.createElement("td");
                tdStem.appendChild(createEl("strong", "", pair.stemmed));
                tr.append(tdNo, tdOrig, tdStem);
                return tr;
            },
            infoTextFn: ({ total, start, shown }) =>
                total === 0
                    ? "0 pasangan kata"
                    : `Menampilkan ${start + 1}–${start + shown} dari ${total} pasangan kata`,
        });
    }

    const rootWords = readJsonScript("rootWordsData", []);
    if (rootWords.length) {
        initSearchableTable({
            data: rootWords,
            searchInputId: "rootWordSearchInput",
            tbodyId: "rootWordsTableBody",
            displayInfoId: "rootWordDisplayInfo",
            pageSummaryId: "rootWordPageSummary",
            paginationControlsId: "rootWordPaginationControls",
            pageSize: 25,
            colSpan: 3,
            emptyText: "Kata dasar tidak ditemukan.",
            filterFn: (item, kw) => item.term.toLowerCase().includes(kw),
            renderRowFn: (rw, rowNumber) => {
                const tr = document.createElement("tr");
                const tdNo = createEl("td", "num-font", rowNumber);
                const tdTerm = document.createElement("td");
                tdTerm.appendChild(createEl("strong", "", rw.term));
                const tdCount = createEl("td", "num-font", rw.count);
                tr.append(tdNo, tdTerm, tdCount);
                return tr;
            },
            infoTextFn: ({ total, start, shown }) =>
                total === 0
                    ? "0 kata dasar"
                    : `Menampilkan ${start + 1}–${start + shown} dari ${total} kata dasar`,
        });
    }

    const docTfidf = readJsonScript("docTfidfData", []);
    const matchedTerms = new Set(readJsonScript("matchedTermsData", []));
    if (docTfidf.length) {
        initSearchableTable({
            data: docTfidf,
            searchInputId: "tfidfSearchInput",
            tbodyId: "docTfidfTableBody",
            displayInfoId: "tfidfDisplayInfo",
            pageSummaryId: "tfidfPageSummary",
            paginationControlsId: "tfidfPaginationControls",
            pageSize: 25,
            colSpan: 6,
            emptyText: "Kata dasar tidak ditemukan pada tabel TF-IDF.",
            filterFn: (item, kw) => item.term.toLowerCase().includes(kw),
            renderRowFn: (item, rowNumber) => {
                const isMatched = matchedTerms.has(item.term);
                const tr = document.createElement("tr");
                if (isMatched) tr.className = "is-highlighted-row";
                const tdNo = createEl("td", "num-font", rowNumber);
                const tdTerm = document.createElement("td");
                tdTerm.appendChild(createEl("strong", "", item.term));
                if (isMatched) {
                    tdTerm.appendChild(document.createTextNode(" "));
                    tdTerm.appendChild(createEl("span", "match-query-pill", "Kata Kunci"));
                }
                const tdWeight = createEl("td", "col-num");
                tdWeight.appendChild(
                    createEl(
                        "span",
                        `tfidf-weight-pill${isMatched || rowNumber <= 3 ? " is-strong" : ""}`,
                        formatDec(item.weight, 4)
                    )
                );
                tr.append(
                    tdNo,
                    tdTerm,
                    createEl("td", "col-num", item.tf),
                    createEl("td", "col-num", item.df),
                    createEl("td", "col-num", formatDec(item.idf, 4)),
                    tdWeight
                );
                return tr;
            },
            infoTextFn: ({ total, start, shown }) =>
                total === 0
                    ? "0 kata dasar"
                    : `Menampilkan ${start + 1}–${start + shown} dari ${total} kata dasar`,
        });
    }
})();
