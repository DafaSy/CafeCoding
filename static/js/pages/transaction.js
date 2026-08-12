(() => {
    const methods = [...document.querySelectorAll("[data-payment-methods] .transaction-method")];
    methods.forEach((method) => {
        const input = method.querySelector("input");
        input?.addEventListener("change", () => {
            methods.forEach((item) => item.classList.toggle("is-active", item === method));
        });
    });

    const form = document.querySelector("[data-transaction-form]");
    const submit = form?.querySelector("[data-transaction-submit]");
    form?.addEventListener("submit", () => {
        if (!form.checkValidity() || !submit) return;
        submit.disabled = true;
        submit.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Mengirim konfirmasi';
    });

    document.querySelectorAll("[data-review-decision]").forEach((button) => {
        button.addEventListener("click", (event) => {
            const action = button.dataset.reviewDecision || "memproses transaksi ini";
            if (!window.confirm(`Yakin ingin ${action}? Keputusan ini akan langsung mengubah akses kelas.`)) {
                event.preventDefault();
            }
        });
    });
})();
