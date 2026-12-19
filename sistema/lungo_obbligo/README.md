# Lungo "Tutti i cartelli di obbligo spiegati" (19/12/2026)

Primo lungo nello stile scelto da Khadim il 18/12 (3D v2 a tutto schermo + sottotitoli a ritagli), in 16:9.

- `copione.json`: 31 segmenti (intro, 29 cartelli, finale); ogni riga = [testo, parole corallo, adesivo FALSO/VERO]. Scena per segmento: I incrocio, O isola spartitraffico, R rotatoria, S rettilineo (minimo, catene, alt), P percorsi pedonali/ciclabili/cavalli, G griglia finale.
- `../voce_lista.py copione.json 6`: voce Lumenon con al massimo 6 task aperti.
- `tempi.py copione.json <cartella>`: timeline.json + voce.wav (battute alla loro ora).
- `scena.html` (+ `img/`, `timeline.json`) va in `~/.cache/doorlessai/explainer-video/guidiamo/obbligo/`; si serve la cartella del motore con `python3 -m http.server 8765`.
- `cattura16.mjs URL out.mp4 30 T0 T1`: render a pezzi (4 in parallelo, ~1 fotogramma/s ciascuno: 8 min di video = ~1 ora).
- `miniature_obbligo.py <cartella> <prefisso>`: miniature A/B/C (sfondo da `sfondo_miniatura.png`, un fotogramma del video).
