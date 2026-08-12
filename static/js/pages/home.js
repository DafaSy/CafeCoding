// Page interactions for templates/Myhome.html.
(() => {
    const header = document.querySelector('[data-site-header]');
    const navToggle = document.querySelector('[data-nav-toggle]');
    const siteNav = document.querySelector('[data-site-nav]');
    const accountToggle = document.querySelector('[data-account-toggle]');
    const accountMenu = document.querySelector('.account-menu');

    const updateHeader = () => {
        if (header) header.classList.toggle('is-scrolled', window.scrollY > 18);
    };

    updateHeader();
    window.addEventListener('scroll', updateHeader, { passive: true });

    if (navToggle && siteNav) {
        navToggle.addEventListener('click', () => {
            const isOpen = siteNav.classList.toggle('is-open');
            navToggle.classList.toggle('is-open', isOpen);
            navToggle.setAttribute('aria-expanded', String(isOpen));
        });

        siteNav.querySelectorAll('a').forEach((link) => {
            link.addEventListener('click', () => {
                siteNav.classList.remove('is-open');
                navToggle.classList.remove('is-open');
                navToggle.setAttribute('aria-expanded', 'false');
            });
        });
    }

    if (accountToggle && accountMenu) {
        accountToggle.addEventListener('click', (event) => {
            event.stopPropagation();
            const isOpen = accountMenu.classList.toggle('is-open');
            accountToggle.setAttribute('aria-expanded', String(isOpen));
        });

        document.addEventListener('click', (event) => {
            if (!accountMenu.contains(event.target)) {
                accountMenu.classList.remove('is-open');
                accountToggle.setAttribute('aria-expanded', 'false');
            }
        });
    }

    document.querySelectorAll('[data-logout]').forEach((button) => {
        button.addEventListener('click', () => {
            document.cookie = 'mytoken=; Max-Age=0; path=/; SameSite=Lax';
            window.location.assign('/login');
        });
    });

    const scenarios = {
        career: {
            icon: 'fa-briefcase',
            title: 'Career starter',
            subtitle: 'Susun langkah menuju portofolio pertama.',
            question: 'Bagaimana membuat landing page yang meyakinkan?',
            answer: 'Mulai dari HTML semantik, buat hirarki visual yang jelas, lalu publikasikan hasilnya agar bisa masuk ke portofolio Anda.'
        },
        skill: {
            icon: 'fa-graduation-cap',
            title: 'Skill up',
            subtitle: 'Perdalam satu kemampuan sampai benar-benar paham.',
            question: 'Bagaimana memahami JavaScript tanpa hanya menghafal?',
            answer: 'Gunakan konsep kecil dalam latihan nyata: manipulasi elemen, ambil data, lalu buat interaksi sederhana yang bisa Anda lihat hasilnya.'
        },
        project: {
            icon: 'fa-cubes',
            title: 'Project builder',
            subtitle: 'Ubah ide menjadi produk yang bisa dicoba.',
            question: 'Bagaimana memecah ide aplikasi menjadi langkah pertama?',
            answer: 'Tentukan masalah inti, buat versi paling sederhana, lalu pilih satu fitur yang dapat Anda selesaikan dan uji lebih dahulu.'
        }
    };

    const scenarioButtons = document.querySelectorAll('[data-scenario]');
    const scenarioIcon = document.querySelector('[data-scenario-icon]');
    const scenarioTitle = document.querySelector('[data-scenario-title]');
    const scenarioSubtitle = document.querySelector('[data-scenario-subtitle]');
    const scenarioQuestion = document.querySelector('[data-scenario-question]');
    const scenarioAnswer = document.querySelector('[data-scenario-answer]');

    scenarioButtons.forEach((button) => {
        button.addEventListener('click', () => {
            const scenario = scenarios[button.dataset.scenario];
            if (!scenario) return;

            scenarioButtons.forEach((item) => item.classList.toggle('is-active', item === button));
            if (scenarioIcon) scenarioIcon.className = `fa-solid ${scenario.icon}`;
            if (scenarioTitle) scenarioTitle.textContent = scenario.title;
            if (scenarioSubtitle) scenarioSubtitle.textContent = scenario.subtitle;
            if (scenarioQuestion) scenarioQuestion.textContent = scenario.question;
            if (scenarioAnswer) scenarioAnswer.textContent = scenario.answer;
        });
    });
})();

