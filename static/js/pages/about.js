(() => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const revealItems = document.querySelectorAll('[data-reveal]');

    document.documentElement.classList.add('js-ready');

    if (prefersReducedMotion || !('IntersectionObserver' in window)) {
        revealItems.forEach((item) => item.classList.add('is-visible'));
    } else {
        const revealObserver = new IntersectionObserver((entries, observer) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                entry.target.classList.add('is-visible');
                observer.unobserve(entry.target);
            });
        }, { threshold: 0.12, rootMargin: '0px 0px -40px' });

        revealItems.forEach((item) => revealObserver.observe(item));
    }

    const stageButtons = [...document.querySelectorAll('[data-story-stage]')];
    const story = document.querySelector('#learning-story');
    if (!stageButtons.length || !story) return;

    const stages = {
        foundation: {
            eyebrow: 'Your learning prompt',
            prompt: '“Saya ingin membuat website pertama yang benar-benar berguna.”',
            tags: ['HTML', 'CSS', 'Project'],
            title: 'Langkah yang direkomendasikan',
            status: 'Ready',
            description: 'Mulai dari pondasi web, lanjutkan dengan layout responsif, kemudian gunakan satu proyek kecil untuk menyatukan semuanya. Anda tidak perlu menguasai semuanya sekaligus.',
            link: 'Modul pertama: Web fundamentals',
            progress: [
                ['Kenali tujuan', 'Sudah selesai', 'done'],
                ['Bangun fondasi', 'Sedang berjalan', 'now'],
                ['Rilis karya', 'Langkah berikutnya', 'next']
            ]
        },
        learn: {
            eyebrow: 'Your learning prompt',
            prompt: '“Saya sudah mulai. Bagaimana agar belajar saya tidak berhenti di tengah jalan?”',
            tags: ['Materi', 'Latihan', 'Konsisten'],
            title: 'Ritme belajar yang direkomendasikan',
            status: 'In progress',
            description: 'Pilih satu topik, buat latihan kecil setelah setiap materi, lalu catat bagian yang belum jelas untuk dibawa ke forum. Ritme sederhana lebih berguna daripada rencana yang terlalu besar.',
            link: 'Lanjutkan ke jalur materi',
            progress: [
                ['Pilih fokus', 'Sudah selesai', 'done'],
                ['Latihan inti', 'Sedang berjalan', 'now'],
                ['Rangkai catatan', 'Langkah berikutnya', 'next']
            ]
        },
        build: {
            eyebrow: 'Your project prompt',
            prompt: '“Saya ingin mengubah apa yang dipelajari menjadi karya yang bisa dibagikan.”',
            tags: ['Problem', 'Prototype', 'Launch'],
            title: 'Langkah proyek yang direkomendasikan',
            status: 'Build mode',
            description: 'Mulai dari satu masalah sederhana, buat versi pertama yang bekerja, lalu minta umpan balik. Proyek tidak harus besar untuk menunjukkan cara Anda berpikir dan membangun.',
            link: 'Temukan fondasi untuk berkarya',
            progress: [
                ['Tentukan masalah', 'Sudah selesai', 'done'],
                ['Susun solusi', 'Sudah selesai', 'done'],
                ['Rilis karya', 'Sedang berjalan', 'now']
            ]
        }
    };

    const updateProgress = (progress) => {
        document.querySelectorAll('[data-story-progress]').forEach((item, index) => {
            const [title, detail, state] = progress[index];
            item.classList.toggle('is-done', state === 'done');
            item.classList.toggle('is-now', state === 'now');
            item.querySelector('b').textContent = title;
            item.querySelector('small').textContent = detail;
        });
    };

    const setStage = (stageName) => {
        const stage = stages[stageName];
        if (!stage) return;

        stageButtons.forEach((button) => {
            const active = button.dataset.storyStage === stageName;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-pressed', String(active));
        });

        const applyContent = () => {
            story.querySelector('[data-story-eyebrow]').textContent = stage.eyebrow;
            story.querySelector('[data-story-prompt]').textContent = stage.prompt;
            story.querySelector('[data-story-status]').textContent = stage.status;
            story.querySelector('[data-story-description]').textContent = stage.description;

            const title = story.querySelector('[data-story-title]');
            title.innerHTML = '<i class="fa-regular fa-lightbulb"></i> ' + stage.title;

            const tags = story.querySelector('[data-story-tags]');
            const cta = tags.querySelector('[data-story-cta]');
            tags.querySelectorAll('span').forEach((tag) => tag.remove());
            [...stage.tags].reverse().forEach((tag) => {
                const chip = document.createElement('span');
                chip.textContent = tag;
                tags.insertBefore(chip, cta);
            });

            const link = story.querySelector('[data-story-link]');
            link.querySelector('span').textContent = stage.link;
            updateProgress(stage.progress);
            story.classList.remove('is-updating');
        };

        if (prefersReducedMotion) {
            applyContent();
            return;
        }

        story.classList.add('is-updating');
        window.setTimeout(applyContent, 140);
    };

    stageButtons.forEach((button) => {
        button.addEventListener('click', () => setStage(button.dataset.storyStage));
    });
})();

