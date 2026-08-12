(() => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const createForm = document.querySelector('[data-create-post]');
    const composerInput = document.querySelector('[data-compose-input]');
    const composerCount = document.querySelector('[data-compose-count]');
    const createButton = document.querySelector('[data-create-submit]');
    const composerMessage = document.querySelector('[data-compose-message]');
    const postFeed = document.querySelector('[data-post-feed]');

    const showComposerMessage = (message = '') => {
        if (!composerMessage) return;
        composerMessage.textContent = message;
        composerMessage.hidden = !message;
    };

    const updateComposer = () => {
        if (!composerInput) return;
        const length = composerInput.value.length;
        if (composerCount) composerCount.textContent = String(length);
        if (createButton) createButton.disabled = !composerInput.value.trim();
        if (length) showComposerMessage('');
    };

    composerInput?.addEventListener('input', updateComposer);
    updateComposer();

    document.querySelectorAll('[data-focus-composer]').forEach((button) => {
        button.addEventListener('click', () => {
            createForm?.scrollIntoView({ behavior: prefersReducedMotion ? 'auto' : 'smooth', block: 'center' });
            window.setTimeout(() => composerInput?.focus(), prefersReducedMotion ? 0 : 350);
        });
    });

    createForm?.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!composerInput?.value.trim()) return;

        createButton.disabled = true;
        showComposerMessage('');
        try {
            const response = await fetch(createForm.action, { method: 'POST', body: new FormData(createForm) });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.msg || 'Postingan belum dapat dibagikan.');
            window.location.reload();
        } catch (error) {
            showComposerMessage(error.message || 'Postingan belum dapat dibagikan. Silakan coba lagi.');
            updateComposer();
        }
    });

    document.querySelectorAll('[data-like-button]').forEach((button) => {
        button.addEventListener('click', async () => {
            if (button.disabled) return;
            button.disabled = true;
            const card = button.closest('[data-post-card]');
            try {
                const data = new URLSearchParams({ post_id: button.dataset.postId });
                const response = await fetch('/like', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' }, body: data });
                const result = await response.json();
                if (!response.ok || !result.success) throw new Error(result.msg || 'Like belum dapat diperbarui.');

                button.classList.toggle('is-liked', result.is_liked);
                button.setAttribute('aria-pressed', String(result.is_liked));
                const icon = button.querySelector('i');
                icon?.classList.toggle('fa-solid', result.is_liked);
                icon?.classList.toggle('fa-regular', !result.is_liked);
                card?.querySelector('[data-like-count]')?.replaceChildren(document.createTextNode(String(result.likes)));
                if (card) card.dataset.likes = String(result.likes);
            } catch (error) {
                window.alert(error.message || 'Like belum dapat diperbarui.');
            } finally {
                button.disabled = false;
            }
        });
    });

    document.querySelectorAll('[data-comments-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const panel = document.querySelector(`#comments-${button.dataset.postId}`);
            if (!panel) return;
            const isOpening = panel.hidden;
            panel.hidden = !isOpening;
            button.setAttribute('aria-expanded', String(isOpening));
            if (isOpening) panel.querySelector('textarea')?.focus();
        });
    });

    const staticImage = (path) => {
        const cleanPath = String(path || 'profile_pics/profile_placeholder.png')
            .replace(/^\/+/, '')
            .replace(/^static\//, '');
        return `/static/${cleanPath}`;
    };

    const appendComment = (form, comment) => {
        const panel = form.closest('[data-comments-panel]');
        const list = panel?.querySelector('[data-comment-list]');
        const card = form.closest('[data-post-card]');
        if (!panel || !list || !card) return;

        list.querySelector('[data-comments-empty]')?.remove();
        const commentCard = document.createElement('article');
        commentCard.className = 'comment-card';

        const avatar = document.createElement('img');
        avatar.src = staticImage(comment.foto_profil);
        avatar.alt = `Foto profil ${comment.username || 'anggota'}`;

        const body = document.createElement('div');
        const header = document.createElement('header');
        const author = document.createElement('a');
        author.href = `/profil/${encodeURIComponent(comment.username || '')}`;
        author.textContent = comment.username || 'Anggota';
        const date = document.createElement('span');
        date.textContent = comment.post_data || 'Baru saja';
        const content = document.createElement('p');
        content.textContent = comment.konten || '';

        header.append(author, date);
        body.append(header, content);
        commentCard.append(avatar, body);
        list.append(commentCard);

        const count = list.querySelectorAll('.comment-card').length;
        const countLabel = card.querySelector('[data-comment-count]');
        if (countLabel) countLabel.textContent = `${count} komentar`;
    };

    document.querySelectorAll('[data-comment-form]').forEach((form) => {
        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            const input = form.querySelector('textarea');
            const submitButton = form.querySelector('button[type="submit"]');
            if (!input?.value.trim()) return;

            submitButton.disabled = true;
            try {
                const data = new FormData(form);
                data.set('post_id', form.dataset.postId);
                const response = await fetch(form.action, { method: 'POST', body: data });
                const result = await response.json();
                if (!response.ok || !result.success) throw new Error(result.msg || 'Komentar belum dapat dikirim.');
                appendComment(form, result.comment);
                input.value = '';
            } catch (error) {
                window.alert(error.message || 'Komentar belum dapat dikirim.');
            } finally {
                submitButton.disabled = false;
            }
        });
    });

    document.querySelectorAll('[data-show-more-comments]').forEach((button) => {
        button.addEventListener('click', () => {
            const panel = button.closest('[data-comments-panel]');
            const currentlyExpanded = button.dataset.expanded === 'true';
            panel?.querySelectorAll('.comment-card.is-extra').forEach((comment) => { comment.hidden = currentlyExpanded; });
            button.dataset.expanded = String(!currentlyExpanded);
            button.textContent = currentlyExpanded ? 'Tampilkan semua komentar' : 'Sembunyikan komentar tambahan';
        });
    });

    const sortButtons = [...document.querySelectorAll('[data-feed-sort]')];
    sortButtons.forEach((button) => {
        button.addEventListener('click', () => {
            if (!postFeed) return;
            const sortBy = button.dataset.feedSort;
            const cards = [...postFeed.querySelectorAll('[data-post-card]')];
            cards.sort((first, second) => {
                const firstValue = Number(first.dataset[sortBy === 'popular' ? 'likes' : 'timestamp']) || 0;
                const secondValue = Number(second.dataset[sortBy === 'popular' ? 'likes' : 'timestamp']) || 0;
                return secondValue - firstValue;
            });
            cards.forEach((card) => postFeed.append(card));
            sortButtons.forEach((item) => item.classList.toggle('is-active', item === button));
        });
    });
})();
