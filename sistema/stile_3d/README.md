# Stile 3D di Guidiamo (scelto da Khadim il 18/12/2026)

Dai prossimi video (lunghi e Shorts) le animazioni si fanno così:
- scena 3D della "v2" (auto dettagliate, asfalto con texture, case, alberi, camera che parte bassa e poi sale) **a tutto schermo**;
- sopra, solo i **sottotitoli a ritagli**: le parole della voce escono una alla volta su rettangoli di carta gialli (#F2C14E, testo nero) e corallo (#C9553D, testo crema) per le parole chiave, carattere DM Serif Display, leggera rotazione e bordo irregolare;
- sfumatura scura in basso per leggere le scritte; bollini A/B e frecce dentro la scena;
- **niente cornice**: niente sfondo crema, finestra, titolo o barra 1-2-3.

Modello: `scena_tutto_schermo.html` (prova: Project Files `guidiamo-prove/2026-12-18/stile_reel/prova_tutto_schermo_11s.mp4`).

## Come si rende
1. `git clone https://github.com/doorlessai/explainer-video ~/.cache/doorlessai/explainer-video && cd $_ && npm install --ignore-scripts`
2. Font: Montserrat e `DMSerifDisplay-Regular.ttf` da `raw.githubusercontent.com/google/fonts/main/ofl/...` in `~/.fonts`, poi `fc-cache -f`.
3. Copia la scena in `~/.cache/doorlessai/explainer-video/guidiamo/` e servi la cartella del motore: `python3 -m http.server 8765`.
4. `node cattura.mjs "http://localhost:8765/guidiamo/scena.html?aspect=9:16&capture=1" /tmp/fotogrammi 30 <durata>` (usa `window.seekTo(t)`; ~2 min per 11 s). Per il 16:9 cambia `aspect` e la viewport.
5. Voce con `voce.tts_molti` (una battuta per riga, tempi in `LINES`), mix con ffmpeg (`adelay` + `loudnorm=I=-14`), poi ffmpeg fotogrammi + audio.
