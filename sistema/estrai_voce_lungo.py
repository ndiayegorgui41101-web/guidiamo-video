"""Prende da un lungo gia' pagato le battute di Chris che servono a uno Short e le mette in cache_voce (voce.tts_molti non spende crediti).
Uso: python3 estrai_voce_lungo.py lungo.mp4 timeline.json copione_short.json
I tempi esatti delle battute sono in timeline.json -> lines (s, d, text); il testo nello Short deve essere identico."""
import json, sys
import numpy as np
from recupera_voce import carica, salva, chiave, SR

def estrai(mp4, tl, cp):
    a = carica(mp4); L = {l['text']: l for l in json.load(open(tl))['lines']}
    import os, voce; os.makedirs(voce.CACHE, exist_ok=True)
    for b in cp['battute']:
        t = b.get('voce', '').strip()
        if not t: continue
        if t not in L: raise SystemExit('battuta non presente nel lungo: ' + t)
        l = L[t]; i, j = int((l['s'] - .02) * SR), int((l['s'] + l['d'] + .03) * SR); x = a[max(0, i):j].copy()
        prima = np.sqrt((a[max(0, i - int(.12 * SR)):i] ** 2).mean() + 1e-12); dopo = np.sqrt((a[j + 400:j + int(.12 * SR)] ** 2).mean() + 1e-12)
        k = min(600, len(x)); x[:k // 2] *= np.linspace(0, 1, k // 2); x[-k:] *= np.linspace(1, 0, k); salva(x, chiave(t))
        print(f"{len(x) / SR:5.2f} s | rumore prima {20 * np.log10(prima):.0f} dB, dopo {20 * np.log10(dopo):.0f} dB, voce {20 * np.log10(np.sqrt((x ** 2).mean())):.0f} dB | {t[:60]}")

if __name__ == '__main__': estrai(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3])))