(() => {
    const cards = [...document.querySelectorAll('[data-workspace-card]')];
    const preview = document.querySelector('[data-workspace-preview]');
    if (!cards.length || !preview) return;

    const workspaces = {
        discover: { icon: 'fa-regular fa-compass', title: 'Mulai dari rasa ingin tahu Anda.', description: 'Pilih satu bidang yang menarik, lalu dapatkan langkah pertama yang cukup kecil untuk benar-benar dimulai.', link: 'Mulai eksplorasi' },
        learn: { icon: 'fa-solid fa-book-open', title: 'Buat ritme belajar yang dapat dijaga.', description: 'Gabungkan materi, latihan, dan catatan sederhana agar apa yang dipelajari tidak hanya berhenti di satu sesi.', link: 'Lihat materi terarah' },
        build: { icon: 'fa-solid fa-cubes', title: 'Berikan konsep tempat untuk bekerja.', description: 'Gunakan proyek kecil untuk menyatukan pengetahuan, melihat hasilnya, lalu menemukan hal berikutnya yang perlu dipelajari.', link: 'Mulai satu proyek' },
        share: { icon: 'fa-solid fa-users', title: 'Tidak perlu memecahkan semuanya sendiri.', description: 'Bawa pertanyaan ke forum, dapatkan perspektif baru, dan jadikan kemajuan orang lain sebagai dorongan untuk terus mencoba.', link: 'Masuk ke forum' },
        mentor: { icon: 'fa-solid fa-wand-magic-sparkles', title: 'Dapatkan arah ketika konteksnya terasa rumit.', description: 'Mentor membantu Anda melihat hubungan antara konsep, tujuan, dan langkah praktis yang paling relevan saat ini.', link: 'Temukan mentor' },
        progress: { icon: 'fa-solid fa-chart-line', title: 'Kemajuan kecil tetap layak dirayakan.', description: 'Simpan jejak proses Anda agar tahu apa yang sudah kuat, apa yang perlu diulang, dan apa yang bisa dibangun berikutnya.', link: 'Buka ruang belajar' },
    };

    const setWorkspace = (key) => {
        const workspace = workspaces[key];
        if (!workspace) return;
        cards.forEach((card) => card.classList.toggle('is-active', card.dataset.workspaceCard === key));
        preview.querySelector('[data-workspace-preview-icon] i').className = workspace.icon;
        preview.querySelector('[data-workspace-preview-title]').textContent = workspace.title;
        preview.querySelector('[data-workspace-preview-description]').textContent = workspace.description;
        preview.querySelector('[data-workspace-preview-link]').innerHTML = `${workspace.link} <i class="fa-solid fa-arrow-right"></i>`;
    };

    cards.forEach((card) => {
        card.addEventListener('click', () => setWorkspace(card.dataset.workspaceCard));
        card.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                setWorkspace(card.dataset.workspaceCard);
            }
        });
    });
})();

