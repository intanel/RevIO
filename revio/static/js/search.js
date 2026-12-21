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

    document.querySelectorAll("[data-progress-width]").forEach((el) => {
        el.style.setProperty("--target-width", `${el.dataset.progressWidth || 0}%`);
    });
    document.querySelectorAll("[data-bar-width]").forEach((el) => {
        el.style.width = `${el.dataset.barWidth || 0}%`;
    });

    const buildDetailUrl = (relativePath, query, source, tab = "") => {
        const params = new URLSearchParams({ path: relativePath });
        if (query) params.set("q", query);
        if (source) params.set("from", source);
        if (tab) params.set("tab", tab);
        return `/dokumen?${params.toString()}`;
    };

    const searchForm = document.getElementById("searchForm");
    const queryInput = document.getElementById("queryInput");
    const searchSubmitBtn = document.getElementById("searchSubmitBtn");
    const clearQueryBtn = document.getElementById("clearQueryBtn");
    const loadingBanner = document.getElementById("searchLoadingBanner");

    if (queryInput && queryInput.dataset.autofocus === "true") {
        queryInput.focus();
    }

    if (searchForm && searchSubmitBtn) {
        searchForm.addEventListener("submit", () => {
            if (!queryInput?.value.trim()) return;
            searchSubmitBtn.classList.add("is-loading");
            searchSubmitBtn.disabled = true;
            loadingBanner?.classList.add("is-visible");
        });
    }

    window.addEventListener("pageshow", () => {
        searchSubmitBtn?.classList.remove("is-loading");
        if (searchSubmitBtn) searchSubmitBtn.disabled = false;
        loadingBanner?.classList.remove("is-visible");
    });

    if (clearQueryBtn && queryInput) {
        clearQueryBtn.addEventListener("click", () => {
            if (queryInput.value.trim()) {
                queryInput.value = "";
                queryInput.focus();
            } else if (window.location.search.includes("q=")) {
                window.location.href = "/";
            } else {
                queryInput.focus();
            }
        });
    }

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const countNodes = document.querySelectorAll("[data-count-target]");
    if (!reduceMotion && countNodes.length) {
        countNodes.forEach((node) => {
            const target = Number.parseInt(node.dataset.countTarget || "0", 10);
            if (!Number.isFinite(target) || target <= 0) return;
            const duration = 520;
            const startTime = performance.now();
            const tick = (now) => {
                const progress = Math.min(1, (now - startTime) / duration);
                const eased = 1 - Math.pow(1 - progress, 3);
                node.textContent = String(Math.round(target * eased));
                if (progress < 1) {
                    requestAnimationFrame(tick);
                } else {
                    node.textContent = String(target);
                }
            };
            node.textContent = "0";
            requestAnimationFrame(tick);
        });
    }

    const activeQuery = readJsonScript("activeQueryData", "");
    const allResults = readJsonScript("searchResultsData", []);
    const resultsList = document.getElementById("searchResultsList");
    const resultsDisplayInfo = document.getElementById("resultsDisplayInfo");
    const resultsPageSummary = document.getElementById("resultsPageSummary");
    const resultsPaginationControls = document.getElementById("resultsPaginationControls");

    if (resultsList && allResults.length) {
        const RESULTS_PAGE_SIZE = 10;
        let resultFormat = "all";
        let resultPage = 1;

        const renderResults = () => {
            const filtered = resultFormat === "all"
                ? allResults
                : allResults.filter((item) => item.format.toLowerCase() === resultFormat);
            const total = filtered.length;
            const totalPages = Math.max(1, Math.ceil(total / RESULTS_PAGE_SIZE));
            resultPage = Math.min(Math.max(1, resultPage), totalPages);
            const start = (resultPage - 1) * RESULTS_PAGE_SIZE;
            const slice = filtered.slice(start, start + RESULTS_PAGE_SIZE);

            resultsList.innerHTML = "";
            if (!slice.length) {
                resultsList.appendChild(
                    createEl(
                        "div",
                        "collection-empty-row",
                        "Tidak ada hasil pencarian untuk format yang dipilih."
                    )
                );
            } else {
                slice.forEach((doc) => {
                    const row = createEl("article", "result-row-card");
                    row.setAttribute("role", "listitem");

                    const rankWrap = createEl("div", "result-row-rank");
                    rankWrap.appendChild(createEl("span", "rank-num", `#${doc.rank}`));
                    if (doc.rank <= 3) {
                        rankWrap.appendChild(
                            createEl("span", `rank-top-badge rank-top-${doc.rank}`, `Peringkat ${doc.rank}`)
                        );
                    }

                    const docWrap = createEl("div", "result-row-doc");
                    docWrap.appendChild(createEl("span", "collection-row-name", doc.name));
                    if (doc.snippet) {
                        docWrap.appendChild(createEl("span", "doc-snippet-sub", doc.snippet));
                    }

                    const fmtWrap = createEl("div", "result-row-format");
                    fmtWrap.appendChild(
                        createEl("span", `format-badge format-${doc.format.toLowerCase()}`, doc.format)
                    );

                    const simWrap = createEl("div", "result-row-sim");
                    const simTop = createEl("div", "sim-top");
                    simTop.appendChild(createEl("span", "sim-percent", `${formatDec(doc.similarity_percent, 2)}%`));
                    simTop.appendChild(createEl("span", "sim-cosine num-font", formatDec(doc.similarity, 4)));
                    const track = createEl("div", "progress-track");
                    track.setAttribute("role", "progressbar");
                    track.setAttribute("aria-label", `Nilai kemiripan ${doc.name}`);
                    track.setAttribute("aria-valuemin", "0");
                    track.setAttribute("aria-valuemax", "100");
                    track.setAttribute("aria-valuenow", String(doc.similarity_percent));
                    const fill = createEl("span", "progress-fill");
                    fill.style.setProperty("--target-width", `${doc.similarity_percent}%`);
                    track.appendChild(fill);
                    simWrap.append(simTop, track);

                    const actionsWrap = createEl("div", "result-row-actions");
                    const openLink = createEl("a", "btn btn-navy btn-sm", "Buka Dokumen");
                    openLink.href = buildDetailUrl(doc.relative_path, activeQuery, "search");
                    actionsWrap.appendChild(openLink);

                    row.append(rankWrap, docWrap, fmtWrap, simWrap, actionsWrap);
                    resultsList.appendChild(row);
                });
            }

            if (resultsDisplayInfo) {
                resultsDisplayInfo.textContent = total === 0
                    ? "Menampilkan 0 dari 0 hasil"
                    : `Menampilkan ${start + 1}–${start + slice.length} dari ${total} hasil`;
            }

            renderPagination({
                container: resultsPaginationControls,
                summaryEl: resultsPageSummary,
                page: resultPage,
                totalItems: total,
                pageSize: RESULTS_PAGE_SIZE,
                onPageChange: (nextPage) => {
                    resultPage = nextPage;
                    renderResults();
                },
            });
        };

        document.querySelectorAll("[data-result-format]").forEach((btn) => {
            btn.addEventListener("click", () => {
                resultFormat = btn.dataset.resultFormat || "all";
                resultPage = 1;
                document.querySelectorAll("[data-result-format]").forEach((b) => {
                    b.classList.toggle("is-active", b === btn);
                });
                renderResults();
            });
        });

        renderResults();
    }

    const allScores = readJsonScript("similarityScoresData", []);
    const simChartList = document.getElementById("similarityChartList");
    const simDisplayInfo = document.getElementById("similarityDisplayInfo");
    const simPageSummary = document.getElementById("similarityPageSummary");
    const simPaginationControls = document.getElementById("similarityPaginationControls");

    if (simChartList && allScores.length) {
        const SIM_PAGE_SIZE = 10;
        const hasRelevant = allScores.some((item) => item.similarity > 0);
        let simScope = hasRelevant ? "relevant" : "all";
        let simPage = 1;

        const renderSimilarityView = () => {
            const dataset = simScope === "relevant"
                ? allScores.filter((item) => item.similarity > 0)
                : allScores;
            const total = dataset.length;
            const totalPages = Math.max(1, Math.ceil(total / SIM_PAGE_SIZE));
            simPage = Math.min(Math.max(1, simPage), totalPages);
            const start = (simPage - 1) * SIM_PAGE_SIZE;
            const slice = dataset.slice(start, start + SIM_PAGE_SIZE);

            simChartList.innerHTML = "";

            if (!slice.length) {
                simChartList.appendChild(
                    createEl("p", "toolbar-info", "Tidak ada dokumen relevan untuk ditampilkan.")
                );
            } else {
                slice.forEach((item, idx) => {
                    const barRow = createEl("div", "bar-chart-row");
                    const label = createEl("span", "bar-chart-label", item.name);
                    label.title = item.name;
                    const track = createEl("div", "bar-chart-track");
                    const fill = createEl(
                        "div",
                        `bar-chart-fill${simPage === 1 && idx === 0 && item.similarity > 0 ? " is-top" : ""}`
                    );
                    fill.style.width = `${item.similarity_percent}%`;
                    track.appendChild(fill);
                    const value = createEl("span", "bar-chart-value");
                    value.appendChild(document.createTextNode(`${formatDec(item.similarity_percent, 2)}% `));
                    value.appendChild(createEl("small", "bar-chart-cos", `(${formatDec(item.similarity, 4)})`));
                    barRow.append(label, track, value);
                    simChartList.appendChild(barRow);
                });
            }

            if (simDisplayInfo) {
                simDisplayInfo.textContent = total === 0
                    ? "Menampilkan 0 dokumen"
                    : `Menampilkan ${start + 1}–${start + slice.length} dari ${total} dokumen`;
            }

            renderPagination({
                container: simPaginationControls,
                summaryEl: simPageSummary,
                page: simPage,
                totalItems: total,
                pageSize: SIM_PAGE_SIZE,
                onPageChange: (nextPage) => {
                    simPage = nextPage;
                    renderSimilarityView();
                },
            });
        };

        document.querySelectorAll("[data-sim-scope]").forEach((btn) => {
            btn.addEventListener("click", () => {
                simScope = btn.dataset.simScope || "relevant";
                simPage = 1;
                document.querySelectorAll("[data-sim-scope]").forEach((b) => {
                    b.classList.toggle("is-active", b === btn);
                });
                renderSimilarityView();
            });
        });

        renderSimilarityView();
    }

    const collectionDocs = readJsonScript("collectionData", []);
    const colSearchInput = document.getElementById("collectionSearchInput");
    const colSortSelect = document.getElementById("collectionSortSelect");
    const colList = document.getElementById("collectionList");
    const colDisplayInfo = document.getElementById("collectionDisplayInfo");
    const colPageSummary = document.getElementById("collectionPageSummary");
    const colPaginationControls = document.getElementById("collectionPaginationControls");

    if (colList && collectionDocs.length) {
        const COL_PAGE_SIZE = 15;
        let colFormat = "all";
        let colSort = "name-asc";
        let colKeyword = "";
        let colPage = 1;

        const renderCollection = () => {
            const filtered = collectionDocs.filter((doc) => {
                const matchFmt = colFormat === "all" || doc.folder === colFormat;
                const matchName = !colKeyword || doc.name.toLowerCase().includes(colKeyword);
                return matchFmt && matchName;
            });

            filtered.sort((a, b) => {
                const cmp = a.name.localeCompare(b.name, "id", { sensitivity: "base" });
                return colSort === "name-desc" ? -cmp : cmp;
            });

            const total = filtered.length;
            const totalPages = Math.max(1, Math.ceil(total / COL_PAGE_SIZE));
            colPage = Math.min(Math.max(1, colPage), totalPages);
            const start = (colPage - 1) * COL_PAGE_SIZE;
            const slice = filtered.slice(start, start + COL_PAGE_SIZE);

            colList.innerHTML = "";
            if (!slice.length) {
                const emptyRow = createEl(
                    "div",
                    "collection-empty-row",
                    "Tidak ada dokumen yang cocok dengan filter pencarian."
                );
                colList.appendChild(emptyRow);
            } else {
                slice.forEach((doc, idx) => {
                    const row = createEl("article", "collection-row-card");
                    row.setAttribute("role", "listitem");

                    const rowNumber = String(start + idx + 1).padStart(2, "0");
                    const noEl = createEl("span", "collection-row-no num-font", rowNumber);

                    const docEl = createEl("div", "collection-row-doc");
                    docEl.appendChild(createEl("span", "collection-row-name", doc.name));
                    docEl.appendChild(createEl("span", "collection-row-path", doc.relative_path));

                    const sizeEl = createEl("span", "collection-row-size num-font", doc.size_label);

                    const fmtWrap = createEl("span", "collection-row-format");
                    fmtWrap.appendChild(
                        createEl("span", `format-badge format-${doc.format.toLowerCase()}`, doc.format)
                    );

                    const actWrap = createEl("div", "collection-row-action");
                    const openBtn = createEl("a", "btn btn-navy btn-sm", "Buka Dokumen");
                    openBtn.href = buildDetailUrl(doc.relative_path, activeQuery, "collection");
                    actWrap.appendChild(openBtn);

                    row.append(noEl, docEl, sizeEl, fmtWrap, actWrap);
                    colList.appendChild(row);
                });
            }

            if (colDisplayInfo) {
                colDisplayInfo.textContent = total === 0
                    ? "Menampilkan 0 dari 0 dokumen"
                    : `Menampilkan ${start + 1}–${start + slice.length} dari ${total} dokumen`;
            }

            renderPagination({
                container: colPaginationControls,
                summaryEl: colPageSummary,
                page: colPage,
                totalItems: total,
                pageSize: COL_PAGE_SIZE,
                onPageChange: (nextPage) => {
                    colPage = nextPage;
                    renderCollection();
                },
            });
        };

        colSearchInput?.addEventListener("input", () => {
            colKeyword = colSearchInput.value.trim().toLowerCase();
            colPage = 1;
            renderCollection();
        });

        colSortSelect?.addEventListener("change", () => {
            colSort = colSortSelect.value || "name-asc";
            colPage = 1;
            renderCollection();
        });

        document.querySelectorAll("[data-col-format]").forEach((btn) => {
            btn.addEventListener("click", () => {
                colFormat = btn.dataset.colFormat || "all";
                colPage = 1;
                document.querySelectorAll("[data-col-format]").forEach((b) => {
                    b.classList.toggle("is-active", b === btn);
                });
                renderCollection();
            });
        });

        renderCollection();
    }
})();
