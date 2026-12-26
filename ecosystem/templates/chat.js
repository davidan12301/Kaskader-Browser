(() => {
    const el = id => document.getElementById(id);
    const note = text => el("notice").textContent = text;
    const file = el("id_attachment");
    const stop = stream => stream?.getTracks().forEach(track => track.stop());
    let recording, timer, peer, stream, call, busy = false, deadline;

    function preview() {
        const audio = el("preview");
        URL.revokeObjectURL(audio.src);
        audio.removeAttribute("src");
        audio.hidden = !file.files[0]?.type.startsWith("audio/");
        if (!audio.hidden) audio.src = URL.createObjectURL(file.files[0]);
    }
    file.onchange = preview;
    el("record").onclick = async () => {
        if (recording?.state === "recording") return recording.stop();
        if (peer || busy) return note("Închide apelul înainte de înregistrare.");
        let mic;
        try {
            if (!MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) throw Error();
            el("record").disabled = true;
            mic = await navigator.mediaDevices.getUserMedia({audio:true});
            recording = new MediaRecorder(mic, {mimeType:"audio/webm;codecs=opus"});
            recording.ondataavailable = event => {
                const transfer = new DataTransfer();
                transfer.items.add(new File([event.data], "voce.webm", {type:"audio/webm"}));
                file.files = transfer.files;
                preview();
            };
            recording.onstop = () => {
                clearTimeout(timer);
                stop(mic);
                el("record").textContent = "Înregistrează voce";
                file.disabled = el("send").disabled = false;
                note("Ascultă înregistrarea înainte de trimitere.");
            };
            recording.start();
            file.disabled = el("send").disabled = true;
            timer = setTimeout(() => recording.stop(), 60000);
            el("record").textContent = "Oprește înregistrarea";
            note("Înregistrare activă · maximum 60 de secunde");
        } catch {
            stop(mic);
            note("Înregistrare indisponibilă. Verifică microfonul și suportul WebM.");
        } finally { el("record").disabled = false; }
    };

    async function signal(action, data = {}, keepalive = false) {
        const body = new URLSearchParams({action, ...data,
            csrfmiddlewaretoken: el("composer").elements.csrfmiddlewaretoken.value});
        const response = await fetch("/chat/signal/", {method:"POST", body, keepalive});
        if (response.redirected || !response.ok) throw Error();
        return response.json();
    }
    function control(id, track, label) {
        const button = el(id);
        button.hidden = !track;
        if (!track) return;
        function update() {
            button.textContent = (track.enabled ? "Oprește " : "Pornește ") + label;
            button.setAttribute("aria-pressed", String(!track.enabled));
        }
        update();
        button.onclick = () => { track.enabled = !track.enabled; update(); };
    }
    function reset(text) {
        for (const id of ["mute", "camera"]) {
            el(id).hidden = true;
            el(id).onclick = null;
        }
        const old = peer;
        clearTimeout(deadline);
        peer = null;
        old?.close();
        stop(stream);
        stream = call = null;
        for (const id of ["local","remote"]) {
            el(id).srcObject = null;
            el(id).hidden = true;
        }
        el("hang").hidden = el("accept").hidden = true;
        el("voice").disabled = el("video").disabled = false;
        note(text);
    }
    function end(text) {
        if (call) signal("end", {id:call.id}, true).catch(() => {});
        reset(text);
    }
    async function begin(video, incoming) {
        if (busy || peer || recording?.state === "recording" || el("record").disabled) return;
        const to = el("id_recipient").value.trim();
        if (!incoming && (!to || el("id_room").value)) return note("Alege un singur destinatar, fără grup.");
        busy = true;
        el("voice").disabled = el("video").disabled = true;
        el("accept").hidden = true;
        try {
            const media = await navigator.mediaDevices.getUserMedia({audio:true, video});
            if (incoming && incoming !== call) { stop(media); return; }
            stream = media;
            control("mute", stream.getAudioTracks()[0], "microfonul");
            control("camera", stream.getVideoTracks()[0], "camera");
            const pc = peer = new RTCPeerConnection({iceServers:[]});
            el("local").srcObject = stream;
            el("local").hidden = !video;
            for (const track of stream.getTracks()) pc.addTrack(track, stream);
            pc.ontrack = event => {
                el("remote").hidden = false;
                el("remote").srcObject = event.streams[0];
            };
            pc.onconnectionstatechange = () => {
                if (pc !== peer) return;
                if (pc.connectionState === "connected") { clearTimeout(deadline); note("Apel conectat"); }
                if (pc.connectionState === "failed") end("Conexiune indisponibilă.");
            };
            if (incoming) await pc.setRemoteDescription({type:"offer", sdp:incoming.sdp});
            await pc.setLocalDescription(incoming ? await pc.createAnswer() : await pc.createOffer());
            if (pc.iceGatheringState !== "complete") await new Promise(resolve => {
                pc.onicegatheringstatechange = () => { if (pc.iceGatheringState === "complete") resolve(); };
                setTimeout(resolve, 4000);
            });
            if (peer !== pc) return;
            const sdp = pc.localDescription.sdp;
            if (!sdp.includes("a=candidate:")) throw Error();
            call = incoming ? await signal("answer", {id:incoming.id, sdp}) :
                await signal("offer", {to, video:video ? "1":"0", sdp});
            el("hang").hidden = false;
            if (peer && peer.connectionState !== "connected") deadline = setTimeout(() => end("Conexiune expirată."), 60000);
            note(incoming ? "Conectare…" : "Se apelează " + to);
        } catch {
            // Another device may already have answered the same invitation.
            reset("Apel indisponibil. Verifică destinatarul și permisiunile.");
        }
        finally { busy = false; }
    }
    el("voice").onclick = () => begin(false);
    el("video").onclick = () => begin(true);
    el("accept").onclick = () => { if (call) begin(call.video, call); };
    el("hang").onclick = () => end("Apel încheiat");
    window.addEventListener("pagehide", () => {
        stop(recording?.stream);
        if (peer) end("");
    });
    async function poll() {
        try {
            if (busy) return;
            const previous = call;
            const state = await signal("poll");
            if (busy || previous !== call) return;
            if (call && state.id !== call.id) reset("Apel încheiat");
            if (state.incoming && !state.answered && !call) {
                call = state;
                el("calls").open = true;
                el("voice").disabled = el("video").disabled = true;
                el("accept").hidden = el("hang").hidden = false;
                note("Apel " + (state.video ? "video" : "audio") + " de la " + state.caller);
            } else if (peer && state.answered && !state.incoming && !peer.remoteDescription) {
                await peer.setRemoteDescription({type:"answer", sdp:state.sdp});
            } else if (call && !peer && state.answered) reset("Preluat pe alt dispozitiv.");
        } catch {
            if (peer && !busy) end("Apel întrerupt.");
        } finally { setTimeout(poll, 2000); }
    }
    poll();
})();
