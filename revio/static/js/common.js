(() => {
    const navToggleBtn = document.getElementById("navToggleBtn");
    const siteNav = document.getElementById("siteNav");

    if (navToggleBtn && siteNav) {
        navToggleBtn.addEventListener("click", () => {
            const isOpen = siteNav.classList.toggle("is-open");
            navToggleBtn.setAttribute("aria-expanded", String(isOpen));
        });

        siteNav.querySelectorAll("a").forEach((link) => {
            link.addEventListener("click", () => {
                siteNav.classList.remove("is-open");
                navToggleBtn.setAttribute("aria-expanded", "false");
            });
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && siteNav.classList.contains("is-open")) {
                siteNav.classList.remove("is-open");
                navToggleBtn.setAttribute("aria-expanded", "false");
                navToggleBtn.focus();
            }
        });
    }

    const navLinks = Array.from(document.querySelectorAll("[data-nav-section]"));
    const sections = navLinks
        .map((link) => document.getElementById(link.dataset.navSection))
        .filter(Boolean);

    if (navLinks.length && sections.length && "IntersectionObserver" in window) {
        const setActiveNav = (sectionId) => {
            navLinks.forEach((link) => {
                link.classList.toggle("is-active", link.dataset.navSection === sectionId);
            });
        };

        const observer = new IntersectionObserver(
            (entries) => {
                const visible = entries
                    .filter((entry) => entry.isIntersecting)
                    .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
                if (visible.length > 0) {
                    setActiveNav(visible[0].target.id);
                }
            },
            {
                rootMargin: "-20% 0px -55% 0px",
                threshold: [0.1, 0.3, 0.6],
            }
        );

        sections.forEach((section) => observer.observe(section));
        navLinks.forEach((link) => {
            link.addEventListener("click", () => setActiveNav(link.dataset.navSection));
        });
    }
})();

window.RevioUI = {
    formatDec(value, decimals = 4) {
        const num = Number(value);
        if (!Number.isFinite(num)) return "";
        return num.toFixed(decimals).replace(".", ",");
    },

    createEl(tag, className, textContent) {
        const el = document.createElement(tag);
        if (className) el.className = className;
        if (textContent !== undefined && textContent !== null) {
            el.textContent = String(textContent);
        }
        return el;
    },

    renderPagination({ container, summaryEl, page, totalItems, pageSize, onPageChange }) {
        if (!container) return;
        const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
        const currentPage = Math.min(Math.max(1, page), totalPages);
        if (summaryEl) {
            summaryEl.textContent = `Halaman ${currentPage} dari ${totalPages}`;
        }

        container.innerHTML = "";
        if (totalPages <= 1) return;

        const addButton = (label, targetPage, { disabled = false, active = false } = {}) => {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = `page-btn${active ? " is-active" : ""}`;
            btn.textContent = label;
            btn.disabled = disabled;
            if (!disabled && !active) {
                btn.addEventListener("click", () => onPageChange(targetPage));
            }
            container.appendChild(btn);
        };

        addButton("Sebelumnya", currentPage - 1, { disabled: currentPage <= 1 });

        const pages = new Set([1, totalPages, currentPage, currentPage - 1, currentPage + 1]);
        const sortedPages = Array.from(pages)
            .filter((p) => p >= 1 && p <= totalPages)
            .sort((a, b) => a - b);

        let previous = 0;
        sortedPages.forEach((p) => {
            if (p - previous > 1) {
                const dots = document.createElement("span");
                dots.className = "toolbar-info";
                dots.textContent = "…";
                dots.style.padding = "0 4px";
                container.appendChild(dots);
            }
            addButton(String(p), p, { active: p === currentPage });
            previous = p;
        });

        addButton("Berikutnya", currentPage + 1, { disabled: currentPage >= totalPages });
    },
};