(() => {
    const layerButtons = [...document.querySelectorAll('[data-network-layer]')];
    if (!layerButtons.length) return;

    const layers = {
        direction: { icon: 'fa-solid fa-compass', title: 'Arah', subtitle: 'A clear starting point', status: 'Ready', description: 'Tujuan belajar memberi konteks pada materi yang Anda pilih dan membantu menentukan langkah pertama yang paling masuk akal.', input: 'Tujuan pribadi', process: 'Pilih fokus', output: 'Arah belajar' },
        material: { icon: 'fa-solid fa-book-open', title: 'Materi', subtitle: 'Structured learning input', status: 'Open', description: 'Materi memberi fondasi konsep yang dapat dipelajari dalam urutan yang jelas sebelum masuk ke praktik yang lebih kompleks.', input: 'Konsep inti', process: 'Belajar bertahap', output: 'Pemahaman' },
        practice: { icon: 'fa-solid fa-code', title: 'Praktik', subtitle: 'A place to try', status: 'Active', description: 'Praktik mengubah konsep menjadi pengalaman. Di sini Anda dapat menguji, memperbaiki, dan memahami cara sesuatu bekerja.', input: 'Materi', process: 'Hands-on loop', output: 'Skill teruji' },
        forum: { icon: 'fa-solid fa-comments', title: 'Forum', subtitle: 'Shared learning context', status: 'Online', description: 'Forum menghubungkan pertanyaan, insight, dan umpan balik agar hambatan belajar tidak perlu diselesaikan sendirian.', input: 'Pertanyaan', process: 'Diskusi', output: 'Perspektif baru' },
        cafe: { icon: 'fa-solid fa-mug-hot', title: 'Cafe Coding', subtitle: 'Connected learning space', status: 'Online', description: 'Tempat semua bagian belajar Anda bertemu: kelas untuk fondasi, proyek untuk praktik, dan manusia untuk bertumbuh bersama.', input: 'Rasa ingin tahu', process: 'Practice loop', output: 'Karya nyata' },
        mentor: { icon: 'fa-solid fa-user-astronaut', title: 'Mentor', subtitle: 'Practical perspective', status: 'Available', description: 'Mentor membantu memberi sudut pandang praktis saat Anda perlu menghubungkan teori dengan situasi nyata di sebuah proyek.', input: 'Konteks', process: 'Guided feedback', output: 'Langkah jelas' },
        project: { icon: 'fa-solid fa-folder-tree', title: 'Project', subtitle: 'Proof of practice', status: 'Build mode', description: 'Proyek menyatukan keputusan, konsep, dan eksperimen menjadi karya yang bisa diuji, dibagikan, dan ditingkatkan.', input: 'Ide sederhana', process: 'Build & test', output: 'Portofolio' },
        progress: { icon: 'fa-solid fa-chart-simple', title: 'Progres', subtitle: 'A record of growth', status: 'Tracking', description: 'Progres membantu Anda meninjau perjalanan secara jujur: bagian yang sudah kuat, yang sedang dilatih, dan target berikutnya.', input: 'Jejak belajar', process: 'Reflect', output: 'Kepercayaan diri' },
        goal: { icon: 'fa-solid fa-rocket', title: 'Tujuan', subtitle: 'Where learning goes', status: 'In sight', description: 'Tujuan memberi alasan untuk terus menyusun langkah. Ia dapat berupa pekerjaan, produk, kontribusi, atau karya yang Anda banggakan.', input: 'Aspirasi', process: 'Iterate', output: 'Dampak nyata' },
    };

    const setLayer = (key) => {
        const layer = layers[key];
        if (!layer) return;
        layerButtons.forEach((button) => {
            const active = button.dataset.networkLayer === key;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-pressed', String(active));
        });
        document.querySelector('[data-network-icon]').className = layer.icon;
        document.querySelector('[data-network-title]').textContent = layer.title;
        document.querySelector('[data-network-subtitle]').textContent = layer.subtitle;
        document.querySelector('[data-network-status]').textContent = layer.status;
        document.querySelector('[data-network-description]').textContent = layer.description;
        document.querySelector('[data-network-input]').textContent = layer.input;
        document.querySelector('[data-network-process]').textContent = layer.process;
        document.querySelector('[data-network-output]').textContent = layer.output;
    };

    layerButtons.forEach((button) => button.addEventListener('click', () => setLayer(button.dataset.networkLayer)));
})();
