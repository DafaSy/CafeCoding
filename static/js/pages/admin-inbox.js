(() => {
    const search = document.querySelector("[data-inbox-search]");
    const cards = [...document.querySelectorAll("[data-inbox-item]")];
    const noResults = document.querySelector("[data-inbox-empty-search]");
    const dialog = document.querySelector("[data-inbox-dialog]");

    if (search) {
        search.addEventListener("input", () => {
            const query = search.value.trim().toLocaleLowerCase("id-ID");
            let visible = 0;

            cards.forEach((card) => {
                const matches = card.textContent.toLocaleLowerCase("id-ID").includes(query);
                card.hidden = !matches;
                if (matches) visible += 1;
            });

            if (noResults) noResults.hidden = visible !== 0 || !query;
        });
    }

    if (!dialog) return;

    const dialogName = dialog.querySelector("[data-dialog-name]");
    const dialogEmail = dialog.querySelector("[data-dialog-email]");
    const dialogDate = dialog.querySelector("[data-dialog-date]");
    const dialogBody = dialog.querySelector("[data-dialog-body]");
    const replyLink = dialog.querySelector("[data-dialog-reply]");

    cards.forEach((card) => {
        card.addEventListener("click", () => {
            const message = card.querySelector(".admin-message-card__body")?.textContent.trim() || "Tidak ada isi pesan.";
            const name = card.dataset.name || "Pengguna";
            const email = card.dataset.email || "";

            dialogName.textContent = name;
            dialogEmail.textContent = email;
            dialogDate.textContent = card.dataset.date || "Waktu tidak tersedia";
            dialogBody.textContent = message;
            replyLink.href = email && email !== "-" ? `mailto:${email}?subject=${encodeURIComponent("Tanggapan dari Cafe Coding")}` : "#";
            replyLink.hidden = !email || email === "-";

            if (typeof dialog.showModal === "function") dialog.showModal();
        });
    });

    dialog.querySelectorAll("[data-inbox-dialog-close]").forEach((button) => {
        button.addEventListener("click", () => dialog.close());
    });

    dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
    });
})();
