(() => {
    const searchInput = document.querySelector('[data-course-search]');
    const searchClear = document.querySelector('[data-search-clear]');
    const filterButtons = [...document.querySelectorAll('[data-course-filter]')];
    const courseCards = [...document.querySelectorAll('[data-course-card]')];
    const noResults = document.querySelector('[data-no-course-result]');
    const resetButton = document.querySelector('[data-reset-courses]');
    const searchContainer = searchInput?.closest('.catalog-search');
    let activeCategory = 'all';

    const normalize = (value) => (value || '').toLocaleLowerCase('id-ID').trim();

    const updateCatalog = () => {
        const query = normalize(searchInput?.value);
        let visibleCount = 0;

        courseCards.forEach((card) => {
            const categoryMatches = activeCategory === 'all'
                || (activeCategory === 'owned' && card.dataset.courseOwned === 'true')
                || normalize(card.dataset.category) === activeCategory;
            const contentMatches = !query || normalize(card.dataset.courseSearchable).includes(query);
            const visible = categoryMatches && contentMatches;
            card.hidden = !visible;
            if (visible) visibleCount += 1;
        });

        if (searchContainer) searchContainer.classList.toggle('has-value', Boolean(searchInput?.value));
        if (noResults) noResults.hidden = visibleCount !== 0 || courseCards.length === 0;
    };

    filterButtons.forEach((button) => {
        button.addEventListener('click', () => {
            activeCategory = normalize(button.dataset.courseFilter);
            filterButtons.forEach((item) => item.classList.toggle('is-active', item === button));
            updateCatalog();
        });
    });

    searchInput?.addEventListener('input', updateCatalog);
    searchClear?.addEventListener('click', () => {
        if (!searchInput) return;
        searchInput.value = '';
        searchInput.focus();
        updateCatalog();
    });

    resetButton?.addEventListener('click', () => {
        activeCategory = 'all';
        if (searchInput) searchInput.value = '';
        filterButtons.forEach((button) => button.classList.toggle('is-active', normalize(button.dataset.courseFilter) === 'all'));
        updateCatalog();
    });

    document.querySelectorAll('[data-delete-course]').forEach((button) => {
        button.addEventListener('click', (event) => {
            if (window.confirm('Hapus kelas ini dari katalog? Tindakan ini tidak dapat dibatalkan.')) return;
            event.preventDefault();
        });
    });

    updateCatalog();
})();
