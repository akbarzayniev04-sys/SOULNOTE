document.addEventListener("DOMContentLoaded", () => {

    // CREATE FORM
    const form = document.getElementById("letterForm");
    const imageInput = document.getElementById("imagesInput");
    const videoInput = document.getElementById("videoInput");
    const audioInput = document.getElementById("audioInput");
    const status = document.getElementById("mediaStatus");

    const modal = document.getElementById("previewModal");
    const previewButton = document.getElementById("previewButton");
    const closePreview = document.getElementById("closePreview");

    const MAX_SIZE = 20 * 1024 * 1024;

    function validateFile(file) {
        if (file.size > MAX_SIZE) {
            alert("Размер файла не должен превышать 20 МБ.");
            return false;
        }
        return true;
    }

    function updateMediaStatus() {
        if (!status) return;

        const images = imageInput?.files || [];
        const video = videoInput?.files[0];
        const audio = audioInput?.files[0];

        if (images.length > 10) {
            alert("Можно добавить не более 10 фотографий.");
            imageInput.value = "";
            status.textContent = "";
            return;
        }

        const files = [
            ...Array.from(images),
            ...(video ? [video] : []),
            ...(audio ? [audio] : [])
        ];

        for (const file of files) {
            if (!validateFile(file)) {
                if (images.length && Array.from(images).includes(file)) {
                    imageInput.value = "";
                } else if (video === file) {
                    videoInput.value = "";
                } else if (audio === file) {
                    audioInput.value = "";
                }

                status.textContent = "";
                return;
            }
        }

        const parts = [];

        if (images.length) parts.push("Фотографии: " + images.length);
        if (video) parts.push("Видео: " + video.name);
        if (audio) parts.push("Аудио: " + audio.name);

        status.textContent = parts.length
            ? parts.join(" · ")
            : "Файлы пока не выбраны.";
    }

    [imageInput, videoInput, audioInput].forEach(input => {
        input?.addEventListener("change", updateMediaStatus);
    });

    // SOULNOTE VOICE RECORDER
    const recordButton = document.getElementById("recordVoice");
    const stopButton = document.getElementById("stopVoice");
    const resetButton = document.getElementById("resetVoice");
    const voiceStatus = document.getElementById("voiceStatus");
    const voicePreview = document.getElementById("voicePreview");

    if (recordButton && stopButton && resetButton && audioInput) {
        let recorder = null;
        let chunks = [];
        let microphone = null;
        let voiceUrl = null;
        let seconds = 0;
        let timer = null;

        recordButton.addEventListener("click", async () => {
            try {
                if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
                    throw new Error("Браузер не поддерживает запись голоса.");
                }

                microphone = await navigator.mediaDevices.getUserMedia({
                    audio: true
                });

                const formats = [
                    "audio/webm;codecs=opus",
                    "audio/webm",
                    "audio/ogg;codecs=opus"
                ];

                const mimeType = formats.find(type =>
                    MediaRecorder.isTypeSupported(type)
                );

                recorder = mimeType
                    ? new MediaRecorder(microphone, { mimeType })
                    : new MediaRecorder(microphone);

                chunks = [];
                seconds = 0;

                recorder.ondataavailable = event => {
                    if (event.data.size > 0) chunks.push(event.data);
                };

                recorder.onstop = () => {
                    const blob = new Blob(chunks, {
                        type: recorder.mimeType || "audio/webm"
                    });

                    const extension = blob.type.includes("ogg") ? "ogg" : "webm";

                    const voiceFile = new File(
                        [blob],
                        "soulnote-voice." + extension,
                        { type: blob.type }
                    );

                    if (voiceUrl) URL.revokeObjectURL(voiceUrl);
                    voiceUrl = URL.createObjectURL(blob);

                    const transfer = new DataTransfer();
                    transfer.items.add(voiceFile);
                    audioInput.files = transfer.files;

                    voicePreview.src = voiceUrl;
                    voicePreview.hidden = false;

                    voiceStatus.textContent =
                        "✅ Голосовое сообщение готово! Можно прослушать.";

                    updateMediaStatus();

                    microphone?.getTracks().forEach(track => track.stop());
                    microphone = null;

                    resetButton.disabled = false;
                    recordButton.disabled = false;
                    stopButton.disabled = true;
                };

                recorder.start();

                recordButton.disabled = true;
                stopButton.disabled = false;
                resetButton.disabled = true;

                timer = setInterval(() => {
                    seconds++;
                    voiceStatus.textContent =
                        "🔴 Идёт запись: " +
                        Math.floor(seconds / 60) + ":" +
                        String(seconds % 60).padStart(2, "0");
                }, 1000);

            } catch (error) {
                microphone?.getTracks().forEach(track => track.stop());
                microphone = null;
                voiceStatus.textContent = "❌ " + error.message;
            }
        });

        stopButton.addEventListener("click", () => {
            if (recorder && recorder.state === "recording") {
                clearInterval(timer);
                recorder.stop();
            }
        });

        resetButton.addEventListener("click", () => {
            if (voiceUrl) URL.revokeObjectURL(voiceUrl);

            voiceUrl = null;
            voicePreview.pause();
            voicePreview.removeAttribute("src");
            voicePreview.hidden = true;

            audioInput.value = "";
            chunks = [];

            voiceStatus.textContent = "Запись пока не начата.";
            resetButton.disabled = true;

            updateMediaStatus();
        });
    }

    // PREVIEW
    previewButton?.addEventListener("click", () => {
        if (!form || !modal) return;

        const recipient = form.elements.recipient.value.trim();
        const title = form.elements.title.value.trim();
        const message = form.elements.message.value.trim();
        const sender = form.elements.sender.value.trim();

        document.getElementById("previewRecipient").textContent =
            recipient ? "Для " + recipient : "Для получателя";

        document.getElementById("previewTitle").textContent =
            title || "Заголовок письма";

        document.getElementById("previewMessage").textContent =
            message || "Здесь будет текст вашего письма.";

        document.getElementById("previewSender").textContent =
            sender ? "— " + sender + " ♡" : "";

        modal.hidden = false;
        document.body.style.overflow = "hidden";
    });

    function closeModal() {
        if (modal) modal.hidden = true;
        document.body.style.overflow = "";
    }

    closePreview?.addEventListener("click", closeModal);

    modal?.addEventListener("click", event => {
        if (event.target === modal) closeModal();
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeModal();
    });

    form?.addEventListener("submit", event => {
        const recipient = form.elements.recipient.value.trim();
        const title = form.elements.title.value.trim();
        const message = form.elements.message.value.trim();

        if (!recipient || !title || !message) {
            event.preventDefault();
            alert("Заполните все обязательные поля.");
        }
    });

    // LETTER PAGE PARTICLES
    const page = document.querySelector(".letter-page");

    if (page) {
        const particles = document.getElementById("particles");

        if (particles) {
            for (let i = 0; i < 32; i++) {
                const item = document.createElement("span");

                item.className = i % 2 === 0
                    ? "heart-particle"
                    : "rose-petal";

                item.textContent = i % 2 === 0 ? "♥" : "🌸";
                item.style.left = Math.random() * 100 + "%";
                item.style.animationDelay = Math.random() * 12 + "s";
                item.style.animationDuration =
                    (7 + Math.random() * 9) + "s";
                item.style.fontSize =
                    (12 + Math.random() * 18) + "px";

                particles.appendChild(item);
            }
        }
    }

    // INTERACTIVE ENVELOPE
    const openButton = document.getElementById("openEnvelope");
    const envelopeIntro = document.getElementById("envelopeIntro");
    const letterCard = document.getElementById("letterCard");

    if (openButton && envelopeIntro && letterCard) {

        let opened = false;

        function openLetter() {
            if (opened) return;
            opened = true;

            openButton.classList.add("is-opening");

            // Start music after the visitor's click.
            const musicPlayers = document.querySelectorAll(".letter-audio");

            musicPlayers.forEach(music => {
                music.volume = 0.45;
                music.play().catch(() => {
                    // The visitor can use the visible audio controls.
                });
            });

            setTimeout(() => {
                envelopeIntro.classList.add("is-hidden");

                setTimeout(() => {
                    envelopeIntro.hidden = true;
                    letterCard.hidden = false;

                    requestAnimationFrame(() => {
                        letterCard.classList.add("is-open");
                        document.body.classList.add("letter-opening");
                    });

                }, 500);

            }, 850);
        }

        openButton.addEventListener("click", openLetter);

        openButton.addEventListener("keydown", event => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                openLetter();
            }
        });
    }
});