(() => {
    const featureCards = [...document.querySelectorAll('[data-feature-card]')];
    const featureInspector = document.querySelector('[data-feature-inspector]');
    if (!featureCards.length || !featureInspector) return;

    const features = {
        route: { icon: 'fa-solid fa-compass', title: 'Jalur belajar yang tidak membuat Anda tersesat.', description: 'Pilih tujuan, ikuti urutan yang masuk akal, lalu gunakan latihan kecil untuk menegaskan pemahaman.', points: ['Pilih fokus yang sesuai', 'Ikuti langkah yang terhubung'], link: 'Jelajahi jalur belajar' },
        cadence: { icon: 'fa-solid fa-layer-group', title: 'Kemajuan kecil yang terasa nyata.', description: 'Konsep besar dipecah menjadi bagian yang dapat dipraktikkan sehingga ritme belajar tetap terjaga.', points: ['Satu konsep dalam satu waktu', 'Ulangi saat perlu dikuatkan'], link: 'Lihat materi bertahap' },
        mentor: { icon: 'fa-solid fa-bolt', title: 'Saat buntu, Anda punya arah.', description: 'Mentor dan komunitas membantu mengubah pertanyaan yang rumit menjadi langkah berikutnya yang dapat dicoba.', points: ['Dapatkan sudut pandang praktisi', 'Bawa hambatan ke diskusi'], link: 'Temui mentor kami' },
        project: { icon: 'fa-solid fa-code', title: 'Belajar yang berakhir pada sesuatu yang bisa ditunjukkan.', description: 'Latihan dan studi kasus memberi ruang untuk menyatukan konsep menjadi karya yang dapat terus dikembangkan.', points: ['Berlatih dengan konteks nyata', 'Bangun portofolio sedikit demi sedikit'], link: 'Mulai membangun proyek' },
        progress: { icon: 'fa-solid fa-chart-line', title: 'Tahu bagian yang sudah dikuasai dan yang perlu diulang.', description: 'Progres memberi Anda titik kembali yang jelas tanpa membuat proses belajar terasa seperti perlombaan.', points: ['Lihat posisi belajar Anda', 'Lanjutkan dengan lebih percaya diri'], link: 'Buka ruang belajar' },
        community: { icon: 'fa-solid fa-users', title: 'Belajar terasa lebih ringan ketika terhubung.', description: 'Forum memberi tempat untuk bertanya, berbagi temuan, dan menguatkan kebiasaan belajar bersama.', points: ['Tanyakan hal yang belum jelas', 'Bagikan progres dan insight'], link: 'Masuk ke forum' },
    };

    const selectFeature = (key) => {
        const feature = features[key];
        if (!feature) return;
        featureCards.forEach((card) => card.classList.toggle('is-active', card.dataset.featureCard === key));
        featureInspector.querySelector('[data-feature-icon] i').className = feature.icon;
        featureInspector.querySelector('[data-feature-title]').textContent = feature.title;
        featureInspector.querySelector('[data-feature-description]').textContent = feature.description;
        featureInspector.querySelector('[data-feature-link]').innerHTML = `${feature.link} <i class="fa-solid fa-arrow-right"></i>`;
        featureInspector.querySelector('[data-feature-points]').innerHTML = feature.points.map((point) => `<li><i class="fa-solid fa-circle-check"></i>${point}</li>`).join('');
    };

    featureCards.forEach((card) => {
        card.addEventListener('click', () => selectFeature(card.dataset.featureCard));
        card.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                selectFeature(card.dataset.featureCard);
            }
        });
    });
})();

