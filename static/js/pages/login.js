(() => {
    const form = document.querySelector('[data-auth-form]');
    if (!form) return;

    const modeButtons = document.querySelectorAll('[data-auth-mode]');
    const switchModeButton = document.querySelector('[data-switch-mode]');
    const nameField = document.querySelector('[data-name-field]');
    const confirmField = document.querySelector('[data-confirm-field]');
    const description = document.querySelector('[data-auth-description]');
    const switchCopy = document.querySelector('[data-auth-switch]');
    const submitLabel = document.querySelector('[data-submit-label]');
    const submitButton = document.querySelector('[data-auth-submit]');
    const status = document.querySelector('[data-auth-status]');
    const username = document.querySelector('#username');
    const name = document.querySelector('#nama_lengkap');
    const password = document.querySelector('#password');
    const confirmPassword = document.querySelector('#confirmpassword');
    let mode = 'signin';

    const setStatus = (message = '', type = '') => {
        status.textContent = message;
        status.className = `auth-form__status${type ? ` is-${type}` : ''}`;
    };

    const setFieldError = (input, message, selector) => {
        const field = input.closest('.auth-field');
        field.classList.add('is-invalid');
        const help = field.querySelector(selector);
        if (help) help.textContent = message;
    };

    const clearFieldErrors = () => {
        form.querySelectorAll('.auth-field').forEach((field) => field.classList.remove('is-invalid'));
        form.querySelectorAll('.auth-field small').forEach((help) => {
            if (!help.matches('[data-username-error]')) help.textContent = '';
        });
        document.querySelector('[data-username-error]').textContent = 'Gunakan 2–20 karakter: huruf, angka, titik, garis bawah, atau tanda hubung.';
    };

    const setMode = (nextMode) => {
        mode = nextMode;
        const isSignup = mode === 'signup';
        nameField.hidden = !isSignup;
        confirmField.hidden = !isSignup;
        password.autocomplete = isSignup ? 'new-password' : 'current-password';
        confirmPassword.autocomplete = isSignup ? 'new-password' : 'off';
        description.textContent = isSignup
            ? 'Buat akun gratis untuk mulai menyimpan progres belajar Anda.'
            : 'Masuk untuk melanjutkan perjalanan belajar Anda.';
        submitLabel.textContent = isSignup ? 'Buat akun Cafe Coding' : 'Masuk ke Cafe Coding';
        switchCopy.innerHTML = isSignup
            ? 'Sudah punya akun? <button type="button" data-switch-mode>Masuk sekarang</button>'
            : 'Belum punya akun? <button type="button" data-switch-mode>Buat akun gratis</button>';
        modeButtons.forEach((button) => {
            const active = button.dataset.authMode === mode;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-selected', String(active));
        });
        clearFieldErrors();
        setStatus();
        password.value = '';
        confirmPassword.value = '';
    };

    modeButtons.forEach((button) => button.addEventListener('click', () => setMode(button.dataset.authMode)));
    switchCopy.addEventListener('click', (event) => {
        if (event.target.matches('[data-switch-mode]')) setMode(mode === 'signin' ? 'signup' : 'signin');
    });

    const setupPasswordToggle = (buttonSelector, input) => {
        const button = document.querySelector(buttonSelector);
        if (!button) return;
        button.addEventListener('click', () => {
            const visible = input.type === 'text';
            input.type = visible ? 'password' : 'text';
            button.setAttribute('aria-label', visible ? 'Tampilkan password' : 'Sembunyikan password');
            button.innerHTML = `<i class="fa-regular fa-eye${visible ? '' : '-slash'}"></i>`;
        });
    };

    setupPasswordToggle('[data-password-toggle]', password);
    setupPasswordToggle('[data-confirm-toggle]', confirmPassword);

    const validate = () => {
        clearFieldErrors();
        let valid = true;
        const user = username.value.trim();
        const userPattern = /^(?=.*[a-zA-Z])[-a-zA-Z0-9_.]{2,20}$/;

        if (!user) {
            setFieldError(username, 'Username wajib diisi.', '[data-username-error]');
            valid = false;
        } else if (mode === 'signup' && !userPattern.test(user)) {
            setFieldError(username, 'Gunakan 2–20 karakter dan minimal satu huruf.', '[data-username-error]');
            valid = false;
        }

        if (mode === 'signup' && !name.value.trim()) {
            setFieldError(name, 'Nama lengkap wajib diisi.', '[data-name-error]');
            valid = false;
        }

        if (!password.value) {
            setFieldError(password, 'Password wajib diisi.', '[data-password-error]');
            valid = false;
        } else if (mode === 'signup' && password.value.length < 6) {
            setFieldError(password, 'Gunakan minimal 6 karakter untuk password baru.', '[data-password-error]');
            valid = false;
        }

        if (mode === 'signup') {
            if (!confirmPassword.value) {
                setFieldError(confirmPassword, 'Konfirmasi password wajib diisi.', '[data-confirm-error]');
                valid = false;
            } else if (confirmPassword.value !== password.value) {
                setFieldError(confirmPassword, 'Konfirmasi password belum sama.', '[data-confirm-error]');
                valid = false;
            }
        }

        return valid;
    };

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!validate()) {
            setStatus('Periksa kembali isian yang ditandai.', 'error');
            return;
        }

        const isSignup = mode === 'signup';
        const body = new URLSearchParams(isSignup
            ? { username: username.value.trim(), nama_lengkap: name.value.trim(), password: password.value }
            : { username_give: username.value.trim(), password_give: password.value });

        submitButton.disabled = true;
        setStatus(isSignup ? 'Membuat akun Anda…' : 'Memeriksa akun Anda…');

        try {
            const response = await fetch(isSignup ? '/user_signup' : '/sign_in', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
                body
            });
            const result = await response.json();

            if (!response.ok || result.result !== 'success') {
                const message = result.msg || 'Terjadi kendala. Silakan coba lagi.';
                if (result.result === 'error_uname') setFieldError(username, 'Username sudah terdaftar. Coba gunakan yang lain.', '[data-username-error]');
                setStatus(message, 'error');
                return;
            }

            if (isSignup) {
                setStatus('Akun berhasil dibuat. Silakan masuk.', 'success');
                setMode('signin');
                setStatus('Akun berhasil dibuat. Masukkan password untuk melanjutkan.', 'success');
                password.focus();
                return;
            }

            document.cookie = `mytoken=${encodeURIComponent(result.token)}; path=/; SameSite=Lax`;
            setStatus('Berhasil masuk. Mengarahkan ke beranda…', 'success');
            window.setTimeout(() => window.location.assign('/'), 350);
        } catch (error) {
            setStatus('Tidak dapat menghubungi server. Pastikan aplikasi sedang berjalan.', 'error');
        } finally {
            submitButton.disabled = false;
        }
    });
})();
