(() => {
    document.querySelectorAll('[data-mentor-id]').forEach((button) => {
        button.addEventListener('click', async () => {
            const confirmed = window.confirm('Hapus mentor ini dari daftar?');
            if (!confirmed) return;

            button.disabled = true;
            try {
                const response = await fetch('/delete_mentor', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
                    body: new URLSearchParams({ id: button.dataset.mentorId })
                });
                const result = await response.json();
                if (!response.ok || result.status !== 'success') throw new Error(result.message || 'Gagal menghapus mentor.');
                window.location.reload();
            } catch (error) {
                button.disabled = false;
                window.alert(error.message || 'Mentor belum dapat dihapus.');
            }
        });
    });
})();