(() => {
    const skillButtons = [...document.querySelectorAll('[data-stack-skill]')];
    if (!skillButtons.length) return;

    const skills = {
        html: { icon: 'fa-brands fa-html5', title: 'HTML', subtitle: 'Semantic web structure', description: 'Rancang struktur yang dapat dipahami manusia dan browser sebelum melangkah ke tampilan maupun interaksi.', focus: 'Struktur', format: 'Fundamental', target: 'Accessible UI' },
        css: { icon: 'fa-brands fa-css3-alt', title: 'CSS', subtitle: 'Visual interface layer', description: 'Ubah struktur menjadi pengalaman visual yang responsif, rapi, dan nyaman digunakan di berbagai perangkat.', focus: 'UI layout', format: 'Visual practice', target: 'Responsive page' },
        javascript: { icon: 'fa-brands fa-js', title: 'JavaScript', subtitle: 'Interactive web language', description: 'Tambahkan perilaku, logika, dan interaksi yang membuat halaman web terasa hidup dan berguna.', focus: 'Interaksi', format: 'Hands-on', target: 'Dynamic website' },
        react: { icon: 'fa-brands fa-react', title: 'React', subtitle: 'Component-based UI', description: 'Susun antarmuka menjadi komponen yang dapat digunakan ulang ketika produk mulai tumbuh lebih besar.', focus: 'Components', format: 'Project based', target: 'Scalable UI' },
        python: { icon: 'fa-solid fa-terminal', title: 'Python', subtitle: 'Problem-solving language', description: 'Bangun logika, otomasi, API, dan aplikasi yang siap berkembang dengan fondasi Python.', focus: 'Back-end', format: 'Hands-on', target: 'Project ready' },
        mongodb: { icon: 'fa-solid fa-database', title: 'MongoDB', subtitle: 'Flexible data layer', description: 'Simpan dan kelola data aplikasi agar produk dapat mengingat pengguna, kelas, dan aktivitasnya.', focus: 'Database', format: 'Data modeling', target: 'Working app' },
        git: { icon: 'fa-brands fa-git-alt', title: 'Git', subtitle: 'Version control workflow', description: 'Lacak perubahan, bereksperimen dengan aman, dan berkolaborasi tanpa kehilangan progres kerja.', focus: 'Workflow', format: 'Daily practice', target: 'Confident commit' },
        deploy: { icon: 'fa-solid fa-cloud', title: 'Deploy', subtitle: 'Publish your work', description: 'Bawa proyek dari komputer Anda ke web agar dapat dicoba, dibagikan, dan menjadi bagian portofolio.', focus: 'Release', format: 'Launch checklist', target: 'Live product' },
        ai: { icon: 'fa-solid fa-wand-magic-sparkles', title: 'AI tools', subtitle: 'Thoughtful build assistant', description: 'Gunakan AI untuk mempercepat eksplorasi, memahami konsep, dan meninjau karya dengan tetap memegang kendali.', focus: 'Workflow', format: 'Guided use', target: 'Better iteration' },
    };

    const setSkill = (key) => {
        const skill = skills[key];
        if (!skill) return;
        skillButtons.forEach((button) => {
            const active = button.dataset.stackSkill === key;
            button.classList.toggle('is-selected', active);
            button.setAttribute('aria-pressed', String(active));
        });
        document.querySelector('[data-stack-icon]').className = skill.icon;
        document.querySelector('[data-stack-title]').textContent = skill.title;
        document.querySelector('[data-stack-subtitle]').textContent = skill.subtitle;
        document.querySelector('[data-stack-status]').textContent = 'Active';
        document.querySelector('[data-stack-description]').textContent = skill.description;
        document.querySelector('[data-stack-focus]').textContent = skill.focus;
        document.querySelector('[data-stack-format]').textContent = skill.format;
        document.querySelector('[data-stack-target]').textContent = skill.target;
    };

    skillButtons.forEach((button) => button.addEventListener('click', () => setSkill(button.dataset.stackSkill)));
})();
