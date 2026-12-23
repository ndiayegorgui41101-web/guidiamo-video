# Lungo "Autostrada senza paura: 5 errori da evitare (+ quiz 2026)" (24/12/2026, 5:47, 16:9)
Primo lungo con l'AUTOSTRADA 3D: 3 corsie + emergenza, svincoli di ingresso e uscita (linee e zebrature come la figura ministeriale 537), camion, coda, cartelli.
- `copione.py`: battute, schede quiz (testo esatto della banca dati) e `ev` = momenti usati dal traffico.
- `traffico.py`: calcola pose, velocita', frenate, frecce e telecamera di ogni scena e fa il controllo (collisioni e corsie). La pagina disegna soltanto. Per una scena nuova: `Scena`, `attore`, `flusso`, `add`.
- `build_tl.py <cartella> [--stima]`: voce_raw.wav + timeline.json (si ferma se manca una voce; `--stima` = tempi senza voce).
- `scena.html`: va con `timeline.json` e `s40.png` in `~/.cache/doorlessai/explainer-video/guidiamo/autostrada/`; parametro `clean=1` = senza scritte (per le miniature).
- Voce: `python3 ../voce_lista.py copione_lista.json 12` (59 battute). Render: 4 processi `cattura.mjs URL /tmp/fr 30 T0 T1`, circa 4-5 fotogrammi/s in tutto (~40 min).
- Velocita': pezzi della carrozzeria uniti per materiale (`fondi`), ombre da scatole invisibili, alberi e strisce in InstancedMesh.
- `miniature_autostrada.py <out> <prefisso>`: A COME ENTRO?, B FERMA QUI?, C INDIETRO?
