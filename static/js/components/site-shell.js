(() => {
    const header = document.querySelector('[data-site-header]');
    const navToggle = document.querySelector('[data-nav-toggle]');
    const siteNav = document.querySelector('[data-site-nav]');
    const accountToggle = document.querySelector('[data-account-toggle]');
    const accountMenu = document.querySelector('.account-menu');

    const updateHeader = () => {
        if (header) header.classList.toggle('is-scrolled', window.scrollY > 18);
    };
    updateHeader();
    window.addEventListener('scroll', updateHeader, { passive: true });

    if (navToggle && siteNav) {
        navToggle.addEventListener('click', () => {
            const isOpen = siteNav.classList.toggle('is-open');
            navToggle.classList.toggle('is-open', isOpen);
            navToggle.setAttribute('aria-expanded', String(isOpen));
        });
        siteNav.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
            siteNav.classList.remove('is-open');
            navToggle.classList.remove('is-open');
            navToggle.setAttribute('aria-expanded', 'false');
        }));
    }

    if (accountToggle && accountMenu) {
        accountToggle.addEventListener('click', (event) => {
            event.stopPropagation();
            const isOpen = accountMenu.classList.toggle('is-open');
            accountToggle.setAttribute('aria-expanded', String(isOpen));
        });
        document.addEventListener('click', (event) => {
            if (!accountMenu.contains(event.target)) {
                accountMenu.classList.remove('is-open');
                accountToggle.setAttribute('aria-expanded', 'false');
            }
        });
    }

    document.querySelectorAll('[data-logout]').forEach((button) => button.addEventListener('click', () => {
        document.cookie = 'mytoken=; Max-Age=0; path=/; SameSite=Lax';
        window.location.assign('/login');
    }));
})();
