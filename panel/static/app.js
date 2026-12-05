// Ekranis Solo: podglad plikow (ze starego panelu Ekranisa), pytanie przed
// usunieciem i odswiezanie stanu ekranu co 5 s.
(function () {
    var modal = document.getElementById("preview-modal");
    if (modal) {
        var content = document.getElementById("preview-content");
        var title = document.getElementById("preview-title");
        var close = function () {
            modal.classList.add("hidden");
            // Czyszczenie przerywa pobieranie i odtwarzanie filmu.
            content.innerHTML = "";
        };
        document.querySelectorAll(".preview-btn").forEach(function (btn) {
            btn.addEventListener("click", function () {
                var el;
                content.innerHTML = "";
                title.textContent = btn.dataset.name;
                if (btn.dataset.kind === "image") {
                    el = document.createElement("img");
                    el.alt = btn.dataset.name;
                } else {
                    el = document.createElement("video");
                    el.controls = true;
                    el.autoplay = true;
                    el.preload = "metadata";
                }
                el.src = btn.dataset.url;
                content.appendChild(el);
                modal.classList.remove("hidden");
            });
        });
        document.getElementById("preview-close").addEventListener("click", close);
        modal.addEventListener("click", function (e) { if (e.target === modal) close(); });
        document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    }

    // Pytanie z atrybutu data-confirm (bez wstawiania nazwy pliku do kodu JS).
    document.querySelectorAll("form.confirm").forEach(function (f) {
        f.addEventListener("submit", function (e) {
            if (!window.confirm(f.dataset.confirm)) e.preventDefault();
        });
    });

    var teraz = document.getElementById("teraz");
    if (teraz) {
        setInterval(function () {
            fetch("stan", { credentials: "same-origin" })
                .then(function (r) { return r.ok ? r.json() : null; })
                .then(function (s) {
                    if (!s) return;
                    if (s.teraz) teraz.textContent = s.teraz;
                    if (s.ip) document.getElementById("ip").textContent = s.ip;
                    document.getElementById("blad").textContent = s.blad || "";
                })
                .catch(function () {});
        }, 5000);
    }
})();
