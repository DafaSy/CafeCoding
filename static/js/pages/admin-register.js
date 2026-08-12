(() => {
    const form = document.querySelector('[data-admin-register-form]');
    if (!form) return;

    const name = document.querySelector('#nama_lengkap');
    const username = document.querySelector('#username');
    const password = document.querySelector('#password');
    const adminKey = document.querySelector('#admin_key');
    const status = document.querySelector('[data-admin-status]');
    const submitButton = document.querySelector('[data-admin-submit]');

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

    const clearErrors = () => {
        form.querySelectorAll('.auth-field').forEach((field) => field.classList.remove('is-invalid'));
        form.querySelectorAll('.auth-field small').forEach((help) => help.textContent = '');
        document.querySelector('[data-username-error]').textContent = 'Gunakan 2–20 karakter: huruf, angka, titik, garis bawah, atau tanda hubung.';
        document.querySelector('[data-key-error]').textContent = 'Admin key hanya digunakan untuk memverifikasi hak akses Anda.';
    };

    const setupPasswordToggle = (selector, input, label) => {
        const button = document.querySelector(selector);
        button.addEventListener('click', () => {
            const visible = input.type === 'text';
            input.type = visible ? 'password' : 'text';
            button.setAttribute('aria-label', visible ? `Tampilkan ${label}` : `Sembunyikan ${label}`);
            button.innerHTML = `<i class="fa-regular fa-eye${visible ? '' : '-slash'}"></i>`;
        });
    };

    setupPasswordToggle('[data-password-toggle]', password, 'password');
    setupPasswordToggle('[data-key-toggle]', adminKey, 'admin key');

    const validate = () => {
        clearErrors();
        let valid = true;
        const usernamePattern = /^(?=.*[a-zA-Z])[-a-zA-Z0-9_.]{2,20}$/;

        if (!name.value.trim()) { setFieldError(name, 'Nama lengkap wajib diisi.', '[data-name-error]'); valid = false; }
        if (!username.value.trim()) { setFieldError(username, 'Username wajib diisi.', '[data-username-error]'); valid = false; }
        else if (!usernamePattern.test(username.value.trim())) { setFieldError(username, 'Gunakan 2–20 karakter dan minimal satu huruf.', '[data-username-error]'); valid = false; }
        if (password.value.length < 6) { setFieldError(password, 'Gunakan password minimal 6 karakter.', '[data-password-error]'); valid = false; }
        if (!adminKey.value) { setFieldError(adminKey, 'Admin key wajib diisi.', '[data-key-error]'); valid = false; }

        return valid;
    };

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (!validate()) { setStatus('Periksa kembali isian yang ditandai.', 'error'); return; }

        submitButton.disabled = true;
        setStatus('Memverifikasi akses administrator…');
        try {
            const body = new URLSearchParams({
                username: username.value.trim(),
                nama_lengkap: name.value.trim(),
                password: password.value,
                admin_key: adminKey.value
            });
            const response = await fetch('/admin_signup', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
                body
            });
            const result = await response.json();

            if (!response.ok || result.result !== 'success') {
                if (result.result === 'error_uname') setFieldError(username, 'Username sudah terdaftar.', '[data-username-error]');
                if (result.result === 'error_akey') setFieldError(adminKey, 'Admin key tidak valid.', '[data-key-error]');
                setStatus(result.msg || 'Pendaftaran admin belum dapat diproses.', 'error');
                return;
            }

            setStatus('Akun admin berhasil dibuat. Mengarahkan ke halaman login…', 'success');
            window.setTimeout(() => window.location.assign('/login'), 700);
        } catch (error) {
            setStatus('Tidak dapat menghubungi server. Pastikan aplikasi sedang berjalan.', 'error');
        } finally {
            submitButton.disabled = false;
        }
    });
})();
