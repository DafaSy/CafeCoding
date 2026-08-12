(() => {
    const expandButton = document.querySelector("[data-expand-modules]");
    const modules = [...document.querySelectorAll(".learning-module")];

    if (expandButton && modules.length) {
        const updateButton = () => {
            const allOpen = modules.every((module) => module.open);
            expandButton.setAttribute("aria-pressed", String(allOpen));
            expandButton.innerHTML = allOpen
                ? '<i class="fa-solid fa-compress"></i> Tutup semua'
                : '<i class="fa-solid fa-up-right-and-down-left-from-center"></i> Buka semua';
        };

        expandButton.addEventListener("click", () => {
            const shouldOpen = !modules.every((module) => module.open);
            modules.forEach((module) => {
                module.open = shouldOpen;
            });
            updateButton();
        });

        modules.forEach((module) => module.addEventListener("toggle", updateButton));
        updateButton();
    }

    const progress = document.querySelector("[data-learning-progress]");
    const updateProgress = (data) => {
        if (!progress) return;
        const completed = progress.querySelector("[data-completed-count]");
        const percent = progress.querySelector("[data-progress-percent]");
        const bar = progress.querySelector("[data-progress-bar]");
        if (completed) completed.textContent = data.completed_count;
        if (percent) percent.textContent = data.progress_percent;
        if (bar) bar.style.width = `${data.progress_percent}%`;
    };

    document.querySelectorAll("[data-lesson-complete]").forEach((input) => {
        input.addEventListener("change", async () => {
            const wasCompleted = !input.checked;
            const lesson = input.closest(".learning-lesson");
            input.disabled = true;

            try {
                const response = await fetch(input.dataset.progressUrl, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ completed: input.checked }),
                });
                const data = await response.json();
                if (!response.ok || data.result !== "success") throw new Error(data.message);
                lesson?.classList.toggle("is-completed", input.checked);
                const readerCompletion = input.closest("[data-reader-completion]");
                if (readerCompletion) {
                    readerCompletion.classList.toggle("is-completed", input.checked);
                    const label = readerCompletion.querySelector("[data-reader-completion-label]");
                    if (label) label.textContent = input.checked ? "Materi selesai" : "Tandai sudah dipelajari";
                }
                updateProgress(data);
            } catch (error) {
                input.checked = wasCompleted;
                window.alert(error.message || "Progres belum dapat disimpan. Coba lagi.");
            } finally {
                input.disabled = false;
            }
        });
    });

    const previewDocument = (language, source) => {
        const noClosingStyle = source.replace(/<\/style/gi, "<\\/style");
        const noClosingScript = source.replace(/<\/script/gi, "<\\/script");
        const base = "<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><style>body{margin:0;padding:1.25rem;background:#fff;color:#17233a;font:16px/1.5 system-ui,sans-serif}*{box-sizing:border-box}</style></head><body>";
        if (language === "css") return `${base}<style>${noClosingStyle}</style><main><h1>Preview CSS</h1><p>Ubah kode CSS untuk menata elemen ini.</p><button>Tombol contoh</button></main></body></html>`;
        if (language === "javascript") return `${base}<main><h1>Preview JavaScript</h1><p>Buka console di dalam preview bila diperlukan.</p><div id=\"output\"></div></main><script>${noClosingScript}<\/script></body></html>`;
        return source;
    };

    const copyCode = async (text, button) => {
        try {
            await navigator.clipboard.writeText(text);
        } catch (_) {
            const temporary = document.createElement("textarea");
            temporary.value = text;
            document.body.append(temporary);
            temporary.select();
            document.execCommand("copy");
            temporary.remove();
        }
        const original = button.innerHTML;
        button.innerHTML = '<i class="fa-solid fa-check"></i> Tersalin';
        window.setTimeout(() => { button.innerHTML = original; }, 1700);
    };

    document.querySelectorAll("[data-code-playground]").forEach((playground) => {
        const source = playground.querySelector("[data-code-source]");
        const editor = playground.querySelector("[data-code-editor]");
        const frame = playground.querySelector("[data-code-frame]");
        const language = playground.dataset.language || "other";
        playground.querySelector("[data-copy-code]")?.addEventListener("click", (event) => {
            copyCode(editor?.value ?? source?.textContent ?? "", event.currentTarget);
        });
        playground.querySelector("[data-run-code]")?.addEventListener("click", () => {
            if (frame && editor) frame.srcdoc = previewDocument(language, editor.value);
        });
    });
})();
