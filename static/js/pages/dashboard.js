(() => {
    const filterButtons = [...document.querySelectorAll('[data-purchase-filter]')];
    const purchaseRows = [...document.querySelectorAll('[data-purchase-row]')];
    const noResult = document.querySelector('[data-no-purchase]');

    filterButtons.forEach((button) => {
        button.addEventListener('click', () => {
            const filter = button.dataset.purchaseFilter;
            let visibleRows = 0;

            purchaseRows.forEach((row) => {
                const visible = filter === 'all' || row.dataset.state === filter;
                row.hidden = !visible;
                if (visible) visibleRows += 1;
            });

            filterButtons.forEach((item) => item.classList.toggle('is-active', item === button));
            if (noResult) noResult.hidden = visibleRows > 0 || purchaseRows.length === 0;
        });
    });
})();
