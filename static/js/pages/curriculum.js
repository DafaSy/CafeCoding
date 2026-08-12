(() => {
    const coursePicker = document.querySelector("[data-auto-submit]");

    if (coursePicker) {
        coursePicker.addEventListener("change", () => coursePicker.form.submit());
    }

    document.querySelectorAll("[data-confirm-delete]").forEach((button) => {
        button.addEventListener("click", (event) => {
            const target = button.dataset.confirmDelete || "item ini";
            if (!window.confirm(`Hapus ${target}? Tindakan ini tidak dapat dibatalkan.`)) {
                event.preventDefault();
            }
        });
    });

    const blockNames = {
        heading: "Headline",
        subheading: "Subjudul",
        text: "Isi teks",
        image: "Gambar",
        video: "Video",
        code: "Kode interaktif",
    };

    const makeInput = (type, field, value = "", placeholder = "") => {
        const input = document.createElement("input");
        input.type = type;
        input.value = value || "";
        input.placeholder = placeholder;
        input.dataset.blockField = field;
        return input;
    };

    const makeTextarea = (field, value = "", placeholder = "") => {
        const textarea = document.createElement("textarea");
        textarea.value = value || "";
        textarea.placeholder = placeholder;
        textarea.dataset.blockField = field;
        return textarea;
    };

    const makeLabel = (text, control) => {
        const label = document.createElement("label");
        label.append(document.createTextNode(text));
        label.append(control);
        return label;
    };

    const readBlock = (block) => {
        const output = { type: block.querySelector("[data-block-type]")?.value || "text" };
        block.querySelectorAll("[data-block-field]").forEach((field) => {
            output[field.dataset.blockField] = field.value;
        });
        return output;
    };

    const renderFields = (block, values = {}) => {
        const type = block.querySelector("[data-block-type]").value;
        const fields = block.querySelector(".lesson-block__fields");
        fields.replaceChildren();

        if (["heading", "subheading", "text"].includes(type)) {
            const placeholder = type === "heading"
                ? "Contoh: Siapkan ruang kerja JavaScript Anda"
                : type === "subheading"
                    ? "Contoh: Mengapa JavaScript penting?"
                    : "Tulis penjelasan, langkah, atau catatan untuk peserta.";
            fields.append(makeLabel(type === "text" ? "Isi" : "Teks", makeTextarea("content", values.content, placeholder)));
            return;
        }

        if (type === "image") {
            fields.append(
                makeLabel("URL gambar publik", makeInput("url", "url", values.url, "https://.../gambar.jpg")),
                makeLabel("Keterangan (opsional)", makeInput("text", "caption", values.caption, "Jelaskan gambar ini")),
            );
            return;
        }

        if (type === "video") {
            fields.append(
                makeLabel("URL video", makeInput("url", "url", values.url, "YouTube atau file .mp4/.webm")),
                makeLabel("Keterangan (opsional)", makeInput("text", "caption", values.caption, "Jelaskan video ini")),
            );
            return;
        }

        const language = document.createElement("select");
        language.dataset.blockField = "language";
        [
            ["html", "HTML — bisa dipreview"],
            ["css", "CSS — bisa dipreview"],
            ["javascript", "JavaScript — bisa dipreview"],
            ["json", "JSON"],
            ["python", "Python"],
            ["other", "Lainnya"],
        ].forEach(([value, text]) => {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = text;
            option.selected = (values.language || "html") === value;
            language.append(option);
        });
        fields.append(
            makeLabel("Judul contoh (opsional)", makeInput("text", "title", values.title, "Contoh: Halo, JavaScript!")),
            makeLabel("Bahasa", language),
            makeLabel("Kode", makeTextarea("code", values.code, "Tulis kode contoh di sini...")),
        );
    };

    const makeBlock = (builder, type, values = {}) => {
        const card = document.createElement("article");
        card.className = "lesson-block";
        card.dataset.block = "";

        const header = document.createElement("header");
        const title = document.createElement("div");
        const badge = document.createElement("span");
        badge.className = "lesson-block__handle";
        badge.innerHTML = '<i class="fa-solid fa-grip-vertical"></i>';
        const select = document.createElement("select");
        select.dataset.blockType = "";
        Object.entries(blockNames).forEach(([value, label]) => {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = label;
            option.selected = type === value;
            select.append(option);
        });
        title.append(badge, select);

        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "lesson-block__remove";
        remove.setAttribute("aria-label", "Hapus section ini");
        remove.innerHTML = '<i class="fa-regular fa-trash-can"></i>';
        header.append(title, remove);

        const fields = document.createElement("div");
        fields.className = "lesson-block__fields";
        card.append(header, fields);
        renderFields(card, { ...values, type });

        const sync = () => {
            const hidden = builder.querySelector("[data-blocks-input]");
            hidden.value = JSON.stringify([...builder.querySelectorAll("[data-block]")].map(readBlock));
        };
        select.addEventListener("change", () => {
            renderFields(card, readBlock(card));
            sync();
        });
        remove.addEventListener("click", () => {
            card.remove();
            sync();
        });
        card.addEventListener("input", sync);
        card.addEventListener("change", sync);

        builder.querySelector("[data-block-list]").append(card);
        sync();
    };

    document.querySelectorAll("[data-block-builder]").forEach((builder) => {
        const hidden = builder.querySelector("[data-blocks-input]");
        let savedBlocks = [];
        try {
            savedBlocks = JSON.parse(hidden.value || "[]");
        } catch (_) {
            savedBlocks = [];
        }

        if (Array.isArray(savedBlocks)) {
            savedBlocks.forEach((block) => {
                if (block && blockNames[block.type]) makeBlock(builder, block.type, block);
            });
        }

        builder.querySelectorAll("[data-add-block]").forEach((button) => {
            button.addEventListener("click", () => makeBlock(builder, button.dataset.addBlock));
        });

        builder.closest("form")?.addEventListener("submit", () => {
            hidden.value = JSON.stringify([...builder.querySelectorAll("[data-block]")].map(readBlock));
        });
    });
})();
