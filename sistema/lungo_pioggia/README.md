# Lungo "Piove: in autostrada vai ancora a 130? Quiz patente 2026" (21/12/2026)

Quiz a tema nello stile 3D a tutto schermo + ritagli, partendo dal motore di `../lungo_sempre_mai_solo/`, con la scena in versione PIOGGIA.

- `copione.py`: 83 battute, 23 domande ministeriali (`Q(...)`: intro, testo del quiz, parola chiave evidenziata, lettura, VERO/FALSO, spiegazione, cartello opzionale `img/<n>.png` dalla banca dati).
- `../voce_lista.py copione_lista.json 6` per la voce (lista: `[{"righe":[[testo],...]}]`), poi `build_tl.py` (in `~/lavoro/`) scrive timeline.json + voce_raw.wav; `--stima` fa la timeline senza voce per le prove.
- `scena.html` = scena_lungo.html con pioggia: nebbia grigia, cielo coperto, asfalto bagnato (roughness .32, metalness .18), 9.000 gocce deterministiche in funzione di t (`updateRain`), pozzanghere, fari accesi. Va in `~/.cache/doorlessai/explainer-video/guidiamo/pioggia/` con `img/` e `timeline.json`; `cattura.mjs` in `guidiamo/`.
- Render: 4 processi `node cattura.mjs URL /tmp/fr 30 T0 T1` (NODE_PATH=$(npm root -g)): ~3,2 fotogrammi/s in tutto, 7:49 = ~75 min.
- `miniature_pioggia.py <out> <prefisso>`: A (130 + ? + CON LA PIOGGIA sul fotogramma 3D), B (130 barrato -> 110), C (sdrucciolevole + VERO/FALSO su sfondo blu).
