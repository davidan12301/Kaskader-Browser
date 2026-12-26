(() => {
    for (const box of document.querySelectorAll(".package")) {
        const {key, digest, size} = box.dataset;
        if (!/^[a-f0-9]{64}$/.test(digest) || !(Number(size) > 0)) continue;
        const storageKey = "kaskader.package." + key;
        const input = box.querySelector("input");
        const status = box.querySelector(".verification");
        const installed = box.querySelector(".installed");
        const confirm = box.querySelector(".confirm");
        const forget = box.querySelector(".forget");
        function update() {
            try {
                const saved = localStorage.getItem(storageKey);
                forget.hidden = !saved;
                installed.textContent = !saved ? "" : saved === digest
                    ? "Ai marcat acest pachet ca instalat."
                    : "Arhiva disponibilă diferă de cea marcată. Verifică versiunea înainte de actualizare.";
            } catch {
                installed.textContent = "Marcajele locale nu sunt disponibile.";
            }
        }
        input.onchange = async () => {
            const file = input.files[0];
            confirm.hidden = true;
            status.textContent = "";
            if (!file) return;
            if (file.size !== Number(size)) {
                status.textContent = "Dimensiune diferită. Nu instala arhiva.";
                return;
            }
            input.disabled = true;
            status.textContent = "Se verifică arhiva…";
            try {
                const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
                const actual = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
                confirm.hidden = actual !== digest;
                status.textContent = confirm.hidden ? "SHA-256 diferit. Nu instala arhiva."
                    : "SHA-256 corespunde. După instalarea manuală, poți salva un marcaj în acest browser.";
            } catch {
                status.textContent = "Verificare indisponibilă. Compară manual SHA-256 înainte de instalare.";
            } finally {
                input.disabled = false;
            }
        };
        confirm.onclick = () => {
            try {
                localStorage.setItem(storageKey, digest);
                confirm.hidden = true;
                status.textContent = "";
                input.value = "";
            } catch {
                status.textContent = "Marcajul nu a fost salvat.";
            }
            update();
        };
        forget.onclick = () => {
            try { localStorage.removeItem(storageKey); } catch { return; }
            update();
        };
        window.addEventListener("storage", update);
        box.hidden = false;
        update();
    }
})();
