document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("searchInput");
    const searchBtn = document.getElementById("searchBtn");
    const clearBtn = document.getElementById("clearBtn");
    const sampleChips = document.querySelectorAll(".sample-chip");
    const btnBrowseAllMrs = document.getElementById("btnBrowseAllMrs");

    // Views & States
    const welcomeState = document.getElementById("welcomeState");
    const loadingState = document.getElementById("loadingState");
    const errorState = document.getElementById("errorState");
    const allMrsView = document.getElementById("allMrsView");
    const mrView = document.getElementById("mrView");
    const tagCardView = document.getElementById("tagCardView");

    // All MRs Directory Elements
    const allMrsCountBadge = document.getElementById("allMrsCountBadge");
    const allMrsFilterInput = document.getElementById("allMrsFilterInput");
    const allMrsTableBody = document.getElementById("allMrsTableBody");

    // MR View Elements
    const mrTitleNumber = document.getElementById("mrTitleNumber");
    const mrTagCountBadge = document.getElementById("mrTagCountBadge");
    const mrTagsTableBody = document.getElementById("mrTagsTableBody");
    const mrPortalBtn = document.getElementById("mrPortalBtn");
    const mrBreadcrumbAllBtn = document.getElementById("mrBreadcrumbAllBtn");

    // Tag View Elements
    const tagBreadcrumbAllBtn = document.getElementById("tagBreadcrumbAllBtn");
    const tagCaBadge = document.getElementById("tagCaBadge");
    const tagUnitBadge = document.getElementById("tagUnitBadge");
    const tagNumberHeader = document.getElementById("tagNumberHeader");
    const tagNameHeader = document.getElementById("tagNameHeader");
    const tagMrLinkBtn = document.getElementById("tagMrLinkBtn");

    const dimLength = document.getElementById("dimLength");
    const dimWidth = document.getElementById("dimWidth");
    const dimHeight = document.getElementById("dimHeight");
    const dimDiameter = document.getElementById("dimDiameter");

    const weightUnitVal = document.getElementById("weightUnitVal");
    const weightTotalVal = document.getElementById("weightTotalVal");

    // Assai Pop-up Action Elements
    const assaiMrQueryText = document.getElementById("assaiMrQueryText");
    const openMrTabBtn = document.getElementById("openMrTabBtn");
    const btnPopupMr = document.getElementById("btnPopupMr");
    const btnCopyMr = document.getElementById("btnCopyMr");

    const assaiTagQueryText = document.getElementById("assaiTagQueryText");
    const openTagTabBtn = document.getElementById("openTagTabBtn");
    const btnPopupTag = document.getElementById("btnPopupTag");
    const btnCopyTag = document.getElementById("btnCopyTag");

    const portalPbiBtn = document.getElementById("portalPbiBtn");

    // Current state variables
    let currentAssaiMrUrl = "";
    let currentAssaiTagUrl = "";
    let currentMrCodeStr = "";
    let currentTagCodeStr = "";
    let currentMrNumber = "";
    let cachedMrsList = [];

    // Helper functions for Project Portal & Power BI URLs with $filter parameter
    function getPortalDocCode(mrNumber) {
        if (!mrNumber) return "";
        let doc = String(mrNumber).trim();
        if (doc.toUpperCase().startsWith("4503-")) {
            doc = doc.substring(5);
        }
        return doc;
    }

    function getPortalFilteredUrl(mrNumber) {
        const doc = getPortalDocCode(mrNumber);
        if (!doc) return "https://project-portal.silleno.kz/SPC/default.aspx?xml=scmo&page=M000";
        return `https://project-portal.silleno.kz/SPC/MainPage/MainPage_OZH_gd.html?doc=${encodeURIComponent(doc)}`;
    }

    function getPbiFilteredUrl(mrNumber) {
        const doc = getPortalDocCode(mrNumber);
        const base = "http://prdtst-bi-01:80/powerbi/?id=090d8531-0a2f-40cf-a9d7-9cf2518e5605&formatLocale=ru-RU";
        if (!doc) return base;
        return `${base}&$filter=mr/final_code eq '${encodeURIComponent(doc)}'`;
    }

    // Popup window helpers
    function openMrPopup() {
        if (!currentAssaiMrUrl) return;
        const w = Math.min(1150, window.screen.availWidth - 60);
        const h = Math.min(880, window.screen.availHeight - 60);
        window.open(currentAssaiMrUrl, "Assai_MR_Query", `width=${w},height=${h},left=60,top=60,resizable=yes,scrollbars=yes`);
    }

    function openTagPopup() {
        if (!currentAssaiTagUrl) return;
        const w = Math.min(1150, window.screen.availWidth - 60);
        const h = Math.min(880, window.screen.availHeight - 60);
        window.open(currentAssaiTagUrl, "Assai_Tag_Query", `width=${w},height=${h},left=140,top=80,resizable=yes,scrollbars=yes`);
    }

    // Corporate login launcher
    const btnQuickLogin = document.getElementById("btnQuickLogin");
    const btnWelcomeLogin = document.getElementById("btnWelcomeLogin");

    function openCorporateLogins() {
        window.open("https://assai.silleno.kz/AWSilleno/login.aweb", "_blank");
        window.open("http://project-portal.silleno.kz/SPC/anmelden.aspx?url=http%3a%2f%2fproject-portal.silleno.kz%2fSPC%2fdefault.aspx%3fxml%3dscmo%26page%3dM000", "_blank");
    }

    if (btnQuickLogin) btnQuickLogin.addEventListener("click", openCorporateLogins);
    if (btnWelcomeLogin) btnWelcomeLogin.addEventListener("click", openCorporateLogins);

    btnPopupMr.addEventListener("click", openMrPopup);
    btnPopupTag.addEventListener("click", openTagPopup);

    openMrTabBtn.addEventListener("click", (e) => {
        if (!currentAssaiMrUrl) {
            e.preventDefault();
            return;
        }
    });

    openTagTabBtn.addEventListener("click", (e) => {
        if (!currentAssaiTagUrl) {
            e.preventDefault();
            return;
        }
    });

    function safeCopyToClipboard(text) {
        if (!text) return;
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            navigator.clipboard.writeText(text).catch(() => {});
        } else {
            try {
                const textArea = document.createElement("textarea");
                textArea.value = text;
                textArea.style.position = "fixed";
                textArea.style.opacity = "0";
                textArea.style.left = "-9999px";
                document.body.appendChild(textArea);
                textArea.focus();
                textArea.select();
                document.execCommand("copy");
                document.body.removeChild(textArea);
            } catch (e) {}
        }
    }

    // Copy to clipboard helpers
    btnCopyMr.addEventListener("click", () => {
        if (currentMrCodeStr) {
            safeCopyToClipboard(currentMrCodeStr);
            const originalText = btnCopyMr.textContent;
            btnCopyMr.textContent = "Copied!";
            setTimeout(() => { btnCopyMr.textContent = originalText; }, 1500);
        }
    });

    btnCopyTag.addEventListener("click", () => {
        if (currentTagCodeStr) {
            safeCopyToClipboard(currentTagCodeStr);
            const originalText = btnCopyTag.textContent;
            btnCopyTag.textContent = "Copied!";
            setTimeout(() => { btnCopyTag.textContent = originalText; }, 1500);
        }
    });

    // Navigation & Breadcrumbs
    btnBrowseAllMrs.addEventListener("click", loadAllMrs);
    mrBreadcrumbAllBtn.addEventListener("click", loadAllMrs);
    tagBreadcrumbAllBtn.addEventListener("click", loadAllMrs);

    // Search Handlers
    searchInput.addEventListener("input", () => {
        if (searchInput.value.trim().length > 0) {
            clearBtn.classList.remove("hidden");
        } else {
            clearBtn.classList.add("hidden");
        }
    });

    clearBtn.addEventListener("click", () => {
        searchInput.value = "";
        clearBtn.classList.add("hidden");
        showState(welcomeState);
        searchInput.focus();
    });

    searchBtn.addEventListener("click", () => {
        performSearch(searchInput.value);
    });

    searchInput.addEventListener("keypress", (e) => {
        if (e.key === "Enter") {
            performSearch(searchInput.value);
        }
    });

    sampleChips.forEach(chip => {
        chip.addEventListener("click", () => {
            const query = chip.dataset.query;
            searchInput.value = query;
            clearBtn.classList.remove("hidden");
            performSearch(query);
        });
    });

    // Filter input for All MRs directory
    allMrsFilterInput.addEventListener("input", () => {
        const q = allMrsFilterInput.value.toLowerCase().trim();
        if (!q) {
            renderAllMrsRows(cachedMrsList);
            return;
        }
        const filtered = cachedMrsList.filter(item => 
            item.mr_number.toLowerCase().includes(q) ||
            (item.sample_equipment && item.sample_equipment.toLowerCase().includes(q)) ||
            (item.unit && item.unit.toLowerCase().includes(q)) ||
            (item.ca && item.ca.toLowerCase().includes(q))
        );
        renderAllMrsRows(filtered);
    });

    function openPbiReport(mr) {
        let targetMr = mr || currentMrNumber;
        if (!targetMr || targetMr === "N/A") {
            if (tagMrLinkBtn && tagMrLinkBtn.textContent.trim()) targetMr = tagMrLinkBtn.textContent.trim();
            else if (mrTitleNumber && mrTitleNumber.textContent.trim()) targetMr = mrTitleNumber.textContent.trim();
            else if (searchInput && searchInput.value.trim()) targetMr = searchInput.value.trim();
        }
        if (!targetMr || targetMr === "N/A") return;
        const doc = getPortalDocCode(targetMr);
        if (doc) {
            safeCopyToClipboard(doc);
        }
        const url = getPbiFilteredUrl(targetMr);
        window.open(url, "_blank");
    }

    // Power BI Open Handler for MR View header button
    mrPortalBtn.addEventListener("click", () => {
        openPbiReport(currentMrNumber);
    });

    if (portalPbiBtn) {
        portalPbiBtn.addEventListener("click", (e) => {
            e.preventDefault();
            openPbiReport(currentMrNumber);
        });
    }

    function showState(targetState) {
        welcomeState.classList.add("hidden");
        loadingState.classList.add("hidden");
        errorState.classList.add("hidden");
        allMrsView.classList.add("hidden");
        mrView.classList.add("hidden");
        tagCardView.classList.add("hidden");

        targetState.classList.remove("hidden");
    }

    function showError(title, message) {
        document.getElementById("errorTitle").textContent = title;
        document.getElementById("errorMessage").textContent = message;
        showState(errorState);
    }

    async function loadAllMrs() {
        showState(loadingState);
        try {
            if (cachedMrsList.length === 0) {
                const res = await fetch("/api/all-mrs");
                const data = await res.json();
                cachedMrsList = data.mrs || [];
            }
            renderAllMrsView(cachedMrsList);
        } catch (err) {
            showError("Error Loading MRs", err.message);
        }
    }

    function renderAllMrsView(mrsList) {
        allMrsCountBadge.textContent = `${mrsList.length} MRs Total`;
        allMrsFilterInput.value = "";
        renderAllMrsRows(mrsList);
        showState(allMrsView);
    }

    function renderAllMrsRows(mrs) {
        allMrsTableBody.innerHTML = "";
        if (mrs.length === 0) {
            allMrsTableBody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:15px; color:#888;">No Material Requisitions matched your filter.</td></tr>`;
            return;
        }

        mrs.forEach(item => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><span class="tag-code">${escapeHtml(item.mr_number)}</span></td>
                <td><span class="tag-name">${escapeHtml(item.sample_equipment || 'N/A')}</span></td>
                <td>${escapeHtml(item.unit || 'N/A')}</td>
                <td>${escapeHtml(item.ca || 'N/A')}</td>
                <td><strong>${item.tag_count} Tag${item.tag_count === 1 ? '' : 's'}</strong></td>
                <td>
                    <button class="view-tag-btn">View Tags &rarr;</button>
                </td>
            `;
            tr.addEventListener("click", () => {
                loadMrView(item.mr_number);
            });
            allMrsTableBody.appendChild(tr);
        });
    }

    async function performSearch(query) {
        const q = query.trim();
        if (!q) return;

        showState(loadingState);

        try {
            const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
            const data = await res.json();

            if (data.type === "tag") {
                loadTagCard(data.data.tag);
            } else if (data.type === "mr") {
                renderMrView(data.mr_number, data.tags);
            } else if (data.type === "tag_list") {
                renderMrView(`Search Results for '${q}'`, data.tags);
            } else {
                showError("No Results Found", data.message || `No records found matching '${q}'`);
            }
        } catch (err) {
            showError("Network / Server Error", `Failed to fetch search results: ${err.message}`);
        }
    }

    async function loadTagCard(tagId) {
        showState(loadingState);
        try {
            const res = await fetch(`/api/tag/${encodeURIComponent(tagId)}`);
            const json = await res.json();

            if (json.status === "success") {
                renderTagCard(json.data, json.assai_mr_url, json.assai_tag_url);
            } else {
                showError("Tag Not Found", json.message || `Tag ${tagId} not found`);
            }
        } catch (err) {
            showError("Error Loading Tag", err.message);
        }
    }

    async function loadMrView(mrId) {
        showState(loadingState);
        try {
            const res = await fetch(`/api/mr/${encodeURIComponent(mrId)}`);
            const json = await res.json();

            if (json.status === "success") {
                renderMrView(json.mr_number, json.tags);
            } else {
                showError("MR Not Found", json.message || `Material Requisition ${mrId} not found`);
            }
        } catch (err) {
            showError("Error Loading MR", err.message);
        }
    }

    function renderMrView(mrNumber, tags) {
        mrTitleNumber.textContent = mrNumber;
        mrTagCountBadge.textContent = `${tags.length} Tag${tags.length === 1 ? '' : 's'} Contained`;

        // Store MR number for portal button
        currentMrNumber = mrNumber;

        mrTagsTableBody.innerHTML = "";
        tags.forEach(item => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><span class="tag-code">${escapeHtml(item.tag)}</span></td>
                <td><span class="tag-name">${escapeHtml(item.name || 'N/A')}</span></td>
                <td>${escapeHtml(item.unit || 'N/A')}</td>
                <td>${escapeHtml(item.ca || 'N/A')}</td>
                <td>
                    <button class="view-tag-btn">View Specs &rarr;</button>
                </td>
            `;

            tr.addEventListener("click", () => {
                loadTagCard(item.tag);
            });

            mrTagsTableBody.appendChild(tr);
        });

        showState(mrView);
    }

    function formatWeightKg(val) {
        if (!val || val === "N/A" || val === "-" || String(val).trim() === "") return "N/A";
        const s = String(val).trim();
        if (s.toLowerCase().includes("kg")) return s;
        return `${s} kg`;
    }

    function renderTagCard(data, assaiMrUrl, assaiTagUrl) {
        // Tag header details
        tagNumberHeader.textContent = data.tag;
        tagNameHeader.textContent = data.name || "Equipment Details";
        
        tagCaBadge.textContent = `CA: ${data.ca || 'N/A'}`;
        tagUnitBadge.textContent = `UNIT: ${data.unit || 'N/A'}`;

        // Store MR for portal button and breadcrumb tree
        currentMrNumber = data.mr || "";

        if (data.mr) {
            tagMrLinkBtn.textContent = data.mr;
            tagMrLinkBtn.onclick = () => loadMrView(data.mr);
        } else {
            tagMrLinkBtn.textContent = "N/A";
            tagMrLinkBtn.onclick = null;
        }

        dimLength.textContent = data.dimensions.length || "N/A";
        dimWidth.textContent = data.dimensions.width || "N/A";
        dimHeight.textContent = data.dimensions.height || "N/A";
        dimDiameter.textContent = data.dimensions.diameter || "N/A";

        weightUnitVal.textContent = formatWeightKg(data.weights.unit_weight);
        weightTotalVal.textContent = formatWeightKg(data.weights.total_weight);

        // Construct Assai URLs
        const mrQueryTerm = data.mr || "";
        const tagQueryTerm = data.tag || "";

        currentMrCodeStr = mrQueryTerm;
        currentTagCodeStr = tagQueryTerm;

        const mrUrl = assaiMrUrl || (mrQueryTerm ? `https://assai.silleno.kz/AWSilleno/forward.aweb?page=root/body&subclass_type=DES_DOC&qsEntity=DOCS&qsStr=${encodeURIComponent(mrQueryTerm)}` : "");
        const tagUrl = assaiTagUrl || (tagQueryTerm ? `https://assai.silleno.kz/AWSilleno/forward.aweb?page=root/body&subclass_type=DES_DOC&qsEntity=DOCS&qsStr=${encodeURIComponent(tagQueryTerm)}` : "");

        currentAssaiMrUrl = mrUrl;
        currentAssaiTagUrl = tagUrl;

        // Card 1: MR Query Setup
        if (mrQueryTerm) {
            assaiMrQueryText.textContent = mrQueryTerm;
            openMrTabBtn.href = mrUrl;
            openMrTabBtn.classList.remove("disabled");
            btnPopupMr.disabled = false;
        } else {
            assaiMrQueryText.textContent = "No MR Assigned";
            openMrTabBtn.href = "#";
            openMrTabBtn.classList.add("disabled");
            btnPopupMr.disabled = true;
        }

        // Card 2: Tag Query Setup
        if (tagQueryTerm) {
            assaiTagQueryText.textContent = tagQueryTerm;
            openTagTabBtn.href = tagUrl;
            openTagTabBtn.classList.remove("disabled");
            btnPopupTag.disabled = false;
        } else {
            assaiTagQueryText.textContent = "No Tag Provided";
            openTagTabBtn.href = "#";
            openTagTabBtn.classList.add("disabled");
            btnPopupTag.disabled = true;
        }

        // Power BI link setup
        const pbiUrl = getPbiFilteredUrl(currentMrNumber);
        if (portalPbiBtn) {
            portalPbiBtn.href = pbiUrl;
        }

        showState(tagCardView);
    }

    function escapeHtml(str) {
        if (!str) return '';
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
