(() => {
    const form = document.querySelector('[data-contact-form]');
    if (!form) return;

    const submitButton = form.querySelector('[data-contact-submit]');
    const buttonLabel = submitButton?.querySelector('span');
    const status = form.querySelector('[data-contact-status]');
    const nameField = form.elements.namedItem('nama_lengkap');
    const emailField = form.elements.namedItem('email');
    const messageField = form.querySelector('[data-contact-message]');
    const topicInput = form.querySelector('[data-contact-topic-input]');
    const topicButtons = [...document.querySelectorAll('[data-contact-topic]')];
    const count = form.querySelector('[data-contact-count]');
    const progressLabel = form.querySelector('[data-contact-progress-label]');
    const progressBar = form.querySelector('[data-contact-progress-bar]');
    const draftKey = 'cafecoding-contact-draft';
    const startingName = nameField?.value || '';

    const showStatus = (message, type) => {
        status.textContent = message;
        status.className = `contact-form__status is-${type}`;
        status.hidden = false;
    };

    const selectTopic = (topic, prompt = '', shouldFocus = false) => {
        if (!topicInput) return;
        topicInput.value = topic;
        topicButtons.forEach((button) => {
            const active = button.dataset.contactTopic === topic;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-pressed', String(active));
        });
        if (messageField && prompt && !messageField.value.trim()) messageField.value = prompt;
        if (shouldFocus) messageField?.focus();
        updateFormState();
    };

    const saveDraft = () => {
        try {
            localStorage.setItem(draftKey, JSON.stringify({
                email: emailField?.value || '',
                message: messageField?.value || '',
                topic: topicInput?.value || '',
            }));
        } catch (_) {
            // Draft saving is an enhancement; the form remains usable when storage is unavailable.
        }
    };

    const updateFormState = () => {
        const nameReady = Boolean(nameField?.value.trim());
        const emailReady = Boolean(emailField?.value.trim()) && emailField.validity.valid;
        const messageReady = Boolean(messageField?.value.trim());
        const completed = [nameReady, emailReady, messageReady].filter(Boolean).length;

        if (count) count.textContent = String(messageField?.value.length || 0);
        if (progressLabel) progressLabel.textContent = `${completed} dari 3`;
        if (progressBar) progressBar.style.width = `${(completed / 3) * 100}%`;
        form.classList.toggle('is-complete', completed === 3);
        saveDraft();
    };

    try {
        const draft = JSON.parse(localStorage.getItem(draftKey) || 'null');
        if (draft) {
            if (draft.email && emailField && !emailField.value) emailField.value = draft.email;
            if (draft.message && messageField && !messageField.value) messageField.value = draft.message;
            if (draft.topic) selectTopic(draft.topic);
        }
    } catch (_) {
        // Ignore invalid data from an older draft.
    }

    topicButtons.forEach((button) => {
        button.setAttribute('aria-pressed', String(button.dataset.contactTopic === topicInput?.value));
        button.addEventListener('click', () => selectTopic(button.dataset.contactTopic || '', button.dataset.contactPrompt, true));
    });
    [nameField, emailField, messageField].filter(Boolean).forEach((field) => field.addEventListener('input', updateFormState));
    updateFormState();

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const formReady = nameField?.value.trim() && emailField?.validity.valid && messageField?.value.trim();
        if (!formReady) {
            showStatus('Lengkapi nama, email yang valid, dan isi pesan sebelum mengirim.', 'error');
            (!nameField?.value.trim() ? nameField : !emailField?.validity.valid ? emailField : messageField)?.focus();
            return;
        }

        submitButton.disabled = true;
        if (buttonLabel) buttonLabel.textContent = 'Mengirim…';
        status.hidden = true;

        try {
            const response = await fetch(form.action, { method: 'POST', body: new FormData(form) });
            const data = await response.json();
            if (!response.ok || !data.msg) throw new Error('Pesan belum dapat dikirim. Coba lagi.');

            form.reset();
            if (nameField) nameField.value = startingName;
            topicButtons.forEach((button) => {
                button.classList.remove('is-active');
                button.setAttribute('aria-pressed', 'false');
            });
            updateFormState();
            try { localStorage.removeItem(draftKey); } catch (_) { /* no-op */ }
            showStatus('Pesan berhasil dikirim. Tim Cafe Coding akan membacanya secepatnya.', 'success');
        } catch (error) {
            showStatus(error.message || 'Pesan belum dapat dikirim. Coba lagi.', 'error');
        } finally {
            submitButton.disabled = false;
            if (buttonLabel) buttonLabel.textContent = 'Kirim pesan';
        }
    });
})();
