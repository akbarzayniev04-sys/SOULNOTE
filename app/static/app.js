document.querySelectorAll('input[type=file]').forEach(el => {
    el.addEventListener('change', () => {
        const file = el.files[0];
        if (file && file.size > 20 * 1024 * 1024) {
            alert('Файл 20 MB дан катта!');
            el.value = '';
        }
    });
});

document.addEventListener('DOMContentLoaded', () => {
    const page = document.querySelector('.letter-page');
    if (!page) return;

    // Юракчалар ва гулбарглар
    const particles = document.getElementById('particles');

    if (particles) {
        for (let i = 0; i < 32; i++) {
            const item = document.createElement('span');
            item.className = i % 2 === 0 ? 'heart-particle' : 'rose-petal';
            item.textContent = i % 2 === 0 ? '♥' : '🌸';
            item.style.left = Math.random() * 100 + '%';
            item.style.animationDelay = Math.random() * 12 + 's';
            item.style.animationDuration = (7 + Math.random() * 9) + 's';
            item.style.fontSize = (12 + Math.random() * 18) + 'px';
            particles.appendChild(item);
        }
    }

    // Хат очилиш анимацияси
    document.body.classList.add('letter-opening');

    // Мусиқа: автоматик ишлашга уриниш
    const music = document.getElementById('backgroundMusic');

    if (music) {
        music.volume = 0.45;

        const startMusic = () => {
            music.play().catch(() => {});
        };

        startMusic();

        ['click', 'touchstart', 'keydown'].forEach(eventName => {
            document.addEventListener(eventName, startMusic, { once: true });
        });
    }
});
