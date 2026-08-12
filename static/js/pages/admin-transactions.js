(() => {
    const filters = [...document.querySelectorAll("[data-transaction-filter]")];
    const rows = [...document.querySelectorAll("[data-transaction-row]")];
    const search = document.querySelector("[data-transaction-search]");
    const noResult = document.querySelector("[data-transaction-no-result]");
    let activeFilter = "all";

    const applyFilter = () => {
        const term = (search?.value || "").trim().toLowerCase();
        let visible = 0;
        rows.forEach((row) => {
            const matchesFilter = activeFilter === "all" || row.dataset.status === activeFilter;
            const matchesSearch = !term || (row.dataset.searchText || "").toLowerCase().includes(term);
            row.hidden = !(matchesFilter && matchesSearch);
            if (!row.hidden) visible += 1;
        });
        if (noResult) noResult.hidden = visible > 0 || rows.length === 0;
    };

    filters.forEach((button) => button.addEventListener("click", () => {
        activeFilter = button.dataset.transactionFilter || "all";
        filters.forEach((item) => item.classList.toggle("is-active", item === button));
        applyFilter();
    }));
    search?.addEventListener("input", applyFilter);

    document.querySelectorAll("[data-admin-decision]").forEach((button) => {
        button.addEventListener("click", (event) => {
            const action = button.dataset.adminDecision || "memproses transaksi ini";
            if (!window.confirm(`Yakin ingin ${action}? Status akses peserta akan langsung diperbarui.`)) {
                event.preventDefault();
            }
        });
    });
})();
