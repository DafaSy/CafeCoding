(() => {
    const form = document.querySelector("[data-profile-form]");
    if (!form) return;

    const feedback = form.querySelector("[data-profile-feedback]");
    const submit = form.querySelector("[data-profile-submit]");
    const fileInput = form.querySelector("[data-profile-file]");
    const previews = document.querySelectorAll("[data-profile-preview], [data-profile-avatar-image]");
    const bio = form.querySelector("textarea[name='profile_info_give']");
    const bioCount = form.querySelector("[data-bio-count]");

    const setFeedback = (message, isError = false) => {
        if (!feedback) return;
        feedback.textContent = message;
        feedback.classList.toggle("is-error", isError);
    };

    const updateBioCount = () => {
        if (bio && bioCount) bioCount.textContent = bio.value.length;
    };
    updateBioCount();
    bio?.addEventListener("input", updateBioCount);

    fileInput?.addEventListener("change", () => {
        const [file] = fileInput.files || [];
        if (!file) return;
        const previewUrl = URL.createObjectURL(file);
        previews.forEach((image) => { image.src = previewUrl; });
        setFeedback("Foto baru siap disimpan.");
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const original = submit.innerHTML;
        submit.disabled = true;
        submit.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Menyimpan';
        setFeedback("");
        try {
            const response = await fetch(form.action, { method: "POST", body: new FormData(form) });
            const data = await response.json();
            if (!response.ok || data.result !== "success") throw new Error(data.msg || "Profil belum dapat disimpan.");
            setFeedback(data.msg || "Profil berhasil disimpan.");
            window.setTimeout(() => window.location.reload(), 650);
        } catch (error) {
            setFeedback(error.message || "Profil belum dapat disimpan.", true);
            submit.disabled = false;
            submit.innerHTML = original;
        }
    });
})();
