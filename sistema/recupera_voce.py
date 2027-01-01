"""Recupera le battute di Chris (gia' pagate) da uno Short vecchio mai pubblicato e le mette in cache_voce, cosi' voce.tts_molti non spende crediti.
Uso: python3 recupera_voce.py short.mp4 copione.json   (copione = quello con cui era stato fatto il video)
I tagli si trovano cercando nel mix il whoosh che short.mix_audio mette 0,2 s prima di ogni battuta (forma d'onda nota, correlazione); il whoosh e il ding
vengono poi sottratti. Ogni file e' il testo esatto della battuta: se nel copione nuovo il testo cambia anche di una lettera, la voce non viene trovata."""
import hashlib, json, os, subprocess, sys, wave
import numpy as np
import lungo_parcheggio_s as P, voce
SR = 44100

def carica(mp4):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).copy()

def corr(a, w, da, db):
    """massimo della correlazione normalizzata tra gli istanti da e db: (punteggio, istante, guadagno)"""
    i0, i1 = max(0, int(da * SR)), int(db * SR); s = a[i0:i1 + len(w)]
    c = np.correlate(s, w, 'valid'); e = np.sqrt(np.convolve(s ** 2, np.ones(len(w)), 'valid') * (w ** 2).sum()) + 1e-9
    j = int(np.argmax(c / e)); return float(c[j] / e[j]), (i0 + j) / SR, float(c[j] / (w ** 2).sum())

def salva(x, path):
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

def chiave(t): return os.path.join(voce.CACHE, hashlib.md5(f'{voce.VOICE}|{voce.SPEED}|{t}'.encode()).hexdigest()[:12] + '.wav')

def recupera(mp4, cp):
    os.makedirs(voce.CACHE, exist_ok=True); a = carica(mp4); wh = P.whoosh(); bt = cp['battute']; fine = len(a) / SR
    p0 = corr(a, wh, 0, .05); g0 = p0[2] / .55; print(f'whoosh iniziale: punteggio {p0[0]:.2f} a {p0[1]:.3f}s, guadagno {g0:.2f}')
    t0 = [p0[1] + .12]
    for i in range(1, len(bt)):                          # inizio della battuta i: dopo la fine minima della precedente
        pr = bt[i - 1]; lo = t0[-1] + max(pr.get('pausa', 0), pr.get('min', 0), len(pr.get('voce', '')) / 18) - .03; hi = lo + .06 if pr.get('pausa') else min(fine - 1, t0[-1] + len(pr['voce']) / 12.5 + .6)
        sc, t, g = corr(a, wh, lo - .2, hi - .2); t0.append(t + .2); print(f'battuta {i}: inizio {t0[-1]:.3f}s, punteggio {sc:.2f}, guadagno relativo {g / (.35 * g0):.2f}')
        if sc < .25 or not .5 < g / (.35 * g0) < 1.5: print('   ATTENZIONE: taglio incerto')
    for i, t in enumerate(t0):                           # via whoosh e ding
        for s, ta, v in [(wh, t - .2 if i else p0[1], .35 if i else .55)] + ([(P.ding(), t, .7)] if i in cp.get('ding', []) else []):
            sc, tt, g = corr(a, s, max(0, ta - .004), ta + .035); j = int(tt * SR); m = min(len(s), len(a) - j); a[j:j + m] -= s[:m] * g
    for i, b in enumerate(bt):
        if not b.get('voce', '').strip(): continue
        t1 = t0[i + 1] - .2 if i + 1 < len(bt) else fine; x = a[int(t0[i] * SR):int(t1 * SR)]
        e = np.sqrt(np.convolve(x ** 2, np.ones(882) / 882, 'same')); k = np.where(e > .012)[0]; x = x[max(0, k[0] - 400):k[-1] + 1800] / g0
        fo = min(1500, len(x)); x[-fo:] *= np.linspace(1, 0, fo); salva(x, chiave(b['voce'])); print(f"{i}: {len(x) / SR:.2f} s, {len(b['voce']) / (len(x) / SR):.1f} caratteri/s | {b['voce'][:60]}")
    return t0

if __name__ == '__main__': recupera(sys.argv[1], json.load(open(sys.argv[2])))
