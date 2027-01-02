"""Guidiamo - SHORTS nello stile 3D scelto da Khadim il 18/12/2026 (scena 3D a tutto schermo + sottotitoli a ritagli).
Uso: python3 short3d.py copione.json out.mp4 [--senza-voce] [--anteprima t1,t2,...]
- Python calcola TUTTO il movimento (pose delle auto fotogramma per fotogramma, camera, adesivi) e lo controlla:
  manovre con il modello a bicicletta di lungo_parcheggio_s (T.manovra_s + T.controlla: 15 cm da auto, cordolo e mezzeria),
  auto in corsia, nessun urto tra veicoli in movimento (margine 30 cm). La pagina stile_3d/short3d.html si limita a disegnare.
- Rendering: motore three.js di doorlessai/explainer-video (~/.cache/doorlessai/explainer-video, vedi stile_3d/README.md),
  cattura con stile_3d/cattura_parti.mjs in 4 processi paralleli, poi ffmpeg. Voce Chris (voce.tts_molti), audio a -14 LUFS.
Formati: incrocio_ordine (quiz: 3 auto a un incrocio senza segnali), sorpasso_destra (argomento), parcheggio_s_3d (manovra)."""
import json, math, os, shutil, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_parcheggi_tutti as TT
import short as S
from lungo_quiz_cartelli import normalizza, lufs

FPS = 30
QUI = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.expanduser('~/.cache/doorlessai/explainer-video')
L3, W3 = 4.30, 1.85                 # auto 3D scalata a 4,30 m (come il modello a bicicletta), larga 1,85 con gli specchietti
SCALE = 4.30 / 4.52
ROSSA, BLU, VERDE, BIANCA, GRIGIA = '#c8102e', '#1f5fd6', '#1e8a46', '#e9e9e4', '#5b6068'
GIALLO, CORALLO, INK = '#F2C14E', '#C9553D', '#1B1A18'

# ------------------------------------------------------------------ utilita'
def pchip(tk, sk):
    """interpolazione monotona (Fritsch-Carlson): s(t) per i fotogrammi, velocita' continua, mai all'indietro"""
    tk, sk = np.array(tk, float), np.array(sk, float); h = np.diff(tk); dl = np.diff(sk) / h
    m = np.zeros_like(sk); m[1:-1] = np.where(dl[:-1] * dl[1:] > 0, 3 * (h[:-1] + h[1:]) / ((2 * h[1:] + h[:-1]) / np.where(dl[:-1] == 0, 1, dl[:-1]) + (h[1:] + 2 * h[:-1]) / np.where(dl[1:] == 0, 1, dl[1:])), 0)
    def f(t):
        t = np.clip(t, tk[0], tk[-1]); i = np.clip(np.searchsorted(tk, t) - 1, 0, len(h) - 1)
        u = (t - tk[i]) / h[i]; h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
        return h00 * sk[i] + h10 * h[i] * m[i] + h01 * sk[i + 1] + h11 * h[i] * m[i + 1]
    return f

def freni(s, n):
    """luci di stop dal profilo di velocita': in frenata o da fermi"""
    v = np.gradient(s) * FPS; a = np.gradient(v) * FPS
    return [float(min(1, max(0, -a[i] / 3))) if abs(v[i]) > 0.3 else (0.55 if i > 0 else 0.0) for i in range(n)]

def poligono(x, z, yaw, marg=0.0):
    fx, fz = math.sin(yaw), math.cos(yaw); rx, rz = fz, -fx
    hl, hw = L3 / 2 + marg, W3 / 2 + marg
    return [(x + a * fx + b * rx, z + a * fz + b * rz) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]

def nessun_urto(cars, n, marg=0.30, salta=()):
    ids = [c['id'] for c in cars]
    for i in range(0, n, 2):
        pol = {c['id']: poligono(*c['frames'][i][:3], marg / 2) for c in cars}
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                if (ids[a], ids[b]) in salta: continue
                if P.sat(pol[ids[a]], pol[ids[b]]): raise SystemExit(f'URTO tra {ids[a]} e {ids[b]} al fotogramma {i} ({i / FPS:.2f} s)')

def auto_ferma(cid, col, x, z, yaw, n):
    return {'id': cid, 'color': col, 'frames': [[x, z, yaw, 0, 0, 0, 0, 0]] * n}

def auto_su_retta(cid, col, n, tk, sk, x0, z0, dirx, dirz, lat=None, blink=None, ferma_brake=True):
    """auto su una retta (dir unitaria), distanza s(t) monotona; lat(s) = spostamento laterale verso SINISTRA (m)"""
    t = np.arange(n) / FPS; s = pchip(tk, sk)(t)
    yaw0 = math.atan2(dirx, dirz); lx, lz = dirz, -dirx           # sinistra di (dirx, dirz) nel piano XZ (y in alto)
    br = freni(s, n); fr = []
    for i in range(n):
        o, do = (lat(s[i]) if lat else 0.0), 0.0
        if lat: do = (lat(s[i] + 0.05) - lat(s[i] - 0.05)) / 0.1
        x, z = x0 + dirx * s[i] + lx * o, z0 + dirz * s[i] + lz * o
        yaw = yaw0 + math.atan(do)
        bl = blink(t[i]) if blink else 0
        fr.append([round(x, 4), round(z, 4), round(yaw, 5), 0, round(br[i], 3), bl, round(float(s[i]), 3), 0])
    return {'id': cid, 'color': col, 'frames': fr}, s

def auto_costante(cid, col, n, x_a, t_a, z, d, v):
    """auto lungo X a velocita' davvero costante v (m/s), verso d = +1/-1, che passa in x_a all'istante t_a
    (auto_su_retta con pchip parte e arriva da ferma: ai capi la velocita' non e' costante)"""
    return {'id': cid, 'color': col, 'frames': [[round(x_a + d * v * (i / FPS - t_a), 4), z, d * math.pi / 2, 0, 0, 0, round(v * i / FPS + 300, 3), 0] for i in range(n)]}

def cam_da_chiavi(keys, n):
    """camera: chiavi (t, pos(t)->xyz, look(t)->xyz, fov); tra due chiavi passaggio morbido (smoothstep)"""
    out = []
    for i in range(n):
        t = i / FPS
        k = max(j for j in range(len(keys)) if keys[j][0] <= t or j == 0)
        a = keys[k]; b = keys[min(k + 1, len(keys) - 1)]
        u = 0 if b[0] == a[0] else min(1, max(0, (t - a[0]) / (b[0] - a[0]))); u = u * u * (3 - 2 * u)
        pa, pb, la, lb = a[1](t), b[1](t), a[2](t), b[2](t)
        p = [pa[j] + (pb[j] - pa[j]) * u for j in range(3)]; l = [la[j] + (lb[j] - la[j]) * u for j in range(3)]
        out.append([round(v, 4) for v in p + l] + [round(a[3] + (b[3] - a[3]) * u, 3)])
    return out

def quando(cp, tl, i, inizio):
    """istante in cui la voce arriva alla parola che comincia con 'inizio' nella battuta i (stessa stima dei sottotitoli: lunghezza parole + 2)"""
    ws = cp['battute'][i]['voce'].split(); j = next(k for k, w in enumerate(ws) if w.startswith(inizio))
    return tl[i]['t0'] + tl[i]['dur'] * sum(len(w) + 2 for w in ws[:j]) / sum(len(w) + 2 for w in ws)

def smooth(a, b, x): u = min(1, max(0, (x - a) / (b - a))); return u * u * (3 - 2 * u)

# ------------------------------------------------------------------ FORMATO: quiz incrocio senza segnali, 3 auto (ordine di passaggio)
def incrocio_ordine(cp, tl, n):
    """CdS art. 145 c.2 (regola generale: precedenza a destra). Rossa (noi) da sud verso nord, blu da est (destra della rossa),
    verde da ovest. Tutte dritto. Ordine: blu (a destra nessuno), rossa, verde (la rossa le arriva da destra).
    Fasi: 0 domanda, 1 presentazione, 2 pausa, 3 blu, 4 rossa, 5 verde, 6 regola."""
    HALF = 3.5; STOP = HALF + 2.65; ln = HALF / 2
    T0 = [s['t0'] for s in tl]
    # rossa: verso -z, corsia x=+ln
    red, sr = auto_su_retta('rossa', ROSSA, n, [-2, 0, 3.2, T0[4] + .3, T0[4] + 4.5, n / FPS], [-14, 0, 26 - STOP + 2, 26 - STOP + 2, 26 - STOP + 2 + 24, 26 - STOP + 2 + 24 + 3 * max(0, n / FPS - T0[4] - 4.5) + 4],
                            ln, 28, 0, -1)
    blue, sb = auto_su_retta('blu', BLU, n, [-2, 0, 3.6, T0[3] + .2, T0[3] + 4.0, n / FPS], [-14, 0, 30 - STOP, 30 - STOP, 30 - STOP + 24, 30 - STOP + 24 + 30],
                             30, -ln, -1, 0)
    green, sg = auto_su_retta('verde', VERDE, n, [-2, 0, 3.9, T0[5] + .2, T0[5] + 5.5, n / FPS], [-14, 0, 32 - STOP, 32 - STOP, 32 - STOP + 24, 32 - STOP + 24 + 25],
                              -32, ln, 1, 0)
    cars = [red, blue, green]
    # le auto si fermano prima dell'incrocio: muso ad almeno 0,3 m dal bordo dell'incrocio
    for c, ax in ((red, 1), (blue, 0), (green, 0)):
        pass
    assert red['frames'][int(T0[2] * FPS)][1] - L3 / 2 > HALF + 0.3, 'rossa dentro l incrocio durante la domanda'
    assert blue['frames'][int(T0[2] * FPS)][0] - L3 / 2 > HALF + 0.3 and -green['frames'][int(T0[2] * FPS)][0] - L3 / 2 > HALF + 0.3
    # la verde parte solo quando la rossa ha liberato il suo attraversamento
    nessun_urto(cars, n)
    lab = T0[1]
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': lab, 't1': T0[3]},
          {'type': 'badge', 'car': 'blu', 'label': 'B', 'color': BLU, 't0': lab + .8, 't1': T0[3]},
          {'type': 'badge', 'car': 'verde', 'label': 'V', 'color': VERDE, 't0': lab + 1.6, 't1': T0[3]},
          {'type': 'sticker', 'text': 'NESSUN CARTELLO', 'x': 540, 'y': 230, 'rot': -3, 't0': 0.3, 't1': T0[2], 'bg': GIALLO, 'size': 52},
          {'type': 'sticker', 'text': "SCRIVI L'ORDINE", 'x': 540, 'y': 455, 'rot': 2, 't0': T0[2], 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[2], 't1': T0[3]},
          {'type': 'sticker', 'text': '1ª BLU', 'x': 300, 'y': 230, 'rot': -4, 't0': T0[3] + .2, 't1': n / FPS, 'bg': BLU, 'fg': '#fff', 'size': 50},
          {'type': 'sticker', 'text': '2ª TU', 'x': 560, 'y': 230, 'rot': 3, 't0': T0[4] + .2, 't1': n / FPS, 'bg': ROSSA, 'fg': '#fff', 'size': 50},
          {'type': 'sticker', 'text': '3ª VERDE', 'x': 820, 'y': 230, 'rot': -2, 't0': T0[5] + .2, 't1': n / FPS, 'bg': VERDE, 'fg': '#fff', 'size': 50},
          {'type': 'path', 'pts': [[ln + .0, HALF + 2.0], [ln, -HALF - 3]], 'color': '#10d48e', 't0': T0[4] + .1, 't1': T0[4] + 2.6, 'w': .5},
          {'type': 'path', 'pts': [[HALF + 1.5, -ln], [-HALF - 3, -ln]], 'color': '#10d48e', 't0': T0[3] + .1, 't1': T0[3] + 2.6, 'w': .5},
          {'type': 'path', 'pts': [[-HALF - 1.5, ln], [HALF + 3, ln]], 'color': '#10d48e', 't0': T0[5] + .1, 't1': T0[5] + 2.6, 'w': .5},
          {'type': 'sticker', 'text': 'PRECEDENZA A DESTRA', 'x': 540, 'y': 400, 'rot': -2, 't0': T0[6], 't1': n / FPS, 'bg': GIALLO, 'size': 54}]
    def rp(t): f = red['frames'][min(n - 1, int(t * FPS))]; return f
    alto = lambda t: (-11.0, 18.5, 15.0)
    keys = [(0, lambda t: (rp(t)[0] + 3.2, 2.0, rp(t)[1] + 7.5), lambda t: (rp(t)[0], .8, rp(t)[1] - 4), 50),
            (0.8, lambda t: (rp(t)[0] + 3.2, 2.0, rp(t)[1] + 7.5), lambda t: (rp(t)[0], .8, rp(t)[1] - 4), 50),
            (3.4, alto, lambda t: (1.3, 0, 2.0), 58),
            (T0[6], lambda t: (-12.0 + .4 * (t - T0[6]), 19.5, 16.0), lambda t: (1.3, 0, 2.0), 58),
            (n / FPS, lambda t: (-12.0 + .4 * (t - T0[6]), 19.5, 16.0), lambda t: (1.3, 0, 2.0), 58)]
    sfx = [(T0[2] + k, 'tick') for k in range(int(T0[3] - T0[2]))]
    return {'road': {'type': 'incrocio', 'rw': 7}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': sfx}

# ------------------------------------------------------------------ FORMATO: sorpasso a destra di chi svolta a sinistra
def sorpasso_destra(cp, tl, n):
    """CdS art. 148 c.7 e quiz ministeriali (VERO: 'La manovra di sorpasso deve essere eseguita a destra se il conducente del
    veicolo da sorpassare ha segnalato l'intenzione di voler svoltare a sinistra'; FALSO: 'E' sempre vietato effettuare la
    manovra di sorpasso a destra'). Strada urbana a doppio senso, corsie da 5 m, nessun incrocio (svolta in un passo carrabile
    a sinistra, x 18..24): la blu mette la freccia, si porta verso il centro (art. 154) e aspetta la verde che arriva di fronte.
    Fasi: 0 domanda, 1 pausa, 2 verdetto + sorpasso, 3 condizione, 4 trappola esame, 5 finale."""
    HR = HL = 5.0; LN = 2.5; T0 = [s['t0'] for s in tl]; D = n / FPS
    xb0, xstop = -22.0, 15.4                       # la blu si ferma con il centro a x=15,4 (muso a 17,55, prima del passo)
    zb = 1.15                                      # vicino alla mezzeria: occupa z 0,22..2,08 (resta nella sua corsia)
    # blu: avanza e si ferma; svolta (arco a sinistra, R 5,15) solo dopo il passaggio della verde
    tsv = T0[4] + .6
    blue, sb = auto_su_retta('blu', BLU, n, [-2, 0, 3.4, tsv, D], [-14, 0, xstop - xb0, xstop - xb0, xstop - xb0 + 0.001], xb0, LN, 1, 0,
                             lat=lambda s: (LN - zb) * smooth(xstop - xb0 - 26, xstop - xb0 - 8, s), blink=lambda t: -1)
    # svolta della blu: arco dal punto di arresto, poi dritta nel piazzale
    R = 5.15; x0 = xstop; cz = zb - R
    t = np.arange(n) / FPS; u = pchip([tsv, tsv + 3.4, D if D > tsv + 3.4 else tsv + 3.5], [0, R * math.pi / 2 + 3, R * math.pi / 2 + 6])(t)
    for i in range(n):
        if t[i] <= tsv: continue
        s = u[i]
        if s <= R * math.pi / 2:
            a = s / R; x, z, yaw = x0 + R * math.sin(a), cz + R * math.cos(a), math.pi / 2 + a
        else:
            x, z, yaw = x0 + R, cz - (s - R * math.pi / 2), math.pi
        f = blue['frames'][i]; f[0], f[1], f[2] = round(x, 4), round(z, 4), round(yaw, 5); f[6] = round(xstop - xb0 + s, 3); f[3] = 0.5 if s < R * math.pi / 2 - .5 else 0
        f[4] = 0.0; f[5] = -1 if s < R * math.pi / 2 else 0
    # rossa (noi): dietro la blu, rallenta, si sposta a destra (z 3,55) e la supera; poi dritta
    xr0, zr = -34.0, 3.55
    tp = T0[2] + .3
    red, sr = auto_su_retta('rossa', ROSSA, n, [-2, 0, 3.6, tp, tp + 5.0, D], [-14, 0, 34.5, 36.0, 36.0 + 26, 36.0 + 26 + 7 * max(.5, D - tp - 5)], xr0, LN, 1, 0,
                            lat=lambda s: -(zr - LN) * smooth(30, 42, s))
    # verde: arriva di fronte nella sua corsia (z=-2,5) e passa davanti alla blu ferma; bianca subito dopo
    green, _ = auto_su_retta('verde', VERDE, n, [-1, 0, D], [-8.2, 0, 8.2 * D], 70, -LN, -1, 0)
    white, _ = auto_su_retta('bianca', BIANCA, n, [-1, 0, D], [-8.2, 0, 8.2 * D], 98, -LN, -1, 0)
    cars = [blue, red, green, white]
    nessun_urto(cars, n)
    # controlli: corsie e cordoli
    for i in range(n):
        x, z, yaw = red['frames'][i][:3]; pz = [q[1] for q in poligono(x, z, yaw)]
        assert max(pz) < HR - 0.15 and min(pz) > 0.05, f'rossa fuori corsia a {i / FPS:.2f}s'
        x, z, yaw = blue['frames'][i][:3]
        if i / FPS < tsv: assert min(q[1] for q in poligono(x, z, yaw)) > 0.05, 'blu oltre la mezzeria prima della svolta'
    # la verde deve aver superato la blu prima della svolta
    gx = green['frames'][int(tsv * FPS)][0]; wx = white['frames'][int(tsv * FPS)][0]
    assert gx < xstop - 6 and wx < xstop - 6, f'svolta con la verde ancora davanti ({gx:.1f}, {wx:.1f})'
    # distanza laterale minima rossa-blu durante il sorpasso
    dmin = min(math.dist(a, b) for i in range(int(tp * FPS), int((tp + 5) * FPS), 3)
               for a in poligono(*red['frames'][i][:3]) for b in poligono(*blue['frames'][i][:3]))
    print(f'sorpasso: distanza minima spigoli rossa-blu ~{dmin:.2f} m')
    ov = [{'type': 'badge', 'car': 'blu', 'label': '◀', 'color': '#f59e0b', 't0': 1.0, 't1': T0[2]},
          {'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': 1.6, 't1': T0[2] + 1},
          {'type': 'sticker', 'text': 'FRECCIA A SINISTRA', 'x': 540, 'y': 230, 'rot': -3, 't0': 1.0, 't1': T0[1], 'bg': GIALLO, 'size': 52},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'SÌ: A DESTRA', 'x': 540, 'y': 250, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': '#1e8a46', 'fg': '#fff', 'size': 60},
          {'type': 'path', 'pts': [[xstop - 14, 3.55], [xstop + 6, 3.55]], 'color': '#10d48e', 't0': T0[2], 't1': T0[2] + 3.0, 'w': .45},
          {'type': 'sticker', 'text': 'SI È SPOSTATO AL CENTRO', 'x': 540, 'y': 250, 'rot': 2, 't0': T0[3] + .1, 't1': T0[4], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': '"SEMPRE VIETATO" = FALSO', 'x': 540, 'y': 250, 'rot': -2, 't0': T0[4] + .1, 't1': D, 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 48}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]
    bp = lambda t: blue['frames'][min(n - 1, int(t * FPS))]
    keys = [(0, lambda t: (rp(t)[0] - 9.5, 4.2, rp(t)[1] + 2.2), lambda t: (rp(t)[0] + 12, .6, 1.2), 52),
            (T0[1] - .3, lambda t: (rp(t)[0] - 9.5, 4.2, rp(t)[1] + 2.2), lambda t: (rp(t)[0] + 12, .6, 1.2), 52),
            (T0[2] + .4, lambda t: (rp(t)[0] - 7.5, 17, 7.5), lambda t: (rp(t)[0] + 3.5, 0, 1.4), 54),
            (T0[3] - .4, lambda t: (rp(t)[0] - 7.5, 17, 7.5), lambda t: (rp(t)[0] + 3.5, 0, 1.4), 54),
            (T0[3] + 1.0, lambda t: (xstop - 12, 15, 13.5), lambda t: (xstop + 1.5, 0, -1), 54),
            (D, lambda t: (xstop - 10, 16, 14.5), lambda t: (xstop + 3, 0, -2), 54)]
    sfx = [(T0[1] + k, 'tick') for k in range(int(T0[2] - T0[1]))]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': HL, 'passo': [18, 24]}, 'cars': cars,
            'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': sfx}

# ------------------------------------------------------------------ FORMATO: parcheggio a S (4 mosse di volante)
def parcheggio_s_3d(cp, tl, n):
    """T.manovra_s (modello a bicicletta) con la mezzeria a 6,3 m come gli Shorts 2D; controllo T.controlla 15 cm.
    Mondo: strada lungo X, cordolo a z=+6,3 (y del modello = 6,3 - z). Fasi: 0 hook (arriva), 1 passo 1 (affiancata, freccia),
    2..4 passi 2-4, 5 centrati e fine."""
    P.Y_MEZZERIA = 6.3
    g, statici, xA, xB = TT.manovra_s()
    ok, msg = TT.controlla(g, statici, 0.15, bordo_alto=P.Y_MEZZERIA - 0.15, bordo_basso=0.15)
    if not ok: raise SystemExit('PARCHEGGIO S: ' + msg)
    HR = 6.3; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS
    fasi = {0: (g[1], 0.2, T1[1] - 0.6), 2: (g[2], T0[2] + .3, T1[2] - .4), 3: (g[3], T0[3] + .3, T1[3] - .4), 4: (g[4], T0[4] + .3, T1[4] - .4), 5: (g[5], T0[5] + .3, T1[5] - 1.2)}
    def posa(t):
        prec = None
        for k in sorted(fasi):
            segs, ta, tb = fasi[k]
            if t < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if t <= tb: return S.posa_segs(segs, t - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        t = i / FPS; x, y, th, st, retro = posa(t)
        cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th)
        if prev: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y)
        fr.append([cx, HR - cy, math.pi / 2 + th, st, 0, 1 if T0[1] - .2 <= t < T1[4] else 0, dist, 1 if retro and T0[2] <= t < T1[4] else 0])
    # stop: fermo = 0,55, in moto = 0
    for i in range(n):
        mv = i > 0 and math.dist(fr[i][:2], fr[i - 1][:2]) > 1e-4
        fr[i][4] = 0.0 if mv else (0.55 if i > 3 else 0.0)
        fr[i] = [round(v, 4) if isinstance(v, float) else v for v in fr[i]]
    cars = [{'id': 'rossa', 'color': ROSSA, 'frames': fr}]
    cols = [BLU, GRIGIA]
    for k, (x, y, th, _) in enumerate(statici): cars.append(auto_ferma(f'p{k}', cols[k], x, HR - y, math.pi / 2 + th, n))
    for k, x in enumerate((xA + 9.5, xB - 9.0)):
        cars.append(auto_ferma(f'q{k}', [BIANCA, VERDE][k], x, HR - P.Y_PARK, math.pi / 2, n))
    # (gli urti con le auto ferme li ha gia' controllati T.controlla con il margine di 15 cm)
    passi = ['1 · AFFIANCATI', '2 · TUTTO A DESTRA', '3 · RUOTE DRITTE', '4 · TUTTO A SINISTRA', 'PARCHEGGIATO!']
    ov = [{'type': 'sticker', 'text': '4 MOSSE DI VOLANTE', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 54}]
    for k in range(5):
        ov.append({'type': 'sticker', 'text': passi[k], 'x': 400, 'y': 230, 'rot': -2 if k % 2 else 2, 't0': T0[k + 1], 't1': T1[k + 1] if k < 4 else D,
                   'bg': GIALLO if k < 4 else '#1e8a46', 'fg': INK if k < 4 else '#fff', 'size': 50})
    ov.append({'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[1], 't1': T1[4],
               'labels': [[T0[1], T0[2], 'DRITTO'], [T0[2], T0[3], 'TUTTO A DESTRA'], [T0[3], T0[4], 'DRITTO'], [T0[4], T1[4], 'TUTTO A SINISTRA']]})
    ov.append({'type': 'sticker', 'text': 'R', 'x': 900, 'y': 560, 'rot': 0, 't0': T0[2], 't1': T1[4], 'bg': CORALLO, 'fg': '#fff', 'size': 48})
    xc = (xA + xB) / 2; zc = HR - P.Y_PARK
    rp = lambda t: fr[min(n - 1, int(t * FPS))]
    keys = [(0, lambda t: (rp(t)[0] - 8.5, 3.6, rp(t)[1] - 1.2), lambda t: (rp(t)[0] + 8, .6, rp(t)[1] + .6), 52),
            (T0[1] - .4, lambda t: (rp(t)[0] - 8.5, 3.6, rp(t)[1] - 1.2), lambda t: (rp(t)[0] + 8, .6, rp(t)[1] + .6), 52),
            (T0[2] - .1, lambda t: (xc - 12.0, 14.5, zc - 6.0), lambda t: (xc - .3, 0, zc - .8), 50),
            (T1[4], lambda t: (xc - 10.5, 15.5, zc - 5.0), lambda t: (xc - .2, 0, zc - .4), 50),
            (D, lambda t: (xc - 7.5, 12.5, zc - 4.0), lambda t: (xc + .6, 0, zc), 50)]
    sfx = []
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': 3.5}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': sfx}

# ------------------------------------------------------------------ strada urbana con stalli lungo il marciapiede di destra (21/12)
HR_U, HL_U, STALLO = 5.5, 3.3, 2.2          # corsia di marcia 3,3 m + stalli da 2,2 m; corsia opposta 3,3 m
Z_LANE, Z_PARK, Z_OPP = 1.65, HR_U - 1.2, -1.65

def controlla_urbana(cars, n, in_marcia):
    """auto in marcia sempre nella loro corsia (mai oltre la mezzeria, mai negli stalli tranne chi ne esce),
    auto negli stalli ad almeno 15 cm dal cordolo"""
    for c in cars:
        for i in range(0, n, 3):
            pz = [q[1] for q in poligono(*c['frames'][i][:3])]
            if c['id'] in in_marcia: assert min(pz) > 0.05 and max(pz) < HR_U - STALLO + 0.4, f"{c['id']} fuori corsia a {i / FPS:.2f}s"
            elif c['id'].startswith('opp'): assert max(pz) < -0.05 and min(pz) > -HL_U + 0.1, f"{c['id']} fuori corsia"
            else: assert max(pz) < HR_U - 0.15, f"{c['id']} sul cordolo"

def traffico_opposto(n, D, x0s, v=8.0):
    out = []
    for k, x0 in enumerate(x0s):
        c, _ = auto_su_retta(f'opp{k}', [VERDE, BIANCA, GRIGIA, ROSSA][k % 4] if k % 4 != 3 else '#d9a514', n, [-1, 0, D], [-v, 0, v * D], x0, Z_OPP, -1, 0)
        out.append(c)
    return out

# ------------------------------------------------------------------ FORMATO: quiz arresto, fermata o sosta (21/12)
def fermata_sosta(cp, tl, n):
    """CdS art. 157 c.1 e quiz ministeriali: ARRESTO = interruzione della marcia per esigenze della circolazione (V);
    FERMATA = temporanea sospensione per far salire/scendere persone o per esigenze di brevissima durata, conducente
    presente e pronto a ripartire (V; 'durante la fermata puo' allontanarsi per brevissimo tempo' = F);
    SOSTA = sospensione protratta nel tempo con possibilita' di allontanarsi (V).
    A = bianca nello stallo, spenta (sosta); B = blu ferma in corsia con la freccia a sinistra, aspetta che passino le auto
    di fronte per entrare nel passo carrabile (arresto); C = grigia nello stallo con le luci di stop accese (conducente a bordo,
    fermata). Fasi: 0 domanda, 1 pausa, 2 A, 3 B, 4 C, 5 trappola, 6 finale."""
    T0 = [s['t0'] for s in tl]; D = n / FPS
    xa, xb, xc = -20.0, 15.4, 31.0
    A = auto_ferma('A', BIANCA, xa, Z_PARK, math.pi / 2, n)
    B = auto_ferma('B', BLU, xb, Z_LANE - 0.5, math.pi / 2, n)
    for f in B['frames']: pass
    B['frames'] = [[xb, Z_LANE - 0.5, math.pi / 2, 0, 0.55, -1, 0, 0] for _ in range(n)]
    C = {'id': 'C', 'color': GRIGIA, 'frames': [[xc, Z_PARK, math.pi / 2, 0, 0.55, 0, 0, 0] for _ in range(n)]}
    # traffico di fronte continuo (motivo dell'arresto della blu)
    opp = traffico_opposto(n, D, [40, 58, 79, 101, 118, 140, 163, 181, 204, 226, 247, 268, 290])
    cars = [A, B, C] + opp
    nessun_urto(cars, n); controlla_urbana(cars, n, in_marcia={'B'})
    ov = [{'type': 'badge', 'car': 'A', 'label': 'A', 'color': CORALLO, 't0': 0.6, 't1': D},
          {'type': 'badge', 'car': 'B', 'label': 'B', 'color': BLU, 't0': 1.0, 't1': D},
          {'type': 'badge', 'car': 'C', 'label': 'C', 'color': GRIGIA, 't0': 1.4, 't1': D},
          {'type': 'sticker', 'text': 'ARRESTO · FERMATA · SOSTA', 'x': 540, 'y': 230, 'rot': -3, 't0': 0.3, 't1': T0[1], 'bg': GIALLO, 'size': 48},
          {'type': 'sticker', 'text': 'SCRIVI A, B, C', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'A = SOSTA', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 60},
          {'type': 'sticker', 'text': 'CONDUCENTE VIA', 'x': 540, 'y': 360, 'rot': 2, 't0': T0[2] + .8, 't1': T0[3], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': 'B = ARRESTO', 'x': 540, 'y': 230, 'rot': 3, 't0': T0[3] + .1, 't1': T0[4], 'bg': BLU, 'fg': '#fff', 'size': 60},
          {'type': 'sticker', 'text': 'FERMO PER IL TRAFFICO', 'x': 540, 'y': 360, 'rot': -2, 't0': T0[3] + .8, 't1': T0[4], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': 'C = FERMATA', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[4] + .1, 't1': T0[5], 'bg': GRIGIA, 'fg': '#fff', 'size': 60},
          {'type': 'sticker', 'text': 'CONDUCENTE A BORDO', 'x': 540, 'y': 360, 'rot': 2, 't0': T0[4] + .8, 't1': T0[5], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': '"MI ALLONTANO UN ATTIMO"', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[5] + .1, 't1': D, 'bg': GIALLO, 'size': 44},
          {'type': 'sticker', 'text': 'IN FERMATA = FALSO', 'x': 540, 'y': 350, 'rot': 3, 't0': T0[5] + 1.2, 't1': D, 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 52}]
    k = lambda *v: (lambda t: v)
    vista = (k(-42, 11, 3.5), k(8, 0, 1.4), 52)
    keys = [(0, k(-34, 2.2, 3.2), k(-20, 1.0, 3.4), 50), (1.6, *vista), (T0[2] - .2, *vista),
            (T0[2] + .7, k(-29.5, 3.6, .4), k(-20, .7, 4.2), 50), (T0[3] - .3, k(-29, 3.4, .6), k(-20, .7, 4.2), 50),
            (T0[3] + .7, k(5.5, 4.2, 3.0), k(17, .6, -.4), 52), (T0[4] - .3, k(6.2, 4.0, 3.2), k(17, .6, -.6), 52),
            (T0[4] + .7, k(21.5, 3.6, .6), k(31, .7, 4.0), 50), (T0[5] - .2, k(22, 3.4, .8), k(31, .7, 4.0), 50),
            (T0[5] + .8, k(-36, 12, 4), k(10, 0, 1.6), 52), (D, k(-33, 12.5, 4.2), k(12, 0, 1.6), 52)]
    sfx = [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]
    return {'road': {'type': 'rettilineo', 'half_r': HR_U, 'half_l': HL_U, 'passo': [18, 24], 'parcheggi': STALLO, 'stalli': 1}, 'cars': cars,
            'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': sfx}

# ------------------------------------------------------------------ FORMATO: clacson in citta' (21/12)
def clacson_citta(cp, tl, n):
    """CdS art. 156 c.3: nei centri abitati le segnalazioni acustiche sono vietate salvo i casi di effettivo e immediato
    pericolo. Quiz: 'quando al via libera il veicolo che precede tarda a ripartire e' opportuno evitare di suonare con insistenza' V,
    '... richiamare con il clacson l'attenzione' F. Scena: TU (rossa) ferma dietro la blu che non riparte; poi la blu parte,
    la rossa la segue; la grigia esce dallo stallo senza vederla: un colpo breve, la grigia si ferma, la rossa frena.
    Fasi: 0 domanda, 1 pausa, 2 verdetto, 3 esame + ripartenza, 4 pericolo + clacson, 5 finale."""
    T0 = [s['t0'] for s in tl]; D = n / FPS
    ta = T0[3] + 0.5                                   # la blu riparte
    tr = ta + 0.9                                      # la rossa la segue
    th = T0[4] + 3.6                                   # colpo di clacson (dopo 'non ti ha visto')
    v = 6.0
    s_h = 4.0 + v * (th - tr - 1.6)                    # strada fatta dalla rossa al clacson
    red, sr = auto_su_retta('rossa', ROSSA, n, [-2, 0, tr, tr + 1.6, th, th + 1.9, D],
                            [0, 0, 0, 4.0, s_h, s_h + 5.2, s_h + 5.2 + 0.001], -6.0, Z_LANE, 1, 0)
    blue, sb = auto_su_retta('blu', BLU, n, [-2, 0, ta, ta + 2.5, D], [0, 0, 0, 9.0, 9.0 + 11 * (D - ta - 2.5)], 0.0, Z_LANE, 1, 0)
    xg = -6.0 + s_h + 2.15 + 8.5 + 2.15                # grigia nello stallo, 8,5 m davanti al muso della rossa al clacson
    tg = th - 0.9                                       # la grigia inizia a uscire (freccia a sinistra) poco prima del clacson
    # la grigia esce dallo stallo con il modello a bicicletta: asse posteriore su un arco a sinistra (R 5,5 m), si ferma dopo 1,7 m
    grey = auto_ferma('grigia', GRIGIA, xg, Z_PARK, math.pi / 2, n)
    sg = pchip([-2, 0, tg, th + 0.5, th + 1.1, D], [0, 0, 0, 1.45, 1.7, 1.7 + 0.001])(np.arange(n) / FPS)
    kc = 1 / 5.5; xr0 = xg - P.C_OFF
    for i in range(n):
        a = kc * sg[i]; rx, rz = xr0 + math.sin(a) / kc, Z_PARK - (1 - math.cos(a)) / kc
        st = math.atan(P.PASSO * kc) if 0.02 < sg[i] < 1.69 else 0.0
        grey['frames'][i] = [round(rx + P.C_OFF * math.cos(a), 4), round(rz - P.C_OFF * math.sin(a), 4), round(math.pi / 2 + a, 5), round(st, 3),
                             0.0, 1 if i / FPS > tg - 1.5 else 0, round(float(sg[i]), 3), 0]
    gb = freni(sg, n)
    for i in range(n): grey['frames'][i][4] = round(gb[i], 3) if i / FPS > tg - 1.5 else 0.0
    parked = [auto_ferma(f'p{k}', c, x, Z_PARK, math.pi / 2, n) for k, (c, x) in enumerate(
        [(BIANCA, xg - 7.2), (VERDE, xg + 7.0), ('#d9a514', xg + 14.0), (BIANCA, -14.0), (VERDE, -21.0)])]
    opp = traffico_opposto(n, D, [50, 85, 120, 150, 190, 230, 270])
    cars = [red, blue, grey] + parked + opp
    nessun_urto(cars, n); controlla_urbana(cars, n, in_marcia={'rossa', 'blu'})
    # la blu ha gia' superato la grigia quando questa inizia a uscire; la rossa resta a 1 m o piu' dalla grigia
    assert blue['frames'][int(tg * FPS)][0] - L3 / 2 > xg + L3 / 2 + 3, 'la blu non ha ancora superato la grigia'
    dmin = min(math.dist(a, b) for i in range(int(tg * FPS), n, 3) for a in poligono(*red['frames'][i][:3]) for b in poligono(*grey['frames'][i][:3]))
    assert dmin > 1.0, f'rossa troppo vicina alla grigia ({dmin:.2f} m)'
    print(f'clacson: distanza minima rossa-grigia {dmin:.2f} m; grigia in x={xg:.1f}')
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': 0.8, 't1': T0[2]},
          {'type': 'sticker', 'text': 'È VERDE DA 3 SECONDI', 'x': 540, 'y': 230, 'rot': -3, 't0': 0.3, 't1': T0[1], 'bg': '#1e8a46', 'fg': '#fff', 'size': 50},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'NO', 'x': 540, 'y': 240, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 76},
          {'type': 'sticker', 'text': 'IN CITTÀ: SOLO PERICOLO IMMEDIATO', 'x': 540, 'y': 370, 'rot': 2, 't0': T0[2] + 1.2, 't1': T0[4], 'bg': GIALLO, 'size': 40},
          {'type': 'sticker', 'text': 'UN COLPO BREVE', 'x': 540, 'y': 240, 'rot': -2, 't0': th, 't1': T0[5], 'bg': '#1e8a46', 'fg': '#fff', 'size': 60},
          {'type': 'badge', 'car': 'grigia', 'label': '!', 'color': '#f59e0b', 't0': tg + .2, 't1': T0[5]}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]
    keys = [(0, lambda t: (rp(t)[0] - 7.5, 2.3, rp(t)[1] - .6), lambda t: (rp(t)[0] + 10, .9, rp(t)[1] + .2), 50),
            (T0[2] - .3, lambda t: (rp(t)[0] - 7.5, 2.3, rp(t)[1] - .6), lambda t: (rp(t)[0] + 10, .9, rp(t)[1] + .2), 50),
            (T0[2] + .8, lambda t: (rp(t)[0] - 10, 9, rp(t)[1] - 3.5), lambda t: (rp(t)[0] + 9, 0, rp(t)[1] + .8), 52),
            (T0[4] - .2, lambda t: (rp(t)[0] - 10, 9, rp(t)[1] - 3.5), lambda t: (rp(t)[0] + 9, 0, rp(t)[1] + .8), 52),
            (T0[4] + 1.0, lambda t: (rp(t)[0] - 7, 11, rp(t)[1] - 4.5), lambda t: (xg - 3, 0, 2.6), 52),
            (D, lambda t: (rp(t)[0] - 7, 11.5, rp(t)[1] - 4.5), lambda t: (xg - 3, 0, 2.6), 52)]
    sfx = [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))] + [(th, 'clacson')]
    return {'road': {'type': 'rettilineo', 'half_r': HR_U, 'half_l': HL_U, 'parcheggi': STALLO, 'stalli': 1, 'semaforo': 2.6}, 'cars': cars,
            'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': sfx}

# ------------------------------------------------------------------ FORMATO: parcheggio a S, errore n.1 in 3D (21/12)
def parcheggio_s_errore_3d(cp, tl, n):
    """come parcheggio_s_3d, ma prima l'errore n.1 (T.errore_s: troppo indietro dritto prima di girare a sinistra, la ruota
    posteriore destra arriva sul cordolo; traiettoria troncata da T.tronca, mai mostrata oltre). Fasi: 0 errore (hook),
    1 fermo + motivo, 2 passo 1 (riavvolgiamo, affiancati), 3..5 passi 2-4, 6 centrati e fine."""
    P.Y_MEZZERIA = 6.3
    g, statici, xA, xB = TT.manovra_s()
    ok, msg = TT.controlla(g, statici, 0.15, bordo_alto=P.Y_MEZZERIA - 0.15, bordo_basso=0.15)
    if not ok: raise SystemExit('PARCHEGGIO S: ' + msg)
    errore_vicino = cp.get('errore') == 'vicino'                     # errore n.3 (28/12): affiancato a mezzo metro, poi le stesse mosse giuste
    errore_presto = cp.get('errore') == 'presto'                     # errore n.4 (29/12): volante a destra con la coda ancora di fianco all'altra auto
    errore_lontano = cp.get('errore') == 'lontano'                   # errore n.5 (2/1): raddrizzato a 30 gradi invece di 45, resta a 1 m dal marciapiede
    if errore_vicino: err, punto = S.errore_s_vicino(g, statici, cp.get('dy_vicino', 0.5))
    elif errore_presto: err, punto = S.errore_s_destra_presto(g, statici, cp.get('anticipo', 2.1))
    elif errore_lontano: err, punto = S.errore_s_lontano(g, statici)
    else: err, punto = TT.errore_s(g, statici)
    HR = 6.3; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS
    fasi = {0: (err, 0.5, T1[0] - 0.4), 2: (g[1], T0[2] + .1, T1[2] - 0.5), 3: (g[2], T0[3] + .3, T1[3] - .4), 4: (g[3], T0[4] + .3, T1[4] - .4),
            5: (g[4], T0[5] + .3, T1[5] - .4), 6: (g[5], T0[6] + .3, T1[6] - 1.2)}
    tsw = quando(cp, tl, 3, 'Adesso') if errore_presto else T0[3]     # al passo 2 si va dritto finche' la voce non dice 'Adesso'
    if errore_presto: fasi[3], fasi[3.5] = (g[2][:1], T0[3] + .5, tsw - .5), (g[2][1:], tsw, T1[3] - .3)
    def posa(t):
        prec = None
        for k in sorted(fasi):
            segs, ta, tb = fasi[k]
            if t < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if t <= tb: return S.posa_segs(segs, t - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        t = i / FPS; x, y, th, st, retro = posa(t)
        cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th)
        if prev and math.dist(prev, (x, y)) < 1.0: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y)
        errore = t < T0[2]
        fr.append([cx, HR - cy, math.pi / 2 + th, st, 0, 1 if (t < T1[5] and not (T0[1] <= t < T0[2])) else 0, dist,
                   1 if retro and (t < T0[1] or T0[3] <= t < T1[5]) else 0])
    for i in range(n):
        mv = i > 0 and 1e-4 < math.dist(fr[i][:2], fr[i - 1][:2]) < 1.0
        fr[i][4] = 0.0 if mv else (0.55 if i > 3 else 0.0)
        fr[i] = [round(v, 4) if isinstance(v, float) else v for v in fr[i]]
    cars = [{'id': 'rossa', 'color': ROSSA, 'frames': fr}]
    cols = [BLU, GRIGIA]
    for k, (x, y, th, _) in enumerate(statici): cars.append(auto_ferma(f'p{k}', cols[k], x, HR - y, math.pi / 2 + th, n))
    for k, x in enumerate((xA + 9.5, xB - 9.0)):
        cars.append(auto_ferma(f'q{k}', [BIANCA, VERDE][k], x, HR - P.Y_PARK, math.pi / 2, n))
    px, pz = punto[0], HR - punto[1]; r = .55
    passi = ['1 · AFFIANCATI A 1 M', '2 · TUTTO A DESTRA', '3 · RUOTE DRITTE', '4 · TUTTO A SINISTRA', 'PARCHEGGIATO!']
    ov = [{'type': 'sticker', 'text': 'ERRORE N°3' if errore_vicino else 'ERRORE N°4' if errore_presto else 'ERRORE N°5' if errore_lontano else 'ERRORE N°1', 'x': 330, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 58},
          {'type': 'sticker', 'text': "TOCCHI L'AUTO!" if errore_presto else 'TROPPO LONTANO!' if errore_lontano else 'MARCIAPIEDE!', 'x': 560, 'y': 340, 'rot': 3, 't0': T1[0] - .4, 't1': T0[2], 'bg': GIALLO, 'size': 56},
          {'type': 'path', 'pts': [[px - r, pz - r], [px + r, pz + r]], 'color': '#ff3b3b', 't0': T1[0] - .4, 't1': T0[2], 'w': .22},
          {'type': 'path', 'pts': [[px - r, pz + r], [px + r, pz - r]], 'color': '#ff3b3b', 't0': T1[0] - .4, 't1': T0[2], 'w': .22},
          {'type': 'sticker', 'text': 'TROPPO VICINO: MEZZO METRO' if errore_vicino else 'HAI GIRATO TROPPO PRESTO' if errore_presto else 'RADDRIZZATO A 30°, NON 45°' if errore_lontano else 'TROPPO INDIETRO', 'x': 540, 'y': 450, 'rot': -2, 't0': T0[1] + .2, 't1': T0[2], 'bg': GIALLO, 'size': 44 if errore_vicino or errore_presto or errore_lontano else 52}]
    if errore_lontano:                                                 # niente X: quota di 1 m dal marciapiede; poi, al passo 2, le due direzioni a 30 (rosso) e 45 gradi (verde)
        ov = [o for o in ov if o.get('color') != '#ff3b3b']; xm = punto[0]; q30, q45 = err[2][0][-1], g[2][-1][0][-1]; print(f'errore n.5: fiancata a {punto[1]:.2f} m dal marciapiede')
        assert .9 < punto[1] < 1.1
        ov += [{'type': 'path', 'pts': [[xm, HR - punto[1] + .05], [xm, HR - .05]], 'color': '#ff3b3b', 't0': T1[0] - .7, 't1': T0[1] + 1.6, 'w': .16, 'senza_punta': 1}] + [{'type': 'path', 'pts': [[xm - .35, z_], [xm + .35, z_]], 'color': '#ff3b3b', 't0': T1[0] - .7, 't1': T0[1] + 1.6, 'w': .16, 'senza_punta': 1} for z_ in (HR - punto[1] + .05, HR - .08)]
        ti = (T0[3] + .3, T1[3] - .4); ov.append({'type': 'sticker', 'text': '1 METRO', 'x': 900, 'y': 820, 'rot': 0, 't0': T1[0] - .7, 't1': T0[1] + 1.6, 'bg': CORALLO, 'fg': '#fff', 'size': 46})
        for q_, col, lab, a_, x_, bg_ in ((q30, '#ff3b3b', '30°: NON BASTA', ti[1] - 2.4, 300, CORALLO), (q45, '#10d48e', '45°: ORA', ti[1] - .5, 300, '#1e8a46')):
            ov += [{'type': 'path', 'pts': [[q_[0] - 1.2 * math.cos(q_[2]), HR - q_[1] + 1.2 * math.sin(q_[2])], [q_[0] + 5.6 * math.cos(q_[2]), HR - q_[1] - 5.6 * math.sin(q_[2])]], 'color': col, 't0': a_, 't1': T0[4] + (.3 if col == '#10d48e' else -.5), 'w': .16},
                   {'type': 'sticker', 'text': lab, 'x': x_, 'y': 345, 'rot': 2, 't0': a_, 't1': ti[1] - .5 if col == '#ff3b3b' else T0[4], 'bg': bg_, 'fg': '#fff', 'size': 44}]
    if errore_presto:                                                  # linea a terra all'altezza della coda dell'auto accanto: rossa nell'errore, verde al passo 2
        xl = xA - L3 / 2; za, zb = HR - P.Y_PARK - P.LAR / 2 + .1, HR - g[1][0][0][0][1] - P.LAR / 2 - .5
        coda = [err[0][0][-1][0] - P.SBALZO_P, g[2][0][0][-1][0] - P.SBALZO_P]; print(f"coda rispetto a quella dell'altra auto quando si gira: errore {coda[0] - xl:+.2f} m, giusto {coda[1] - xl:+.2f} m")
        for col, ta, tb in (('#ff3b3b', .2, T0[1]), ('#10d48e', T0[2] + 1.5, T0[4])):
            ov.append({'type': 'path', 'pts': [[xl, za], [xl, zb]], 'color': col, 't0': ta, 't1': tb, 'w': .13, 'y': .01, 'senza_punta': 1})
    if errore_vicino:                                                  # distanza laterale misurata a terra: 50 cm (rosso) all'inizio, 1 m (verde) al passo 1
        xq, za = statici[0][0] - .4, HR - P.Y_PARK - P.LAR / 2; zg = HR - g[2][0][0][0][1] + P.LAR / 2; zv = zg + cp.get('dy_vicino', 0.5)
        print(f'distanza laterale: sbagliata {za - zv:.2f} m, giusta {za - zg:.2f} m')
        for z1, col, ta, tb, lab, bg in ((zv, '#ff3b3b', .2, 1.5, '50 CM', CORALLO), (zg, '#10d48e', T1[2] - 2.2, T1[2], '1 METRO', '#1e8a46')):
            ov += [{'type': 'path', 'pts': [[xq, za], [xq, z1 + .25]], 'color': col, 't0': ta, 't1': tb, 'w': .14, 'y': .01},
                   {'type': 'sticker', 'text': lab, 'x': 440, 'y': 890, 'rot': 0, 't0': ta, 't1': tb, 'bg': bg, 'fg': '#fff', 'size': 46}]
    for k in range(5):
        ov.append({'type': 'sticker', 'text': passi[k], 'x': 420, 'y': 230, 'rot': -2 if k % 2 else 2, 't0': T0[k + 2], 't1': T1[k + 2] if k < 4 else D,
                   'bg': GIALLO if k < 4 else '#1e8a46', 'fg': INK if k < 4 else '#fff', 'size': 48})
    if errore_presto:
        p2 = next(o for o in ov if o.get('text') == passi[1]); p2['t0'] = tsw; p2['text'] = '2B · TUTTO A DESTRA'
        ov.append({**p2, 'text': '2A · INDIETRO DRITTO', 'rot': 2, 't0': T0[3], 't1': tsw})
    ov.append({'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[2], 't1': T1[5],
               'labels': [[T0[2], tsw, 'DRITTO'], [tsw, T0[4], 'TUTTO A DESTRA'], [T0[4], T0[5], 'DRITTO'], [T0[5], T1[5], 'TUTTO A SINISTRA']]})
    ov.append({'type': 'sticker', 'text': 'R', 'x': 900, 'y': 560, 'rot': 0, 't0': T0[3], 't1': T1[5], 'bg': CORALLO, 'fg': '#fff', 'size': 48})
    xc = (xA + xB) / 2; zc = HR - P.Y_PARK
    alto = lambda t: (xc - 12.0, 14.5, zc - 6.0); guarda = lambda t: (xc - .3, 0, zc - .8)
    vicino = lambda t: (xc - 10.0, 12.0, zc - 5.2); punta = lambda t: (xc - .6, 0, zc - .4)
    if errore_vicino:                       # all'inizio si deve vedere bene lo spazio tra le due auto affiancate
        inizio = [(0, lambda t: (xc - 9.5, 12.5, zc - 6.4), lambda t: (xc + 1.4, 0, zc - 1.7), 50), (1.5, lambda t: (xc - 9.5, 12.5, zc - 6.4), lambda t: (xc + 1.4, 0, zc - 1.7), 50), (3.2, vicino, punta, 50)]
    elif errore_presto: inizio = [(0, lambda t: (xc - 8.5, 11.5, zc - 7.0), lambda t: (xc + 3.4, 0, zc - 2.1), 50), (T1[0], lambda t: (xc - 7.2, 10.5, zc - 6.4), lambda t: (xc + 3.0, 0, zc - 1.9), 50), (T0[2] - .2, lambda t: (xc - 7.2, 10.5, zc - 6.4), lambda t: (xc + 3.0, 0, zc - 1.9), 50)]
    elif errore_lontano: inizio = [(0, lambda t: (xc - 9.0, 13.0, zc - 7.2), lambda t: (xc + 1.6, 0, zc - 2.0), 50), (T1[0] - .9, lambda t: (xc - 8.6, 11.5, zc - 5.2), lambda t: (xc + .2, 0, zc - .6), 48), (T0[2] - .2, lambda t: (xc - 8.4, 11.0, zc - 5.0), lambda t: (xc + .2, 0, zc - .6), 48)]
    else: inizio = [(0, vicino, punta, 50)]
    if errore_presto or errore_lontano: guarda = lambda t: (xc - .3, 0, zc - 1.5)
    keys = inizio + ([] if errore_presto else [(T0[2] - .1, vicino, punta, 50)]) + [
            (T0[2] + .9, alto, guarda, 50), (T1[5], lambda t: (xc - 10.5, 15.5, zc - 5.0), lambda t: (xc - .2, 0, zc - .4), 50),
            (D, lambda t: (xc - 7.5, 12.5, zc - 4.0), lambda t: (xc + .6, 0, zc), 50)]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': 3.5}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': []}

# ------------------------------------------------------------------ percorsi con curve (27/12)
def percorso(x, z, yaw, tratti, ds=0.02):
    """punti (x, z, yaw, curvatura) dell'ASSE POSTERIORE lungo tratti (lunghezza, curvatura; + = sinistra), passo ds"""
    out = [(x, z, yaw, 0.0)]
    for lun, k in tratti:
        for _ in range(int(round(lun / ds))):
            ym = yaw + k * ds / 2; x += math.sin(ym) * ds; z += math.cos(ym) * ds; yaw += k * ds
            out.append((x, z, yaw, k))
    return out

def auto_su_percorso(cid, col, n, tk, sk, pts, ds=0.02, blink=None):
    """auto con il modello a bicicletta: l'asse posteriore segue pts, s(t) monotona; il centro sta C_OFF davanti all'asse"""
    s = pchip(tk, sk)(np.arange(n) / FPS); br = freni(s, n); fr = []
    assert s[-1] <= (len(pts) - 1) * ds, f'{cid}: percorso troppo corto ({s[-1]:.1f} m)'
    m = int(1.2 / ds)
    for i in range(n):
        j = int(s[i] / ds); u = s[i] / ds - j; a, b = pts[j], pts[min(j + 1, len(pts) - 1)]
        x, z, yaw = (a[q] + (b[q] - a[q]) * u for q in range(3))
        k = np.mean([p[3] for p in pts[max(0, j - m):j + m + 1:10]])               # sterzo graduale, solo per le ruote disegnate
        fr.append([round(x + P.C_OFF * math.sin(yaw), 4), round(z + P.C_OFF * math.cos(yaw), 4), round(yaw, 5), round(math.atan(P.PASSO * k), 4),
                   round(br[i], 3), blink(i / FPS) if blink else 0, round(float(s[i]), 3), 0])
    return {'id': cid, 'color': col, 'frames': fr}

# ------------------------------------------------------------------ FORMATO: quiz, stesso triangolo per due auto (27/12)
def incrocio_triangoli(cp, tl, n):
    """Figura ministeriale 633 ruotata di 90 gradi: 'l'ordine di transito dei veicoli e': N, A, R' V; 'il veicolo A puo' transitare
    prima del veicolo R, ma dopo il veicolo N' V; 'N, R, A' F; 'A ed R devono, se necessario, fermarsi' V.
    TU = R (da sud, triangolo, svolti a sinistra), blu = A (di fronte, triangolo, dritto), gialla = N (da destra, senza triangolo,
    svolta a sinistra). Fasi: 0 domanda, 1 chi fa cosa, 2 pausa, 3 gialla, 4 blu, 5 tu, 6 regola."""
    HALF, ln, R = 4.0, 2.0, 5.5; T0 = [s['t0'] for s in tl]; D = n / FPS; fermo = HALF + 1.6 + L3 / 2
    arco = R * math.pi / 2
    def svolta(x, z, yaw, dist):                      # parte con il CENTRO a 'dist' dal punto di arresto
        rett = dist + fermo + P.C_OFF - (R - ln)      # asse posteriore fino all'inizio dell'arco
        return percorso(x, z, yaw, [(rett, 0), (arco, 1 / R), (120, 0)])
    qr, qg, qb = 24.0, 27.0, 25.0
    fine = lambda t, v: v * max(0.5, D - t)
    red = auto_su_percorso('rossa', ROSSA, n, [-2, 0, 3.4, T0[5] + .2, T0[5] + 4.2, max(D, T0[5] + 4.3)], [0, 0, qr, qr, qr + 17, qr + 17 + fine(T0[5] + 4.2, 6)],
                           svolta(ln, fermo + P.C_OFF + qr, math.pi, qr), blink=lambda t: -1 if t > 1.0 and t < T0[5] + 3.6 else 0)
    # la gialla esce verso sud: accelera via
    yel = auto_su_percorso('gialla', '#e0a91c', n, [-2, 0, 3.7, T0[3] + .2, T0[3] + 3.9, T0[3] + 7.5, D + 1], [0, 0, qg, qg, qg + 17, qg + 48, qg + 48 + 3 * (D - T0[3] - 6.5)],
                           svolta(fermo + P.C_OFF + qg, -ln, -math.pi / 2, qg), blink=lambda t: -1 if t > 1.0 and t < T0[3] + 3.4 else 0)
    blue, _ = auto_su_retta('blu', BLU, n, [-2, 0, 3.6, T0[4] + .3, T0[4] + 4.0, T0[4] + 8, D + 1], [0, 0, qb, qb, qb + 20, qb + 50, qb + 50 + 3 * (D - T0[4] - 7)], -ln, -fermo - qb, 0, 1)
    cars = [red, blue, yel]; nessun_urto(cars, n)
    for i in range(n):                                # in attesa: muso prima dei triangoli a terra; in curva: mai sul marciapiede ne' nella corsia opposta
        for c in cars:
            for x, z in poligono(*c['frames'][i][:3]):
                assert min(abs(x), abs(z)) < HALF - 0.1, f"{c['id']} sul marciapiede a {i / FPS:.2f}s"
    k = int(T0[2] * FPS); assert all(max(abs(c['frames'][k][0]), abs(c['frames'][k][1])) - L3 / 2 > HALF + 1.4 for c in cars), 'auto oltre la linea'
    lib = lambda c, t: min(max(abs(x), abs(z)) for x, z in poligono(*c['frames'][int(t * FPS)][:3]))
    t_b = next(i for i in range(int(T0[4] * FPS), n) if max(abs(blue['frames'][i][1]), 0) < fermo - .3) / FPS
    t_r = next(i for i in range(int(T0[5] * FPS), n) if red['frames'][i][1] < fermo - .3) / FPS
    assert lib(yel, t_b) > HALF and lib(blue, t_r) > HALF, "la precedente non ha ancora liberato l'incrocio"
    q = [(R - R * math.cos(a), R * math.sin(a)) for a in np.linspace(0, math.pi / 2, 14)]
    pr = [[ln, HALF + 1]] + [[ln - a, R - ln - b] for a, b in q] + [[-HALF - 4, -ln]]
    pg = [[HALF + 1, -ln]] + [[R - ln - b, -ln + a] for a, b in q] + [[-ln, HALF + 4]]
    pb = [[-ln, -HALF - 1], [-ln, HALF + 4]]
    G, A2 = '#e0a91c', '#10d48e'
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .6, 't1': T0[6]},
          {'type': 'sticker', 'text': 'STESSO TRIANGOLO', 'x': 540, 'y': 230, 'rot': -3, 't0': 0.3, 't1': T0[1], 'bg': GIALLO, 'size': 56},
          {'type': 'path', 'pts': pr, 'color': ROSSA, 't0': T0[1] + .1, 't1': T0[3], 'w': .3},
          {'type': 'path', 'pts': pb, 'color': BLU, 't0': T0[1] + 1.4, 't1': T0[3], 'w': .3, 'y': .004},
          {'type': 'path', 'pts': pg, 'color': G, 't0': T0[1] + 2.9, 't1': T0[3], 'w': .3, 'y': .008},
          {'type': 'sticker', 'text': "SCRIVI L'ORDINE", 'x': 540, 'y': 455, 'rot': 2, 't0': T0[2], 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[2], 't1': T0[3]},
          {'type': 'sticker', 'text': '1ª GIALLA', 'x': 230, 'y': 230, 'rot': -4, 't0': T0[3] + .2, 't1': D, 'bg': G, 'size': 46},
          {'type': 'sticker', 'text': '2ª BLU', 'x': 560, 'y': 230, 'rot': 3, 't0': T0[4] + .2, 't1': D, 'bg': BLU, 'fg': '#fff', 'size': 46},
          {'type': 'sticker', 'text': '3ª TU', 'x': 850, 'y': 230, 'rot': -2, 't0': T0[5] + .2, 't1': D, 'bg': ROSSA, 'fg': '#fff', 'size': 46},
          {'type': 'path', 'pts': pg, 'color': A2, 't0': T0[3] + .1, 't1': T0[3] + 3.0, 'w': .5},
          {'type': 'path', 'pts': pb, 'color': A2, 't0': T0[4] + .1, 't1': T0[4] + 3.0, 'w': .5},
          {'type': 'path', 'pts': pr, 'color': A2, 't0': T0[5] + .1, 't1': T0[5] + 3.0, 'w': .5},
          {'type': 'path', 'pts': pr, 'color': ROSSA, 't0': T0[6] + .3, 't1': D, 'w': .3},
          {'type': 'path', 'pts': pb, 'color': BLU, 't0': T0[6] + .3, 't1': D, 'w': .5, 'y': .004},
          {'type': 'sticker', 'text': 'CHI GIRA A SINISTRA ASPETTA', 'x': 540, 'y': 370, 'rot': -2, 't0': T0[6], 't1': D, 'bg': GIALLO, 'size': 46}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]
    dietro = lambda t: (rp(t)[0] + 1.0, 2.7, rp(t)[1] + 8.2); avanti = lambda t: (rp(t)[0] - .3, 1.2, rp(t)[1] - 6)
    alto, centro = (lambda t: (9.0, 22.0, 17.5)), (lambda t: (1.5, 0, .6))
    keys = [(0, dietro, avanti, 52), (T0[1] - 1.2, dietro, avanti, 52), (T0[1] + .3, alto, centro, 54),
            (T0[6], lambda t: (9.0 - .4 * (t - T0[6]), 22.0, 17.5), centro, 54), (D, lambda t: (9.0 - .4 * (t - T0[6]), 22.0, 17.5), centro, 54)]
    return {'road': {'type': 'incrocio', 'rw': 2 * HALF, 'dare_precedenza': ['sud', 'nord']}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(T0[2] + j, 'tick') for j in range(int(T0[3] - T0[2]))]}

# ------------------------------------------------------------------ FORMATO: corsia centrale in autostrada (27/12)
def corsia_centrale(cp, tl, n):
    """CdS art. 143 c.5 e quiz ministeriale (fig. 552): 'Su carreggiate a tre corsie per senso di marcia i veicoli a motore devono, di norma,
    percorrere la corsia piu' libera a destra' V. x = posizione rispetto a un punto che viaggia a 120 km/h; la strada scorre (scroll).
    Fasi: 0 domanda (tu al centro, destra vuota), 1 pausa, 2 no: rientri a destra, 3 superi il camion, 4 rientri, 5 esame, 6 finale."""
    DX, CE, SX, V0 = 3.75, 0.0, -3.75, 120 / 3.6; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    td, ts, tr = T0[2] + 1.2, T0[3] + .6, T0[4] + .7          # inizio dei tre cambi di corsia
    CAMB = 3.4
    def lat(q):
        z = CE + (DX - CE) * smooth(td, td + CAMB, q); z += (CE - DX) * smooth(ts, ts + CAMB, q); return z + (DX - CE) * smooth(tr, tr + CAMB, q)
    def auto(cid, col, xs, zs, blink=None, tipo=None):
        v = np.full(n, V0); vz = np.gradient(zs) * FPS; fr = []
        for i in range(n):
            fr.append([round(float(xs[i]), 3), round(float(zs[i]), 4), round(math.pi / 2 - math.atan2(vz[i], v[i]), 5), 0, 0,
                       blink(t[i]) if blink else 0, round(float((xs[i] + V0 * t[i]) % (2 * math.pi * .365 * 1000)), 3), 0])
        c = {'id': cid, 'color': col, 'frames': fr}
        if tipo: c['tipo'] = tipo
        return c
    def fr_red(q):
        if td - 1.3 < q < td + CAMB - .3: return 1
        if ts - 1.0 < q < ts + CAMB - .3: return -1
        if tr - 1.0 < q < tr + CAMB - .3: return 1
        return 0
    zr = np.array([lat(q) for q in t]); red = auto('rossa', ROSSA, np.zeros(n), zr, fr_red)
    # auto a sinistra a 130 km/h (limite), opposte a 120; il camion (80 km/h) e' affiancato alla rossa a meta' strada tra i due cambi di corsia
    tm = (ts + CAMB + tr) / 2 - .2; vc = -(V0 - 80 / 3.6)
    xc = vc * (t - tm); cam = auto('camion', '#1c5fa8', xc, np.full(n, DX), tipo='camion')
    xb = -13 + 2.7 * t; bianca = auto('bianca', BIANCA, xb, np.full(n, SX))
    xk = -75 + 2.7 * t; blu = auto('blu', BLU, xk, np.full(n, SX))
    opp = [auto(f'opp{k}', c, 170 - ((60 * t + k * 75) % 300), np.full(n, -15.4 + z)) for k, (c, z) in enumerate([(GRIGIA, -3.75), (VERDE, 0), (BIANCA, -3.75), ('#d9a514', 0)])]
    for c in opp:
        for f in c['frames']: f[2] = -math.pi / 2; f[6] = -f[6]
    # controlli: corsie, distanza dal camion mentre si e' nella sua corsia (muso-coda) e nessun urto
    dmin = 1e9
    for i in range(n):
        gx = abs(xc[i]) - 7 - L3 / 2; gz = abs(zr[i] - DX) - 1.25 - W3 / 2
        if gz < .5: dmin = min(dmin, gx)
        assert gx > .3 or gz > .5, f'troppo vicino al camion a {t[i]:.2f}s'
        for q in (xb, xk): assert abs(q[i]) > 8 or zr[i] > -.2, 'auto a sinistra troppo vicina'
    assert dmin > 24, f'distanza dal camion in corsia {dmin:.1f} m'
    vis = xc[int(T0[0])]; print(f'autostrada: distanza minima dal camion nella stessa corsia {dmin:.1f} m; camion a {vis:.0f} m all inizio')
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .6, 't1': T0[2]},
          {'type': 'sticker', 'text': 'DESTRA LIBERA', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 58},
          {'type': 'path', 'pts': [[4, DX], [26, DX]], 'color': '#10d48e', 't0': .8, 't1': T0[1], 'w': .7},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'NO', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 76},
          {'type': 'sticker', 'text': 'CORSIA PIÙ LIBERA A DESTRA', 'x': 540, 'y': 365, 'rot': 2, 't0': T0[2] + 1.0, 't1': T0[3], 'bg': GIALLO, 'size': 44},
          {'type': 'sticker', 'text': 'CENTRO E SINISTRA = SORPASSO', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[3] + .1, 't1': T0[4], 'bg': GIALLO, 'size': 44},
          {'type': 'sticker', 'text': 'POI TORNI A DESTRA', 'x': 540, 'y': 230, 'rot': 3, 't0': T0[4] + .1, 't1': T0[5], 'bg': '#1e8a46', 'fg': '#fff', 'size': 54},
          {'type': 'sticker', 'text': "ALL'ESAME: VERO", 'x': 540, 'y': 230, 'rot': -2, 't0': T0[5] + .1, 't1': D, 'bg': '#1e8a46', 'fg': '#fff', 'size': 56}]
    k = lambda *v: (lambda q: v)
    keys = [(0, k(-11.0, 5.0, 1.2), k(6, .2, 1.1), 54), (T0[1], k(-10.8, 5.8, 1.3), k(6, .2, 1.1), 54), (T0[2], k(-10.8, 5.8, 1.3), k(6, .2, 1.1), 54),
            (T0[3] - .3, k(-12.0, 9.0, -1.5), k(9, 0, 1.6), 54), (T0[3] + 1.5, k(-15.5, 11.5, -3.0), k(9, 0, 1.6), 54), (T0[4] + 1.0, k(-14.5, 11.5, -3.0), k(7, 0, 1.6), 54),
            (T0[5], k(-11.5, 5.8, 1.8), k(6, .2, 2.4), 54), (D, k(-11.0, 5.2, 2.4), k(6, .2, 2.7), 54)]
    return {'road': {'type': 'autostrada'}, 'scroll': [round(V0 * i / FPS, 3) for i in range(n)], 'cars': [red, cam, bianca, blu] + opp, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: pettine, di muso o in retromarcia? (27/12)
def pettine_ab(cp, tl, n):
    """Traiettorie di lungo_parcheggi_tutti (manovra_pettine_retro + manovra_uscita_pettine, controllo 15 cm). A = verde, entrata di muso;
    B = blu, entrata in retromarcia. Quiz ministeriali: in retromarcia si da' la precedenza a tutti i veicoli V; chi si immette nella
    circolazione da' la precedenza a chi transita V. Mondo: z = 5 - y del modello; corsia a senso unico verso +x.
    Fasi: 0 domanda, 1 pausa, 2 A esce in retromarcia, 3 B esce di muso, 4..6 i tre passi dell'entrata in retromarcia, 7 finale."""
    g, st = TT.manovra_pettine_retro(); HR = 5.0
    ok, msg = TT.controlla(g, st, 0.15, bordo_alto=11.4, bordo_basso=0.15)
    if not ok: raise SystemExit('PETTINE: ' + msg)
    us = TT.manovra_uscita_pettine(g, st); us = us[1] + us[2] + us[3]
    T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; DM = max(abs(q[3]) for s in g[2] for q in s[0])
    dentro = g[4][-1][0][-1]; xA = -TT.POSTO
    tpA, tpB = T0[2] + 3.6, T0[3] + 1.4                      # istanti in cui le auto di passaggio sono davanti ad A e a B
    tu = tpB + 1.0                                           # B parte dopo
    fasi = {4: (g[1], T0[4], T1[4] - .5), 5: (g[2], T0[5] + .3, T1[5] - .2), 6: (g[3] + g[4], T0[6] + .1, T1[6] - .5)}
    def posa(t):
        if t < T0[4]: return S.posa_segs(us, t - tu, T0[4] - .1 - tu) if t > tu else (*dentro, False)
        prec = None
        for k in sorted(fasi):
            segs, ta, tb = fasi[k]
            if t < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if t <= tb: return S.posa_segs(segs, t - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        t = i / FPS; x, y, th, sz, retro = posa(t); cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th)
        mv = prev and 1e-4 < math.dist(prev, (x, y)) < 1.0
        if mv: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y); acceso = t >= T0[3] and t < T1[6] - .3
        fr.append([round(cx, 4), round(HR - cy, 4), round(math.pi / 2 + th, 5), round(sz, 4), 0.0 if mv else (.55 if acceso else 0.0),
                   1 if acceso and t > T0[3] + .3 else 0, round(dist, 3), 1 if retro and T0[5] <= t < T1[6] - .3 else 0])
    blu = {'id': 'blu', 'color': BLU, 'frames': fr}
    # A (verde, di muso nel posto accanto): retromarcia dritta di 1,3 m, si ferma e lascia passare; al cambio di scena e' di nuovo nel posto
    sA = pchip([-1, 0, T0[2] + .9, T0[2] + 2.6, D + 9], [0, 0, 0, 1.3, 1.3001])(np.arange(n) / FPS); fa = []
    for i in range(n):
        t = i / FPS; dentroA = t < T0[2] or t >= T0[3]; s = 0.0 if dentroA else float(sA[i]); mv = T0[2] + .9 < t < T0[2] + 2.6
        fa.append([xA, round(HR - 2.6 - s, 4), 0.0, 0, 0.0 if dentroA or mv else .55, 0 if dentroA else 1, round(-s, 3), 0 if dentroA or t < T0[2] + .4 else 1])
    verde = {'id': 'verde', 'color': VERDE, 'frames': fa}
    cols = [BIANCA, GRIGIA, '#8c2f2a', BIANCA, GRIGIA, '#35506e', '#c9c2b2']
    parked = [auto_ferma(f'p{j}', cols[j % 7], x, HR - y, 0.0, n) for j, (x, y, th, _) in enumerate(q for q in st if abs(q[0] - xA) > .1)]
    parked += [auto_ferma(f'q{j}', c, k_ * TT.POSTO, HR - 2.6, yw, n) for j, (c, k_, yw) in enumerate([(BIANCA, -6, 0.0), (ROSSA, -7, 0.0), (GRIGIA, 5, 0.0), (BIANCA, 6, 0.0)])]
    def passa(cid, col, tp, xp, v=6.0):                      # auto in transito nella corsia, davanti a xp all'istante tp
        f = []
        for i in range(n):
            x = xp + v * (i / FPS - tp); f.append([round(x, 3), HR - 8.9, math.pi / 2, 0, 0, 0, round(x + 200, 3), 0])
        return {'id': cid, 'color': col, 'frames': f}
    g1, g2 = passa('gialla', '#e0a91c', tpA, xA), passa('rossa', ROSSA, tpB, 0.0)
    cars = [blu, verde, g1, g2] + parked
    for i in range(n):                                       # le auto in transito spariscono lontano quando inizia la manovra di entrata
        if i / FPS >= T0[4]:
            for c in (g1, g2): c['frames'][i][0] = 90.0 + 6 * (c is g2)
    nessun_urto(cars, n, marg=0.28)
    lato = (HR - 2.6 - 1.3 - L3 / 2) - (HR - 8.9 + W3 / 2)
    assert lato > 1.0, f'A troppo vicina a chi passa ({lato:.2f} m)'
    print(f'pettine: spazio tra la coda di A e chi passa {lato:.2f} m')
    ov = [{'type': 'badge', 'car': 'verde', 'label': 'A', 'color': VERDE, 't0': .5, 't1': T0[3]}, {'type': 'badge', 'car': 'blu', 'label': 'B', 'color': BLU, 't0': .9, 't1': T0[4] - .1},
          {'type': 'badge', 'car': 'blu', 'label': 'TU', 'color': BLU, 't0': T0[4] + .1, 't1': T0[5] + .3},
          {'type': 'sticker', 'text': 'DI MUSO O IN RETRO?', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 54},
          {'type': 'sticker', 'text': 'SCRIVI A O B', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'A: ESCI ALL\'INDIETRO', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[2] + .1, 't1': T0[3], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 52},
          {'type': 'sticker', 'text': 'B: ESCI GUARDANDO AVANTI', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[3] + .1, 't1': T0[4], 'bg': '#1e8a46', 'fg': '#fff', 'size': 46},
          {'type': 'sticker', 'text': '1 · SUPERA IL POSTO', 'x': 390, 'y': 230, 'rot': -2, 't0': T0[4] + .1, 't1': T0[5], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': '2 · TUTTO A DESTRA', 'x': 390, 'y': 230, 'rot': 2, 't0': T0[5] + .1, 't1': T0[6], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': '3 · RUOTE DRITTE', 'x': 390, 'y': 230, 'rot': -2, 't0': T0[6] + .1, 't1': T0[7], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': 'CHI ESCE DÀ LA PRECEDENZA', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[7] + .1, 't1': D, 'bg': '#1e8a46', 'fg': '#fff', 'size': 46},
          {'type': 'volante', 'car': 'blu', 'max': DM, 't0': T0[4] + .1, 't1': T1[6], 'labels': [[T0[4], T0[5], 'DRITTO'], [T0[5], T0[6], 'TUTTO A DESTRA'], [T0[6], T1[6], 'DRITTO']]},
          {'type': 'sticker', 'text': 'R', 'x': 900, 'y': 560, 'rot': 0, 't0': T0[5], 't1': T1[6], 'bg': CORALLO, 'fg': '#fff', 'size': 48}]
    k = lambda *v: (lambda t: v); e = 1 / FPS
    keys = [(0, k(3.8, 3.4, -8.2), k(-1.3, .6, 2.0), 52), (T0[2] - e, k(2.6, 4.0, -8.6), k(-1.3, .6, 2.0), 52),
            (T0[2], k(3.2, 8.4, -11.5), k(-2.6, 0, -.2), 52), (T0[3] - e, k(3.8, 8.4, -11.2), k(-2.5, 0, -.2), 52),
            (T0[3], k(-8.0, 8.4, -9.5), k(.8, 0, -.6), 54), (T0[4] - e, k(-8.0, 8.4, -9.5), k(1.8, 0, -.8), 54),
            (T0[4], k(-4.5, 15.5, -13.0), k(2.0, 0, -1.0), 52), (T1[6], k(-4.0, 15.0, -13.0), k(1.6, 0, -.8), 52), (D, k(-4.0, 6.5, -10.5), k(-.4, 0, 1.2), 50)]
    return {'road': {'type': 'pettine'}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: quiz, fermarsi davanti a un passo carrabile (28/12)
def passo_carrabile(cp, tl, n):
    """CdS art. 158 c.2 (sosta vietata allo sbocco dei passi carrabili) e quiz ministeriali: 'In corrispondenza del passo carrabile e' consentita
    la fermata' V; '... e' consentita la sosta' F; figura 90 'consente la fermata, purche' il veicolo non sia di intralcio' V;
    'La fermata e' vietata allo sbocco dei passi carrabili' F. Confronto con il divieto di fermata (croce).
    Fasi: 0 domanda (la rossa accosta), 1 pausa, 2 si': l'amico e' sceso, 3 sosta: chi guida se ne va e la blu non esce, 4 croce, 5 esame."""
    HR, HL, ZA = 5.5, 3.3, 5.5 - 0.40 - W3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; a, b = 4.0, 9.4; xm = (a + b) / 2
    s0 = 30.0
    red, _ = auto_su_retta('rossa', ROSSA, n, [-2, 0, 4.6, D + 1], [-15, 0, s0, s0 + .001], xm - s0, Z_LANE, 1, 0,
                           lat=lambda s: -(ZA - Z_LANE) * smooth(s0 - 17, s0 - 3, s), blink=lambda t: 1 if .4 < t < 4.6 else (2 if T0[1] - .4 < t < T0[3] else 0))
    for i in range(n):
        if i / FPS >= T0[3]: red['frames'][i][4] = 0.0             # in sosta: spenta, niente luci di stop
    blu = auto_ferma('blu', BLU, xm, HR + 11.5, math.pi, n)        # nel cortile, muso verso la strada
    sb = pchip([-1, 0, T0[3] + 1.6, T0[3] + 4.2, D + 1], [0, 0, 0, 5.6, 5.601])(np.arange(n) / FPS); fb = freni(sb, n)
    blu['frames'] = [[xm, round(HR + 11.5 - float(sb[i]), 4), math.pi, 0, round(fb[i], 3) if sb[i] > .1 else 0, 0, round(float(sb[i]), 3), 0] for i in range(n)]
    ferme = [auto_ferma('p0', GRIGIA, xm - 17.5, ZA, math.pi / 2, n), auto_ferma('p1', BIANCA, xm + 9.5, ZA, math.pi / 2, n), auto_ferma('p2', VERDE, xm + 15.3, ZA, math.pi / 2, n)]
    opp = traffico_opposto(n, D, [38, 74, 121, 168, 214, 262, 311])
    cars = [red, blu] + ferme + opp; nessun_urto(cars, n)
    for i in range(n):
        pz = [q[1] for q in poligono(*red['frames'][i][:3])]; assert min(pz) > 0.1 and max(pz) < HR - 0.15, f'rossa fuori posto a {i / FPS:.2f}s'
    xs = [q[0] for q in poligono(*red['frames'][-1][:3])]; assert a < min(xs) and max(xs) < b, 'la rossa non sta tutta davanti al passo carrabile'
    def cammina(t0, pts, v, t1):                                   # persona che cammina lungo pts da t0; prima e' ferma nel primo punto; visibile da t0 a t1
        L = [0.0]
        for p, q in zip(pts, pts[1:]): L.append(L[-1] + math.dist(p, q))
        fr = []
        for i in range(n):
            t = i / FPS; s = min(L[-1], max(0.0, v * (t - t0 - .4))); k = max(j for j in range(len(pts) - 1) if L[j] <= s); u = (s - L[k]) / (L[k + 1] - L[k])
            x, z = (pts[k][j] + (pts[k + 1][j] - pts[k][j]) * u for j in (0, 1)); yaw = math.atan2(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
            fr.append([round(x, 3), round(z, 3), round(yaw, 3), round(s, 3), 1 if t0 <= t < t1 else 0, 1 if 0 < s < L[-1] else 0])
        return fr
    amico = cammina(T0[2], [(xm + .3, HR + .55), (xm + .5, HR + 1.7), (b + 7, HR + 1.7), (b + 16, HR + 1.7)], 1.3, T0[3])
    guida = cammina(T0[3], [(xm - 3.0, HR + .7), (xm - 4.4, HR + 1.7), (xm - 22, HR + 1.7)], 1.4, T0[4])
    persone = [{'id': 'amico', 'maglia': '#e0a91c', 'pantaloni': '#2f3f5c', 'frames': amico}, {'id': 'guida', 'maglia': '#c8102e', 'pantaloni': '#33353a', 'frames': guida}]
    V_, C_ = '#1e8a46', CORALLO
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[1]},
          {'type': 'sticker', 'text': 'PASSO CARRABILE', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 58},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'FERMATA: SÌ', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': V_, 'fg': '#fff', 'size': 66},
          {'type': 'sticker', 'text': 'SENZA INTRALCIARE', 'x': 540, 'y': 370, 'rot': 2, 't0': T0[2] + 3.4, 't1': T0[3], 'bg': GIALLO, 'size': 46},
          {'type': 'sticker', 'text': 'SOSTA: VIETATA', 'x': 540, 'y': 230, 'rot': 3, 't0': T0[3] + .1, 't1': T0[4], 'bg': C_, 'fg': '#FFF6E8', 'size': 66},
          {'type': 'img', 'img': 'passo_carrabile', 'x': 285, 'y': 560, 'h': 560, 'rot': -3, 't0': T0[4] + .1, 't1': T0[5]},
          {'type': 'img', 'img': 'fermata', 'x': 785, 'y': 560, 'h': 410, 'rot': 3, 't0': T0[4] + .9, 't1': T0[5]},
          {'type': 'sticker', 'text': 'FERMATA SÌ', 'x': 285, 'y': 920, 'rot': -2, 't0': T0[4] + .3, 't1': T0[5], 'bg': V_, 'fg': '#fff', 'size': 42},
          {'type': 'sticker', 'text': 'FERMATA NO', 'x': 785, 'y': 920, 'rot': 2, 't0': T0[4] + 2.2, 't1': T0[5], 'bg': C_, 'fg': '#FFF6E8', 'size': 42},
          {'type': 'sticker', 'text': '"FERMATA VIETATA" = FALSO', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[5] + 5.2, 't1': D, 'bg': C_, 'fg': '#FFF6E8', 'size': 46},
          {'type': 'img', 'img': 'passo_carrabile', 'x': 540, 'y': 560, 'h': 480, 'rot': -2, 't0': T0[5] + .1, 't1': D}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]; k = lambda *v: (lambda t: v); e = 1 / FPS
    keys = [(0, lambda t: (rp(t)[0] - 8.6, 3.6, .3), lambda t: (rp(t)[0] + 7, 1.0, 4.2), 54), (2.2, lambda t: (rp(t)[0] - 8.6, 3.6, .3), lambda t: (rp(t)[0] + 7, 1.0, 4.2), 54),
            (3.4, k(xm - 10.2, 4.4, -1.4), k(xm - .6, .9, 5.0), 54), (T0[1] - .3, k(xm - 8.4, 4.4, -2.6), k(xm + .3, .9, 5.6), 52), (T0[2] - e, k(xm - 8.0, 4.3, -2.6), k(xm + .3, .9, 5.6), 52),
            (T0[2], k(xm - 6.8, 3.6, -1.2), k(xm + 1.6, .8, 5.9), 54), (T0[3] - e, k(xm - 6.2, 3.8, -1.6), k(xm + 2.6, .8, 5.9), 54),
            (T0[3], k(xm + 7.4, 8.4, -4.2), k(xm - .1, .3, 6.8), 60), (T0[4] - e, k(xm + 7.0, 8.8, -4.0), k(xm - .1, .3, 7.2), 60),
            (T0[4], k(xm - 9.5, 6.5, -4.5), k(xm, -1.8, 5.5), 54), (T0[5], k(xm - 9.0, 6.3, -4.5), k(xm, -1.8, 5.5), 54), (D, k(xm - 8.2, 5.8, -4.3), k(xm, -1.8, 5.5), 54)]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': HL, 'passo_destra': [a, b]}, 'cars': cars, 'persone': persone, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'passo_carrabile': os.path.join(QUI, 'img_segnali', 'passo_carrabile_quiz90.png'), 'fermata': 'segnale:fermata'},
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: sorpasso sulla corsia di accelerazione (28/12)
def corsia_accelerazione(cp, tl, n):
    """Quiz ministeriali: 'E' vietato sorpassare sulle corsie di accelerazione o di decelerazione' V (Reg. CdS art. 347 c.1); 'E' consentito il
    sorpasso sulle corsie d'accelerazione purche' la manovra venga effettuata con attenzione' F; 'il conducente che percorre la corsia di
    accelerazione deve dare la precedenza ai veicoli in circolazione sulle corsie di marcia' V. Tempo del mondo 'tau' rallentato durante la
    pausa e il verdetto. Ascisse assolute in metri; tutto e' disegnato rispetto alla rossa (scroll = ascissa della rossa).
    Fasi: 0 domanda, 1 pausa, 2 no, 3 lasci spazio, 4 acceleri, 5 precedenza ed entri, 6 finale."""
    AC, DX, CE = 7.5, 3.75, 0.0; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    ritmo = np.interp(t, [0, T0[1] - .3, T0[1] + .3, T0[2] - .1, T0[2] + .6, T0[3] - .5, T0[3] + .3, D], [1, 1, .06, .06, .3, .3, 1, 1])
    tau = np.concatenate([[0], np.cumsum(ritmo[1:] / FPS)]); q = lambda x: float(np.interp(x, t, tau))
    def moto(x0, tk, vk):                                       # ascissa dalla velocita' (km/h) a tratti lineari in tau
        v = np.interp(tau, tk, [k / 3.6 for k in vk]); return x0 + np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(tau))]), v
    t3, t4, t5, t6 = q(T0[3]), q(T0[4]), q(T0[5]), q(T0[6]); end = tau[-1] + 1
    xr, vr = moto(0, [0, t3, t3 + 1.6, t4, t4 + 6.5, end], [60, 60, 50, 50, 90, 108])
    xb, vb = moto(25, [0, t3 + .3, t3 + 6.3, t3 + 10, end], [60, 60, 92, 105, 110])
    pb, pr = t3 + 2.6, t5 + 3.1; CAMB = 3.0                     # inizio del cambio di corsia di blu e rossa
    def corsia(p): return np.array([AC + (DX - AC) * smooth(p, p + CAMB, k) for k in tau])
    zr, zb = corsia(pr), corsia(pb)
    ip = int(np.searchsorted(tau, t5 + .5)); xw, vw = moto(0, [0, t5 + 4, end], [122, 122, 116]); xw += xr[ip] - xw[ip]      # la bianca affianca la rossa e passa
    xg, vg = moto(-16, [0, end], [118, 118]); xy, vy = moto(-250, [0, end], [122, 122])
    acc = [('rossa', ROSSA, xr, zr, vr, lambda i: -1 if t[i] > T0[4] + 1.2 and tau[i] < pr + CAMB - .4 else 0),
           ('blu', BLU, xb, zb, vb, lambda i: -1 if t3 + 1.0 < tau[i] < pb + CAMB - .4 else 0),
           ('bianca', BIANCA, xw, np.full(n, DX), vw, None), ('grigia', GRIGIA, xg, np.full(n, CE), vg, None), ('gialla', '#d9a514', xy, np.full(n, CE), vy, None)]
    cars = []
    for cid, col, x, z, v, bl in acc:
        vz = np.gradient(z, tau); a = np.gradient(v, tau)
        cars.append({'id': cid, 'color': col, 'frames': [[round(float(min(170, max(-90, x[i] - xr[i]))), 3), round(float(z[i]), 4), round(math.pi / 2 - math.atan2(vz[i], v[i]), 5), 0,
                     .5 if a[i] < -1.0 else 0, bl(i) if bl else 0, round(float(x[i] % (2 * math.pi * .365 * 1000)), 3), 0] for i in range(n)]})
    for j, (col, dz) in enumerate([(VERDE, -3.75), (GRIGIA, 0), (BIANCA, -3.75), (BLU, 0)]):         # carreggiata opposta
        x = np.array([170 - ((float(xr[i]) + 33 * tau[i] + j * 80) % 320) for i in range(n)])
        cars.append({'id': f'opp{j}', 'color': col, 'frames': [[round(float(x[i]), 3), -15.4 + dz, -math.pi / 2, 0, 0, 0, round(33 * float(tau[i]) % 2293, 3), 0] for i in range(n)]})
    # controlli: distanze nella stessa corsia, nessun affiancamento a contatto, ingresso dentro la corsia
    dm = {}
    for i in range(0, n, 2):
        for j in range(5):
            for m in range(j + 1, 5):
                if abs(acc[j][3][i] - acc[m][3][i]) < 2.4:
                    g = abs(acc[j][2][i] - acc[m][2][i]) - L3; kk = (acc[j][0], acc[m][0]); dm[kk] = min(dm.get(kk, 1e9), g)
    print('corsia di accelerazione, distanze minime nella stessa corsia (m):', {k_: round(v_, 1) for k_, v_ in dm.items()})
    assert min(dm.values()) > 14, 'distanza insufficiente'
    ie = int(np.searchsorted(tau, pr + CAMB)); assert ie < n - 15, 'la rossa non finisce di entrare'
    assert xw[int(np.searchsorted(tau, pr))] - xr[int(np.searchsorted(tau, pr))] > 14 + L3, "la rossa entra prima che la bianca l'abbia superata"
    x1 = math.ceil((xr[ie] + 25) / 10) * 10; print(f'corsia di accelerazione: {x1} m dal primo fotogramma; rossa entra a {vr[ie] * 3.6:.0f} km/h, blu a {vb[int(np.searchsorted(tau, pb + CAMB))] * 3.6:.0f}')
    C_, V_ = CORALLO, '#1e8a46'
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[3]}, {'type': 'badge', 'car': 'blu', 'label': '60', 'color': BLU, 't0': .9, 't1': T0[3]},
          {'type': 'sticker', 'text': 'LO SUPERI QUI?', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 60},
          {'type': 'path', 'pts': [[3.5, 7.2], [8, 6.6], [12, 5.7], [16, 5.1], [21, 4.9], [26, 4.9], [30, 5.2], [34, 6.2], [37, 7.2]], 'color': GIALLO, 't0': 2.6, 't1': T0[2], 'w': .4},
          {'type': 'path', 'pts': [[3.5, 7.2], [8, 6.6], [12, 5.7], [16, 5.1], [21, 4.9], [26, 4.9], [30, 5.2], [34, 6.2], [37, 7.2]], 'color': '#ff3b3b', 't0': T0[2], 't1': T0[3], 'w': .4},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 56}, {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'NO: VIETATO', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': C_, 'fg': '#FFF6E8', 'size': 68},
          {'type': 'sticker', 'text': '1 · LASCI SPAZIO', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[3] + .1, 't1': T0[4], 'bg': GIALLO, 'size': 56},
          {'type': 'sticker', 'text': '2 · ACCELERI + FRECCIA', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[4] + .1, 't1': T0[5], 'bg': GIALLO, 'size': 52},
          {'type': 'badge', 'car': 'bianca', 'label': '1°', 'color': V_, 't0': T0[5] + .3, 't1': T0[5] + 3.4}, {'type': 'badge', 'car': 'rossa', 'label': '2°', 'color': ROSSA, 't0': T0[5] + .3, 't1': T0[5] + 3.4},
          {'type': 'sticker', 'text': '3 · PRIMA LUI, POI TU', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[5] + .1, 't1': T0[6], 'bg': V_, 'fg': '#fff', 'size': 54},
          {'type': 'sticker', 'text': 'ACCELERARE SÌ, SORPASSARE NO', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[6] + .1, 't1': D, 'bg': GIALLO, 'size': 44}]
    k = lambda *v: (lambda _: v)
    keys = [(0, k(-10.8, 4.6, 6.4), k(9, .4, 6.0), 54), (T0[1] - .6, k(-10.8, 5.2, 6.2), k(9, .4, 6.0), 54), (T0[1] + .8, k(-11.5, 8.6, 4.2), k(11, 0, 6.0), 54), (T0[3] - .3, k(-11.0, 8.6, 4.2), k(11, 0, 6.0), 54),
            (T0[3] + 1.6, k(-14.0, 10.5, 3.6), k(12, 0, 5.4), 54), (T0[4] + 1.0, k(-14.0, 10.0, 3.6), k(10, 0, 5.4), 54), (T0[5], k(-14.5, 12.5, 1.2), k(5, 0, 5.2), 56), (T0[5] + 3.0, k(-14.0, 12.0, 2.0), k(7, 0, 5.0), 56),
            (T0[6] + .5, k(-10.8, 5.4, 2.6), k(9, .3, 3.4), 54), (D, k(-10.3, 5.0, 2.8), k(9, .3, 3.4), 54)]
    return {'road': {'type': 'autostrada', 'accel': {'x1': x1, 'cono': 75}}, 'scroll': [round(float(v), 3) for v in xr], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: quiz, divieto di sosta e orari (29/12)
def divieto_orari(cp, tl, n):
    """Reg. CdS art. 120 e quiz ministeriali (fig. 84): 'posto nei centri abitati, vieta, di norma, la sosta dalle ore 8.00 alle 20.00' V;
    'lungo strade extraurbane, indica divieto permanente di sosta in assenza di indicazioni integrative' V; 'opportunamente integrato, puo'
    vietare la sosta nei centri abitati dalle ore 0,00 alle 24,00' V; 'nei centri urbani, prescrive il divieto di sosta dalle ore 20.00 alle
    ore 8.00' F. Fig. 85 (croce): 'in assenza di iscrizioni integrative, vige per tutto l'arco delle ventiquattro ore' V.
    Scena di sera, strada urbana. Fasi: 0 domanda (la rossa accosta dopo il cartello), 1 pausa, 2 si', 3 fuori citta' e 0-24, 4 croce, 5 esame."""
    HR, HL, ZA = 5.5, 3.3, 5.5 - 0.40 - W3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; s0 = 26.0; xs = 0.0; xf = 6.2
    red, _ = auto_su_retta('rossa', ROSSA, n, [-2, 0, 4.8, D + 1], [-13, 0, s0, s0 + .001], xf - s0, Z_LANE, 1, 0,
                           lat=lambda s: -(ZA - Z_LANE) * smooth(s0 - 15, s0 - 2.5, s), blink=lambda t: 1 if .4 < t < 5.0 else 0)
    for i in range(n):
        if i / FPS >= T0[2] + 1.5: red['frames'][i][4] = 0.0                     # parcheggiata: spenta
    ferme = [auto_ferma(f'p{j}', c, xf + 8.5 + 6.6 * j, ZA, math.pi / 2, n) for j, c in enumerate((GRIGIA, BIANCA, BLU))]
    opp = traffico_opposto(n, D, [46, 420])
    cars = [red] + ferme + opp; nessun_urto(cars, n)
    for i in range(n):
        pz = [q[1] for q in poligono(*red['frames'][i][:3])]; assert min(pz) > 0.1 and max(pz) < HR - 0.15, f'rossa fuori posto a {i / FPS:.2f}s'
    assert red['frames'][-1][0] - L3 / 2 > xs + 1, 'la rossa deve stare dopo il cartello'
    V_, C_ = '#1e8a46', CORALLO
    ov = [{'type': 'sticker', 'text': 'ORE 21:00', 'x': 540, 'y': 230, 'rot': -3, 't0': .1, 't1': T0[1], 'bg': GIALLO, 'size': 72},
          {'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[2]},
          {'type': 'img', 'img': 'sosta', 'x': 215, 'y': 480, 'h': 270, 'rot': -4, 't0': 1.6, 't1': T0[2]},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 640, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 52},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'IN CITTÀ: SÌ', 'x': 540, 'y': 215, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': V_, 'fg': '#fff', 'size': 64},
          {'type': 'orario', 'da': 8, 'a': 20, 'ora': 21, 'ora_testo': '21:00', 'y': 480, 't0': T0[2] + 1.2, 't1': T0[3]},
          {'type': 'sticker', 'text': 'FUORI CITTÀ: SEMPRE', 'x': 540, 'y': 215, 'rot': 2, 't0': T0[3] + .1, 't1': T0[4], 'bg': C_, 'fg': '#FFF6E8', 'size': 54},
          {'type': 'img', 'img': 'sosta', 'x': 300, 'y': 520, 'h': 330, 'rot': -3, 't0': T0[3] + .2, 't1': T0[4]},
          {'type': 'img', 'img': 'sosta_024', 'x': 780, 'y': 560, 'h': 430, 'rot': 3, 't0': quando(cp, tl, 3, 'zero') - .6, 't1': T0[4]},
          {'type': 'sticker', 'text': 'CROCE: A TUTTE LE ORE', 'x': 540, 'y': 215, 'rot': -2, 't0': T0[4] + .1, 't1': T0[5], 'bg': C_, 'fg': '#FFF6E8', 'size': 52},
          {'type': 'img', 'img': 'fermata', 'x': 540, 'y': 530, 'h': 380, 'rot': -3, 't0': T0[4] + .2, 't1': T0[5]},
          {'type': 'sticker', 'text': '"DALLE 20 ALLE 8" = FALSO', 'x': 540, 'y': 215, 'rot': -2, 't0': quando(cp, tl, 5, 'falso'), 't1': D, 'bg': C_, 'fg': '#FFF6E8', 'size': 48},
          {'type': 'orario', 'da': 8, 'a': 20, 'y': 480, 't0': quando(cp, tl, 5, 'falso') + .5, 't1': D}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]; k = lambda *v: (lambda t: v)
    seg = lambda t: (rp(t)[0] - 8.0, 2.9, .6); g0 = lambda t: (rp(t)[0] + 7, 1.6, 4.0)
    keys = [(0, seg, g0, 54), (1.8, seg, g0, 54), (4.4, k(-10.4, 2.7, -.2), k(3.2, 1.35, 5.5), 50), (T0[1], k(-10.0, 2.7, -.2), k(3.2, 1.35, 5.5), 50), (T0[2], k(-9.4, 2.8, -.3), k(3.4, 1.3, 5.5), 50),
            (T0[2] + 1.6, k(-4.6, 4.4, -3.2), k(5.0, .2, 4.0), 54), (T0[3], k(-4.0, 4.6, -3.4), k(5.4, .1, 4.0), 54), (T0[4], k(-3.2, 5.0, -3.6), k(5.6, 0, 4.0), 54),
            (T0[5], k(-5.4, 4.4, -2.2), k(5.0, .2, 4.2), 54), (D, k(-6.4, 3.8, -1.2), k(4.6, .5, 4.4), 54)]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': HL, 'segnali': [{'x': xs, 'img': 'sosta'}]}, 'sera': 1, 'spente': {'rossa': T0[2] + 1.5, 'p0': 0, 'p1': 0, 'p2': 0},
            'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'sosta': 'segnale:sosta', 'fermata': 'segnale:fermata', 'sosta_024': os.path.join(QUI, 'img_segnali', 'sosta_pannello_0-24.png')},
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: coda in autostrada, corsia di emergenza per uscire (29/12)
def coda_emergenza(cp, tl, n):
    """CdS art. 176 c.4 e quiz ministeriali: 'In caso di ingorgo il conducente puo' transitare sulla corsia per la sosta di emergenza solo per
    uscire dall'autostrada, a partire dal cartello di preavviso di uscita posto a 500 metri dallo svincolo' V; '... puo' utilizzare la corsia
    di emergenza se il traffico e' intenso' F; fuori dai casi previsti: perdita di punti V, sospensione della patente possibile V.
    Coda a passo d'uomo nelle 3 corsie; le due gialle passano sulla corsia di emergenza PRIMA del cartello (sbagliato); la rossa ci va solo dopo.
    x assolute in metri, disegnate rispetto alla rossa. Fasi: 0 domanda, 1 pausa, 2 si' ma, 3 da qui (cartello), 4 prima = vietato, 5 come si fa, 6 esame."""
    DX, CE, SX, EM = 3.75, 0.0, -3.75, 7.3; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    inte = lambda v: np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / FPS)])
    coda = lambda a, w, f: inte(np.maximum(.35, a + w * np.sin(2 * math.pi * t / 7.5 + f)))         # passo d'uomo, sempre avanti
    sd, sc, ss = coda(1.7, .9, 0), coda(1.9, 1.0, 1.6), coda(2.0, 1.0, 3.1)
    tc, CAMB = quando(cp, tl, 5, 'freccia') + 1.2, 5.0
    xr = sd + inte(np.interp(t, [0, tc - .5, tc + 1.6, tc + CAMB, tc + CAMB + 3, D + 9], [0, 0, 2.3, 3.6, 5.8, 6.0])); vr = np.gradient(xr) * FPS
    zr = np.array([DX + (EM - DX) * smooth(tc, tc + CAMB, q) for q in t])
    XS = float(np.interp(tc - .8, t, xr)) + L3 / 2 - .6                                              # il muso supera il cartello 0,8 s prima del cambio
    def fr(x, z, blink=None):
        vx = np.gradient(x) * FPS; vz = np.gradient(z) * FPS; a = np.gradient(vx) * FPS
        return [[round(float(min(170, max(-90, x[i] - xr[i]))), 3), round(float(z[i]), 4), round(math.pi / 2 - math.atan2(vz[i], max(vx[i], .3)), 5), 0,
                 .5 if a[i] < -.25 else 0, blink(t[i]) if blink else 0, round(float(x[i]), 3), 0] for i in range(n)]
    cars = [{'id': 'rossa', 'color': ROSSA, 'frames': fr(xr, zr, lambda q: 1 if tc - 1.6 < q < tc + CAMB - .4 else 0)}]; dim = {'rossa': (L3, W3)}
    L, DA = 118.0, -24.0
    file = [('d', DX, sd, [(11.5, BLU), (24.0, None), (36.5, BIANCA), (46.0, VERDE), (56.0, GRIGIA), (68.7, None), (81.5, BIANCA), (-10.5, GRIGIA)]),
            ('c', CE, sc, [(3.5, GRIGIA), (13.0, BIANCA), (23.5, '#7a2f8a'), (33.5, BLU), (46.5, None), (59.5, GRIGIA), (70.0, BIANCA), (81.0, VERDE), (-7.5, BLU)]),
            ('s', SX, ss, [(-3.0, BIANCA), (8.0, VERDE), (18.0, GRIGIA), (28.5, BLU), (39.5, BIANCA), (51.0, '#d9761c'), (63.0, GRIGIA), (75.0, BLU), (86.0, BIANCA)])]
    for sig, z, s, el in file:
        for j, (x0, col) in enumerate(el):
            x = xr + (x0 + s - xr - DA) % L + DA; c = {'id': f'{sig}{j}', 'color': col or ['#1c5fa8', '#2f7d4f'][j % 2], 'frames': None}
            y = x0 + s; f = fr(y, np.full(n, z))
            for i in range(n): f[i][0] = round(float(x[i] - xr[i]), 3)
            c['frames'] = f; dim[c['id']] = (14.0, 2.5) if col is None else (L3, W3)
            if col is None: c['tipo'] = 'camion'
            cars.append(c)
    # le due gialle che saltano la coda sulla corsia di emergenza, prima del cartello
    for j, (tp, col) in enumerate(((1.7, '#e0a91c'), (T0[4] + 1.6, '#e0a91c'))):
        x = 9.0 * (t - tp) + float(np.interp(tp, t, xr)); cars.append({'id': f'furbo{j}', 'color': col, 'frames': fr(x, np.full(n, EM))}); dim[f'furbo{j}'] = (L3, W3)
    assert np.interp(T0[4] + 1.6, t, xr) < XS - 8, 'la gialla deve passare prima del cartello'
    def pol(c, i, m):
        x, z, yaw = c['frames'][i][:3]; fx, fz = math.sin(yaw), math.cos(yaw); hl, hw = dim[c['id']][0] / 2 + m, dim[c['id']][1] / 2 + m
        return [(x + a * fx + b * fz, z + a * fz - b * fx) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]
    for i in range(0, n, 3):
        pr = pol(cars[0], i, .2)
        for c in cars[1:]:
            if abs(c['frames'][i][0]) < 14 and P.sat(pr, pol(c, i, .2)): raise SystemExit(f"URTO rossa-{c['id']} a {i / FPS:.2f} s")
        zz = [q[1] for q in pol(cars[0], i, 0)]; assert max(zz) < 8.75, 'rossa contro il guardrail'
        if t[i] < tc: assert max(zz) < 5.6, 'rossa sulla striscia prima del cartello'
    for sig, *_ in file:                                                                              # nessuna sovrapposizione nella stessa corsia
        q = [c for c in cars if c['id'][0] == sig and c['id'][1:].isdigit()]
        for i in range(0, n, 10):
            o = sorted((c['frames'][i][0], dim[c['id']][0]) for c in q)
            for (xa, la), (xb, lb) in zip(o, o[1:]): assert xb - xa - (la + lb) / 2 > 1.5, f'coda {sig}: veicoli sovrapposti a {t[i]:.1f}s ({xa:.1f}, {xb:.1f})'
    print(f'coda: cartello a {XS:.1f} m, la rossa cambia corsia a {float(np.interp(tc, t, xr)):.1f} m, velocita finale {vr[-2] * 3.6:.0f} km/h, veicoli {len(cars)}')
    for j, (col, dz) in enumerate([(VERDE, -3.75), (GRIGIA, 0), (BIANCA, -3.75)]):
        x = np.array([170 - ((float(xr[i]) + 33 * t[i] + j * 95) % 300) for i in range(n)])
        cars.append({'id': f'opp{j}', 'color': col, 'frames': [[round(float(x[i]), 3), -15.4 + dz, -math.pi / 2, 0, 0, 0, round(33 * float(t[i]), 3), 0] for i in range(n)]})
    C_, V_ = CORALLO, '#1e8a46'
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[3]},
          {'type': 'sticker', 'text': 'CORSIA DI EMERGENZA?', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': GIALLO, 'size': 56},
          {'type': 'path', 'pts': [[5, EM], [24, EM]], 'color': GIALLO, 't0': 3.2, 't1': T0[2], 'w': .55},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 56}, {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'SÌ, MA SOLO PER USCIRE', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': V_, 'fg': '#fff', 'size': 54},
          {'type': 'sticker', 'text': 'DA QUESTO CARTELLO', 'x': 540, 'y': 200, 'rot': 2, 't0': T0[3] + .1, 't1': T0[4], 'bg': GIALLO, 'size': 54},
          {'type': 'img', 'img': 'uscita500', 'x': 330, 'y': 480, 'h': 380, 'rot': -2, 't0': T0[3] + .4, 't1': T0[4]},
          {'type': 'sticker', 'text': 'PRIMA: VIETATO', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[4] + .1, 't1': T0[5], 'bg': C_, 'fg': '#FFF6E8', 'size': 62},
          {'type': 'badge', 'car': 'furbo1', 'label': '✕', 'color': '#c8102e', 't0': T0[4] + .2, 't1': T0[5]},
          {'type': 'sticker', 'text': 'PUNTI + RISCHIO SOSPENSIONE', 'x': 540, 'y': 365, 'rot': 2, 't0': T0[4] + 2.4, 't1': T0[5], 'bg': GIALLO, 'size': 42},
          {'type': 'sticker', 'text': '1 · SUPERI IL CARTELLO', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[5] + .1, 't1': tc - .7, 'bg': GIALLO, 'size': 50},
          {'type': 'sticker', 'text': '2 · FRECCIA E SPECCHIETTO', 'x': 540, 'y': 230, 'rot': -2, 't0': tc - .6, 't1': tc + 2.8, 'bg': GIALLO, 'size': 48},
          {'type': 'sticker', 'text': "3 · PIANO, FINO ALL'USCITA", 'x': 540, 'y': 230, 'rot': 2, 't0': tc + 2.9, 't1': T0[6], 'bg': V_, 'fg': '#fff', 'size': 46},
          {'type': 'sticker', 'text': '"SE C\'È TRAFFICO" = FALSO', 'x': 540, 'y': 230, 'rot': -2, 't0': quando(cp, tl, 6, 'falso'), 't1': D, 'bg': C_, 'fg': '#FFF6E8', 'size': 48}]
    k = lambda *v: (lambda _: v)
    keys = [(0, k(-10.5, 4.6, 6.2), k(9, .6, 5.2), 54), (T0[1], k(-10.2, 5.2, 6.0), k(9, .4, 5.2), 54), (T0[2], k(-10.2, 5.4, 6.0), k(9, .4, 5.2), 54),
            (T0[3], k(-10.5, 7.0, 4.8), k(10, .3, 5.4), 54), (T0[4], k(-10.5, 5.0, 5.6), k(11, .9, 6.6), 54), (T0[5], k(-11.5, 7.6, 4.6), k(10, .2, 5.6), 54),
            (tc, k(-10.5, 5.6, 5.4), k(10, .7, 6.2), 54), (tc + CAMB, k(-11.5, 6.6, 6.5), k(10, .2, 5.9), 54), (D, k(-11.5, 7.6, 6.8), k(11, 0, 5.7), 56)]
    return {'road': {'type': 'autostrada', 'cartello': {'x': round(XS, 2), 'img': 'uscita500', 'w': 3.8}}, 'scroll': [round(float(v), 3) for v in xr], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'uscita500': os.path.join(QUI, 'img_segnali', 'uscita_500m_autostrada_quiz182.png')},
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: quiz, vigile contro semaforo (30/12)
def vigile_semaforo(cp, tl, n):
    """CdS art. 43 (le segnalazioni degli agenti annullano ogni altra prescrizione) e quiz ministeriali fig. 383-385: braccia aperte verso di noi =
    luce rossa V, 'non si puo' svoltare a destra' V; un braccio alzato = luce gialla fissa V, 'bisogna in ogni caso arrestarsi' F; di profilo con le braccia
    aperte = luce verde per chi viaggia parallelo alle braccia V, 'usando prudenza' V. TU = rossa, da sud. Il vigile sta al centro.
    Fasi: 0 domanda (semaforo verde, braccia aperte), 1 pausa, 2 no, 3 nemmeno a destra, 4 braccio alzato, 5 di profilo: passi col rosso, 6 finale."""
    HALF, ln = 4.0, 2.0; T0 = [s['t0'] for s in tl]; D = n / FPS; fermo = HALF + 3.35 + L3 / 2; q0 = 24.0; tp = T0[5] + 3.2
    red, _ = auto_su_retta('rossa', ROSSA, n, [-2, 0, 3.4, tp, tp + 4.2, max(D, tp + 4.3)], [-13, 0, q0, q0, q0 + 17, q0 + 17 + 7 * max(.1, D - tp - 4.2)], ln, fermo + q0, 0, -1)
    cars = [red]; v = 8.0; fine = T0[4] + .3                       # ultimo passaggio al centro della corrente trasversale
    cols = [BLU, BIANCA, VERDE, GRIGIA, '#d9a514']
    for k in range(12):                                            # corrente trasversale: il vigile la fa passare (le sue braccia le sono parallele)
        tc = .6 + k * 1.55
        if tc > fine: break
        d = 1 if k % 2 else -1
        cars.append(auto_costante(f'tr{k}', cols[k % 5], n, 0, tc, ln * d, d, v))
    for k, d in enumerate((1, -1)):                                # chi arriva dopo si ferma alla linea: braccio alzato, poi braccia non piu' parallele
        ta = T0[4] + 2.6 + .5 * k; s0 = v * ta - 9
        c, _ = auto_su_retta(f'fe{k}', cols[3 - k], n, [-1, 0, ta - 2.6, ta, D + 1], [-v, 0, s0 - 9.5, s0, s0 + .001], -d * (fermo + s0), ln * d, d, 0); cars.append(c)
    nessun_urto(cars, n)
    for i in range(n):
        for c in cars:
            pz = poligono(*c['frames'][i][:3])
            assert all(min(abs(x), abs(z)) < HALF - .1 for x, z in pz), f"{c['id']} fuori corsia"
            assert min(math.hypot(x, z) for x, z in pz) > 1.0 or min(abs(x) + abs(z) for x, z in pz) > .95, f"{c['id']} troppo vicina al vigile"
    k = int((tp - .1) * FPS); assert red['frames'][k][1] - L3 / 2 > HALF + 3.1, 'rossa oltre la linea di arresto'
    for c in cars[1:]:
        for i in range(int(tp * FPS), n): assert min(max(abs(x), abs(z)) for x, z in poligono(*c['frames'][i][:3])) > HALF, 'incrocio non libero quando la rossa parte'
    A = math.pi / 2; t4, t5 = T0[4] + .3, T0[5] + .4; fr = []
    for i in range(n):                                             # braccia: aperte, alzata la destra (sinistra giu'), poi di profilo e di nuovo aperte
        t = i / FPS; u, w = smooth(t4, t4 + .7, t), smooth(t5, t5 + .9, t); osc = .03 * math.sin(t * 1.7)
        fr.append([0, 0, round(A * w, 4), 0, 1, 0, round(A * (1 - u) + .12 * u * (1 - w) + A * w * u + osc, 4), round(A + (math.pi - .12 - A) * u * (1 - w) - osc, 4)])
    persone = [{'id': 'vigile', 'vigile': True, 'scala': 1.15, 'maglia': '#d8ef2c', 'pantaloni': '#1a2340', 'frames': fr}]
    V_, C_, R_ = '#1e8a46', CORALLO, '#d01219'
    ov = [{'type': 'sticker', 'text': 'SEMAFORO VERDE', 'x': 540, 'y': 230, 'rot': -3, 't0': .3, 't1': T0[1], 'bg': V_, 'fg': '#fff', 'size': 56},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'NO: È COME IL ROSSO', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': R_, 'fg': '#fff', 'size': 58},
          {'type': 'sticker', 'text': 'COMANDA IL VIGILE', 'x': 540, 'y': 365, 'rot': 2, 't0': T0[2] + .9, 't1': T0[3], 'bg': GIALLO, 'size': 48},
          {'type': 'sticker', 'text': 'NEMMENO A DESTRA', 'x': 540, 'y': 230, 'rot': 3, 't0': T0[3] + .1, 't1': T0[4], 'bg': R_, 'fg': '#fff', 'size': 58},
          {'type': 'path', 'pts': [[ln, HALF + 2.6], [ln, HALF + .6], [ln + .35, HALF - .7], [ln + 1.1, HALF - 1.6], [HALF, ln], [HALF + 4, ln]], 'color': '#ff3b3b', 't0': T0[3] + .1, 't1': T0[4], 'w': .4},
          {'type': 'sticker', 'text': 'BRACCIO ALZATO = GIALLO', 'x': 540, 'y': 230, 'rot': -2, 't0': t4 + .3, 't1': T0[5], 'bg': GIALLO, 'size': 52},
          {'type': 'sticker', 'text': 'DI PROFILO = VERDE', 'x': 540, 'y': 230, 'rot': 2, 't0': t5 + .3, 't1': T0[6], 'bg': V_, 'fg': '#fff', 'size': 58},
          {'type': 'path', 'pts': [[ln, HALF + 2.4], [ln, -HALF - 4]], 'color': '#10d48e', 't0': t5 + .8, 't1': tp + 2.6, 'w': .5},
          {'type': 'sticker', 'text': 'BRACCIA VERSO DI TE = ROSSO', 'x': 540, 'y': 210, 'rot': -2, 't0': T0[6] + .1, 't1': D, 'bg': R_, 'fg': '#fff', 'size': 42},
          {'type': 'sticker', 'text': 'BRACCIO ALZATO = GIALLO', 'x': 540, 'y': 315, 'rot': 2, 't0': T0[6] + .4, 't1': D, 'bg': GIALLO, 'size': 42},
          {'type': 'sticker', 'text': 'DI PROFILO = VERDE', 'x': 540, 'y': 420, 'rot': -2, 't0': T0[6] + .7, 't1': D, 'bg': V_, 'fg': '#fff', 'size': 42}]
    rp = lambda t: red['frames'][min(n - 1, int(t * FPS))]
    k_ = lambda *v: (lambda t: v)
    dietro = lambda t: (rp(min(t, tp))[0] + 1.6, 3.3, rp(min(t, tp))[1] + 7.6); avanti = k_(1.7, 1.3, 0)
    keys = [(0, dietro, avanti, 50), (T0[2] - .2, dietro, avanti, 50), (T0[2] + 1.0, k_(1.9, 2.3, 9.2), k_(.75, 1.35, 0), 46), (T0[3] - .1, k_(1.7, 2.3, 8.8), k_(.75, 1.35, 0), 46),
            (T0[3] + .9, k_(-3.5, 9.5, 17.5), k_(2.0, .3, 1.8), 48), (T0[4] - .2, k_(-3.5, 9.5, 17.5), k_(2.0, .3, 1.8), 48),
            (T0[4] + .8, k_(1.6, 2.2, 8.2), k_(.75, 1.5, 0), 46), (T0[5] - .1, k_(1.5, 2.2, 7.9), k_(.75, 1.5, 0), 46),
            (T0[5] + .9, k_(8.0, 2.9, 8.2), k_(.6, 1.15, .6), 46), (tp - .5, k_(7.6, 3.0, 8.8), k_(.7, 1.15, .6), 46), (tp + .9, k_(5.2, 5.0, 17.8), k_(1.2, 1.2, 0), 50), (T0[6] - .2, k_(5.0, 5.2, 17.0), k_(1.0, 1.1, 0), 50),
            (T0[6] + 1.0, k_(4.2, 2.6, 7.2), k_(0, 1.5, 0), 46), (D, k_(3.6, 2.5, 7.0), k_(0, 1.5, 0), 46)]
    tg = T0[4] + .5
    return {'road': {'type': 'incrocio', 'rw': 2 * HALF, 'semafori': {'ns': [[0, 'verde'], [tg, 'giallo'], [tg + 3, 'rosso']], 'eo': [[0, 'rosso'], [tg + 4.5, 'verde']]}},
            'cars': cars, 'persone': persone, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: 150 invece di 130, quanto tempo guadagni? (30/12)
def tempo_guadagnato(cp, tl, n):
    """Conto puro: 20 km a 130 km/h = 9 min 14 s, a 150 = 8 min 00 s, differenza 1 min 14 s. Limite in autostrada 130 (CdS art. 142 c.1). Spazio di frenatura
    proporzionale al quadrato della velocita' (quiz: 'si quadruplica se la velocita' si raddoppia' V): (150/130)^2 = 1,33. 'Diminuendo opportunamente la
    velocita' diminuisce il consumo di carburante' V. Riferimento che viaggia a 130 km/h con la rossa (corsia di destra); la blu a 150 la supera al centro.
    Fasi: 0 domanda, 1 pausa (A, B, C), 2 risposta, 3 cronometri, 4 frenata, 5 limite e consumi, 6 finale."""
    DX, CE, SX, V0 = 3.75, 0.0, -3.75, 130 / 3.6; KM = cp.get('km', 20); T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    d130, d150 = KM / 130 * 3600, KM / 150 * 3600; diff = d130 - d150; print(f'{KM} km: a 130 {d130:.1f} s, a 150 {d150:.1f} s, differenza {diff:.1f} s; frenata x{(150 / 130) ** 2:.3f}')
    assert KM == 20 and round(diff) == 74 and round(d130) == 554 and round(d150) == 480
    dv = 20 / 3.6
    def auto(cid, col, xs, z, vel=V0, tipo=None, yaw=math.pi / 2):
        fr = [[round(float(xs[i]), 3), z, yaw, 0, 0, 0, round(float((vel * t[i]) % (2 * math.pi * .365 * 1000)), 3), 0] for i in range(n)]
        return {'id': cid, 'color': col, 'frames': fr, **({'tipo': tipo} if tipo else {})}
    xb = np.where(t < T0[4], -7 + dv * t, -16 + dv * (t - T0[4]))         # dietro la telecamera quando ricomincia (cambio di inquadratura)
    red = auto('rossa', ROSSA, np.zeros(n), DX); blu = auto('blu', BLU, xb, CE, 150 / 3.6)
    opp = [auto(f'opp{k}', c, 170 - ((V0 * 2 * t + k * 75) % 300), -15.4 + z, -V0, yaw=-math.pi / 2) for k, (c, z) in enumerate([(GRIGIA, -3.75), (VERDE, 0), (BIANCA, -3.75), ('#d9a514', 0)])]
    nessun_urto([red, blu], n)
    V_ = '#1e8a46'; R1, B1 = {'label': '130 km/h', 'color': ROSSA}, {'label': '150 km/h', 'color': BLU}
    ov = [{'type': 'badge', 'car': 'rossa', 'label': '130', 'color': ROSSA, 't0': .4, 't1': T0[2]}, {'type': 'badge', 'car': 'blu', 'label': '150', 'color': BLU, 't0': .4, 't1': T0[1] + 1},
          {'type': 'sticker', 'text': '20 KM IN AUTOSTRADA', 'x': 540, 'y': 230, 'rot': -3, 't0': .2, 't1': T0[1], 'bg': GIALLO, 'size': 54},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'A · 1 MINUTO', 'x': 540, 'y': 470, 'rot': -2, 't0': T0[1] - 1.6, 't1': T0[2], 'bg': GIALLO, 'size': 50},
          {'type': 'sticker', 'text': 'B · 5 MINUTI', 'x': 540, 'y': 590, 'rot': 2, 't0': T0[1] - 1.1, 't1': T0[2], 'bg': GIALLO, 'size': 50},
          {'type': 'sticker', 'text': 'C · 10 MINUTI', 'x': 540, 'y': 710, 'rot': -1, 't0': T0[1] - .6, 't1': T0[2], 'bg': GIALLO, 'size': 50},
          {'type': 'sticker', 'text': 'A · 1 MINUTO E 14 SECONDI', 'x': 540, 'y': 240, 'rot': -2, 't0': T0[2] + .1, 't1': T0[3], 'bg': V_, 'fg': '#fff', 'size': 50},
          {'type': 'gara', 'titolo': 'GLI STESSI 20 KM', 'y': 170, 't0': T0[3], 't1': T0[4], 'ta': T0[3] + .4, 'tb': T0[3] + (T1[3] - T0[3]) * .72, 'righe': [{**B1, 'dur': d150}, {**R1, 'dur': d130}]},
          {'type': 'barre', 'titolo': 'SPAZIO PER FRENARE', 'y': 170, 't0': T0[4], 't1': T0[5], 'righe': [{**R1, 'val': 1 / (150 / 130) ** 2, 'testo': ''}, {**B1, 'val': 1.0, 'testo': '+33%'}]},
          {'type': 'sticker', 'text': 'LIMITE: 130', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[5] + .1, 't1': T0[6], 'bg': CORALLO, 'fg': '#FFF6E8', 'size': 62},
          {'type': 'sticker', 'text': 'E CONSUMI DI PIÙ', 'x': 540, 'y': 365, 'rot': 2, 't0': quando(cp, tl, 5, 'consumi'), 't1': T0[6], 'bg': GIALLO, 'size': 50},
          {'type': 'sticker', 'text': 'PARTI 1 MINUTO PRIMA', 'x': 540, 'y': 230, 'rot': -2, 't0': T0[6] + .1, 't1': D, 'bg': V_, 'fg': '#fff', 'size': 54}]
    k = lambda *v: (lambda q: v); e = 1 / FPS
    keys = [(0, k(-11.5, 4.6, 1.6), k(7, .4, 1.6), 54), (T0[1], k(-11.0, 6.4, 1.4), k(9, .3, 1.5), 54), (T0[2], k(-11.0, 6.4, 1.4), k(9, .3, 1.5), 54),
            (T0[3], k(-9.5, 3.2, 6.6), k(5, .7, 2.0), 52), (T0[4] - e, k(-8.0, 2.6, 6.4), k(5, .9, 2.2), 52),
            (T0[4], k(-13.0, 7.5, 1.6), k(8, .2, 1.8), 54), (T0[5], k(-12.0, 6.5, 1.4), k(9, .3, 1.6), 54), (T0[6], k(-7.5, 2.4, 7.0), k(4, .8, 2.6), 52), (D, k(-6.8, 2.2, 6.8), k(4, .8, 2.8), 52)]
    return {'road': {'type': 'autostrada'}, 'scroll': [round(V0 * i / FPS, 3) for i in range(n)], 'cars': [red, blu] + opp, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: uscire da un parcheggio a S strettissimo (30/12)
def uscita_stretta_3d(cp, tl, n):
    """Traiettorie di manovre_uscita.uscita_s_stretta (modello a bicicletta, controllo 15 cm): indietro dritto, avanti tutto a sinistra, indietro tutto a destra, esci.
    Quiz ministeriali: chi si immette nella circolazione da' la precedenza ai veicoli in transito e segnala con la freccia. Mondo: z = 5,8 - y del modello.
    Fasi: 0 domanda (misure a terra), 1 pausa, 2 errore (subito a sinistra), 3..5 mosse 1-3, 6 freccia e chi passa, 7 mossa 4: esci, 8 finale."""
    import manovre_uscita as U
    gap = cp.get('gap', .7); mosse, st = U.uscita_s_stretta(gap); g = U.segs_s(mosse); HR = U.MEZZERIA
    ok, msg = TT.controlla(g, st, 0.15, bordo_alto=HR - .05, bordo_basso=0.15)
    if not ok: raise SystemExit('USCITA S: ' + msg)
    assert [q[0] for q in mosse] == ['indietro_dritto', 'avanti_sx', 'indietro_dx', 'esci'], 'il copione racconta 4 mosse'
    err, punto = U.errore_s_subito(st)
    T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; esci = g[4] + g[5]
    fasi = {2: (err, T0[2] + .3, T0[2] + 2.4), 3: (g[1], T0[3] + .7, T1[3] - .6), 4: (g[2], T0[4] + .2, T1[4] - .5), 5: (g[3], T0[5] + .2, T1[5] - .8), 7: (esci, T0[7] + .4, T1[7] - .1)}
    def posa(q):
        prec = None
        for k in sorted(fasi):
            if k == 3 and q >= T0[3]: prec = None                         # riavvolgimento: si riparte dal posto iniziale
            segs, ta, tb = fasi[k]
            if q < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if q <= tb: return S.posa_segs(segs, q - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        q = i / FPS; x, y, th, sz, retro = posa(q); cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th)
        mv = bool(prev) and 1e-4 < math.dist(prev, (x, y)) < .5
        if mv: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y)
        fr.append([round(cx, 4), round(HR - cy, 4), round(math.pi / 2 + th, 5), round(sz, 4), 0.0 if mv else .55, -1 if q > T0[6] and q < T1[7] - .6 else 0, round(dist, 3),
                   1 if retro and any(a - .2 <= q < b for j, (_, a, b) in fasi.items() if j in (3, 5)) else 0])
    red = {'id': 'rossa', 'color': ROSSA, 'frames': fr}
    ferme = [auto_ferma(f'p{k}', [BLU, GRIGIA][k], x, HR - y, math.pi / 2, n) for k, (x, y, th, _) in enumerate(st)]
    ferme += [auto_ferma(f'q{k}', c, x, HR - U.Y_S, math.pi / 2, n) for k, (c, x) in enumerate([(BIANCA, st[0][0] + 5.6), (VERDE, st[1][0] - 5.6)])]
    tp = (T0[6] + T1[6]) / 2 + .3; zp = HR - 4.62                          # l'auto che passa nella nostra corsia: aspetti
    passa = auto_costante('passa', '#e0a91c', n, 0, tp, zp, 1, 7)
    cars = [red, passa] + ferme
    dl = min(math.dist(a, b) for i in range(int((tp - 2) * FPS), int((tp + 2) * FPS), 2) for a in poligono(*fr[i][:3]) for b in poligono(*passa['frames'][i][:3]))
    for i in range(0, n, 2):
        assert not P.sat(poligono(*fr[i][:3], .12), poligono(*passa['frames'][i][:3], .12)), f'urto con chi passa a {i / FPS:.2f}s'
        assert min(q[1] for q in poligono(*passa['frames'][i][:3])) > .15
    assert passa['frames'][int((T0[7] + .4) * FPS)][0] > 9, 'chi passa e ancora vicino quando si esce'
    print(f'uscita S: spazio {gap * 100:.0f} cm, contatto errore {punto[0]:.2f},{punto[1]:.2f}; spigoli da chi passa ~{dl:.2f} m')
    px, pz = punto[0], HR - punto[1]; r = .5; zl = HR - U.Y_S; h = L3 / 2; V_, C_ = '#1e8a46', CORALLO
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[2]},
          {'type': 'sticker', 'text': '70 CM DAVANTI · 70 DIETRO', 'x': 540, 'y': 230, 'rot': -2, 't0': .2, 't1': T0[1], 'bg': GIALLO, 'size': 48},
          {'type': 'path', 'pts': [[h + .04, zl], [h + gap - .04, zl]], 'color': '#ff3b3b', 't0': .2, 't1': T0[2], 'w': 1.5, 'senza_punta': 1},
          {'type': 'path', 'pts': [[-h - gap + .04, zl], [-h - .04, zl]], 'color': '#ff3b3b', 't0': .2, 't1': T0[2], 'w': 1.5, 'senza_punta': 1},
          {'type': 'sticker', 'text': 'SCRIVI SÌ O NO', 'x': 540, 'y': 455, 'rot': 2, 't0': T0[1], 't1': T0[2], 'bg': C_, 'fg': '#FFF6E8', 'size': 56},
          {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'sticker', 'text': 'SÌ, MA NON COSÌ', 'x': 540, 'y': 230, 'rot': -3, 't0': T0[2] + .1, 't1': T0[3], 'bg': C_, 'fg': '#FFF6E8', 'size': 60},
          {'type': 'path', 'pts': [[px - r, pz - r], [px + r, pz + r]], 'color': '#ff3b3b', 't0': T0[2] + 2.3, 't1': T0[3], 'w': .2, 'y': 1.0, 'senza_punta': 1},
          {'type': 'path', 'pts': [[px - r, pz + r], [px + r, pz - r]], 'color': '#ff3b3b', 't0': T0[2] + 2.3, 't1': T0[3], 'w': .2, 'y': 1.0, 'senza_punta': 1}]
    for txt_, a, b, rot in (('1 · INDIETRO DRITTO', T0[3], T0[4], -2), ('2 · TUTTO A SINISTRA', T0[4], T0[5], 2), ('3 · TUTTO A DESTRA', T0[5], T0[6], -2), ('FRECCIA E PRECEDENZA', T0[6], T0[7], 2), ('4 · ESCI PIANO', T0[7], T0[8], -2)):
        ov.append({'type': 'sticker', 'text': txt_, 'x': 400, 'y': 230, 'rot': rot, 't0': a + .1, 't1': b, 'bg': GIALLO, 'size': 44})
    ov += [{'type': 'sticker', 'text': 'FUORI IN 4 MOSSE!', 'x': 540, 'y': 230, 'rot': 2, 't0': T0[8] + .1, 't1': D, 'bg': V_, 'fg': '#fff', 'size': 58},
           {'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[3], 't1': T1[7], 'labels': [[T0[3], T0[4], 'DRITTO'], [T0[4], T0[5], 'TUTTO A SINISTRA'], [T0[5], T0[6], 'TUTTO A DESTRA'], [T0[7], quando(cp, tl, 7, 'poi'), 'A SINISTRA'], [quando(cp, tl, 7, 'poi'), T1[7], 'RADDRIZZA']]}]
    for j in (3, 5): ov.append({'type': 'sticker', 'text': 'R', 'x': 900, 'y': 560, 'rot': 0, 't0': T0[j], 't1': T1[j], 'bg': C_, 'fg': '#fff', 'size': 48})
    k = lambda *v: (lambda q: v); rx = lambda q: fr[min(n - 1, int(q * FPS))]
    alto, giu = k(-6.2, 11.8, -5.6), k(.4, 0, zl - .7)
    keys = [(0, k(-7.6, 6.0, -5.2), k(.2, .2, zl - .2), 50), (T0[2] - .3, k(-6.6, 7.0, -5.0), k(.2, .2, zl - .2), 50), (T0[2] + .6, k(-3.2, 9.0, -4.8), k(1.2, 0, zl - .8), 48), (T0[3] - .1, k(-3.2, 9.0, -4.8), k(1.2, 0, zl - .8), 48),
            (T0[3] + .8, alto, giu, 46), (T0[6] - .1, alto, giu, 46), (T0[6] + .9, k(-9.5, 13.5, -6.5), k(.6, 0, zl - 1.8), 50), (T0[7], k(-9.5, 13.5, -6.5), k(.6, 0, zl - 1.8), 50),
            (T1[7], k(-6.0, 13.0, -6.5), k(5.0, 0, zl - 2.4), 52), (D, k(-3.0, 8.0, -5.5), k(7.5, 0, zl - 2.6), 52)]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': 3.5}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: quiz di Capodanno, alcol e caffe' (31/12)
def alcol_caffe(cp, tl, n):
    """Quiz ministeriali: 'puo' recuperare velocemente l'idoneita' alla guida se assume caffe' amaro' F; '... se assume cibi piuttosto salati' F;
    'E' necessario che trascorrano alcune ore affinche' ... recuperi l'idoneita' alla guida' V. ISS (epicentro.iss.it): caffe' e doccia fredda non
    abbassano l'alcol nel sangue. Mai dire quanti bicchieri o quante ore bastano. Notte, fuochi d'artificio, la persona col caffe' va verso l'auto parcheggiata.
    Fasi: 0 domanda, 1 pausa, 2 no, 3 doccia/cibo/tempo, 4 esame, 5 un amico (blu) accosta e la persona sale con lui."""
    HR, HL, ZA = 5.5, 3.3, 5.5 - 0.40 - W3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; V_, C_ = '#1e8a46', CORALLO
    red = auto_ferma('rossa', ROSSA, 0, ZA, math.pi / 2, n)
    xb = -7.6; s0 = 34.0; ta = T0[4] + .4; tb = T0[5] - .2
    blu, _ = auto_su_retta('blu', BLU, n, [-1, 0, ta, tb, D + 1], [0, 0, .01, s0, s0 + .001], xb - s0, Z_LANE, 1, 0,
                           lat=lambda s: -(ZA - Z_LANE) * smooth(s0 - 16, s0 - 3, s), blink=lambda t: 1 if ta < t < tb + .4 else 0)
    for i in range(int(ta * FPS)): blu['frames'][i] = [-200, *blu['frames'][i][1:]]
    ferme = [auto_ferma(f'p{j}', c, 7.2 + 6.4 * j, ZA, math.pi / 2, n) for j, c in enumerate((GRIGIA, BIANCA))]
    cars = [red, blu] + ferme + traffico_opposto(n, D, [60, 330]); nessun_urto(cars, n)
    for i in range(0, n, 3):
        pz = [q[1] for q in poligono(*blu['frames'][i][:3])]; assert min(pz) > .1 and max(pz) < HR - .15, 'blu fuori posto'
    def cammina(t0, pts, v):
        L = [0.0]
        for p, q in zip(pts, pts[1:]): L.append(L[-1] + math.dist(p, q))
        def f(t):
            s = min(L[-1], max(0.0, v * (t - t0))); k = max(j for j in range(len(pts) - 1) if L[j] <= s); u = (s - L[k]) / (L[k + 1] - L[k])
            return [pts[k][j] + (pts[k + 1][j] - pts[k][j]) * u for j in (0, 1)] + [math.atan2(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]), s, 1 if 0 < s < L[-1] else 0], t0 + L[-1] / v
        return f
    a1 = cammina(-.6, [(-6.2, HR + 1.75), (-1.6, HR + 1.75), (-.5, HR + .75)], 1.15); a2 = cammina(T0[5] + .3, [(-.5, HR + .75), (-1.6, HR + 1.6), (xb + 1.2, HR + 1.6), (xb + .3, HR + .55)], 1.55)
    sale = a2(0)[1] + .5; assert sale < D - .5, f'la persona non fa in tempo a salire ({sale:.1f} s su {D:.1f})'; print(f"caffe': sale in auto a {sale:.1f} s su {D:.1f}")
    fr = []
    for i in range(n):
        t = i / FPS; (x, z, yaw, s, an), _ = (a1 if t < T0[5] + .3 else a2)(t); fr.append([round(x, 3), round(z, 3), round(yaw, 3), round(s, 3), 1 if t < sale else 0, an])
    rng = np.random.default_rng(31); fuochi = []; q = .15
    while q < D - .6:
        fuochi.append([round(q, 2), round(float(rng.uniform(-75, -48)), 1), round(float(rng.uniform(13, 23)), 1), round(float(rng.uniform(-24, 8)), 1), ['#ffd35a', '#ff5a4d', '#6fd0ff', '#8dff9a', '#ff8ad8'][len(fuochi) % 5]]); q += float(rng.uniform(.45, .85))
    st_ = lambda txt, y, a, b, bg, fg=INK, size=52, rot=-2, x=540: {'type': 'sticker', 'text': txt, 'x': x, 'y': y, 'rot': rot, 't0': a, 't1': b, 'bg': bg, 'fg': fg, 'size': size}
    qd = lambda i, w: quando(cp, tl, i, w)
    ov = [st_('HAI BEVUTO', 220, .15, T0[1], C_, '#FFF6E8', 62, -3), st_('+ UN CAFFÈ FORTE', 350, qd(0, 'caffè') - .5, T0[1], GIALLO, INK, 54, 2),
          st_('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          st_('NO', 220, T0[2] + .1, T0[3], C_, '#FFF6E8', 84, -3), st_("L'ALCOL RESTA NEL SANGUE", 370, qd(2, "l'alcol") - .1, T0[3], GIALLO, INK, 46, 2),
          st_('CAFFÈ: NO', 190, T0[3] + .1, T0[4], C_, '#FFF6E8', 46, -2), st_('DOCCIA FREDDA: NO', 300, qd(3, 'doccia') - .1, T0[4], C_, '#FFF6E8', 46, 2),
          st_('CIBO SALATO: NO', 410, qd(3, 'cibo') - .1, T0[4], C_, '#FFF6E8', 46, -2), st_('SOLO IL TEMPO', 530, qd(3, 'tempo') - .2, T0[4], V_, '#fff', 58, 2),
          st_('"CON UN CAFFÈ AMARO', 215, T0[4] + .1, T0[5], GIALLO, INK, 46, -2), st_('RECUPERI IN FRETTA"', 325, T0[4] + .5, T0[5], GIALLO, INK, 46, -2), st_('FALSO', 460, qd(4, 'falso.') - .1, T0[5], C_, '#FFF6E8', 78, 3),
          st_('FATTI PORTARE A CASA', 230, T0[5] + .1, qd(5, 'Buon') - .1, V_, '#fff', 54, -2), st_('BUON ANNO!', 230, qd(5, 'Buon'), D, GIALLO, INK, 76, 2)]
    k = lambda *v: (lambda t: v); px = lambda t: fr[min(n - 1, int(t * FPS))]
    keys = [(0, k(1.6, 1.75, HR + 2.7), lambda t: (px(t)[0], 1.6, px(t)[1] - .3), 46), (T0[1] - .2, k(3.0, 1.75, HR + 2.9), lambda t: (px(t)[0] - .5, 1.7, px(t)[1] - .55), 52), (T0[2], k(3.0, 1.75, HR + 2.9), k(-1.0, 1.7, HR + .2), 50),
            (T0[2] + .8, k(2.2, 1.7, HR + 2.2), k(-1.0, 1.75, HR + .5), 44), (T0[3], k(2.1, 1.7, HR + 2.2), k(-1.0, 1.75, HR + .5), 43), (T0[4], k(3.2, 1.8, HR + 2.4), k(-1.4, 1.8, HR + .1), 48),
            (T0[4] + 1.2, k(4.2, 2.6, HR + 2.0), k(-3.0, 1.7, HR - .6), 52), (T0[5], k(4.2, 2.6, HR + 2.0), k(-3.4, 1.7, HR - .6), 52), (D, k(.4, 2.7, HR + 3.0), k(-7.0, 1.9, HR - .6), 52)]
    return {'road': {'type': 'rettilineo', 'half_r': HR, 'half_l': HL, 'lampioni': [-30, -13.5, 7, 34]}, 'sera': 1, 'spente': {'rossa': 0, 'p0': 0, 'p1': 0}, 'fuochi': fuochi,
            'persone': [{'id': 'guida', 'maglia': '#e9dfc8', 'pantaloni': '#2f4468', 'tazza': 1, 'frames': fr}], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: autostrada, due auto entrano insieme nella corsia centrale (31/12)
def stessa_corsia(cp, tl, n):
    """CdS art. 154 c.1 e quiz ministeriali: 'Chi intende cambiare corsia deve controllare che la corsia che vuole occupare sia libera davanti / dietro
    per un tratto sufficiente' V; 'bisogna controllare che sulla corsia che si vuole occupare non stiano arrivando altri veicoli' V; 'per immettersi nella
    corsia di destra, non occorre alcuna particolare attenzione' F. La rossa (110 km/h) e' ferma nel riferimento, la strada scorre.
    Fasi: 0 scena, 1 pausa (rallentatore), 2 tutti e due, 3 perche', 4 replay fatto bene, 5 esame + la rossa entra dopo, 6 finale."""
    DX, CE, SX, V0 = 3.75, 0.0, -3.75, 110 / 3.6; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; tr = T0[4]; CAMB = 3.4
    ritmo = np.interp(t, [0, T0[1] - .5, T0[1] + .1, tr - .02, tr, D], [1, 1, .03, .03, 1, 1]); tau = np.concatenate([[0], np.cumsum(ritmo[1:] / FPS)])
    q1 = float(np.interp(T0[1], t, tau)); q4 = float(np.interp(tr, t, tau)); uno = t < tr; r = tau - q4             # r = tempo del replay
    vb, vc = (128 - 110) / 3.6, (80 - 110) / 3.6; c1 = q1 - 1.35                                                   # inizio del cambio di corsia sbagliato
    s_ = lambda a, x: np.array([smooth(a, a + CAMB, v) for v in x])
    entra = T0[5] - tr + 1.3                                                                                       # nel replay la rossa entra qui
    zr = np.where(uno, DX + (CE - DX) * s_(c1, tau), DX + (CE - DX) * s_(entra, r)); zw = np.where(uno, SX + (CE - SX) * s_(c1, tau), SX + (CE - SX) * s_(2.6, r))
    xw = np.where(uno, .6 + vb * (tau - q1), -13 + vb * r + .22 * np.maximum(0, r - 5) ** 2 * 0); xc = np.where(uno, 52 + vc * (tau - q1), 9 + 30 + vc * (r - entra - CAMB))
    def auto(cid, col, xs, zs, blink=None, tipo=None):
        vz = np.gradient(zs, np.maximum(tau, np.arange(n) * 1e-6)); vz[np.abs(np.gradient(zs)) > .5] = 0; fr = []
        for i in range(n): fr.append([round(float(min(170, max(-90, xs[i]))), 3), round(float(zs[i]), 4), round(math.pi / 2 - math.atan2(float(vz[i]), V0), 5), 0, 0, blink(i) if blink else 0, round(float((xs[i] + V0 * tau[i]) % (2 * math.pi * .365 * 1000)), 3), 0])
        c = {'id': cid, 'color': col, 'frames': fr}
        if tipo: c['tipo'] = tipo
        return c
    red = auto('rossa', ROSSA, np.zeros(n), zr, lambda i: -1 if (uno[i] and tau[i] > c1 - .3) or (not uno[i] and entra - 1.6 < r[i] < entra + CAMB - .3) else 0)
    white = auto('bianca', BIANCA, xw, zw, lambda i: 1 if (uno[i] and tau[i] > c1 - .3) or (not uno[i] and .8 < r[i] < 2.6 + CAMB - .3) else 0)
    cam = auto('camion', '#1c5fa8', xc, np.full(n, DX), tipo='camion')
    opp = []
    for j, (c, z) in enumerate([(GRIGIA, SX), (VERDE, 0), (BLU, SX), ('#d9a514', 0)]):
        o = auto(f'opp{j}', c, 170 - ((61 * tau + j * 75) % 300), np.full(n, -15.4 + z))
        for f in o['frames']: f[2] = -math.pi / 2; f[6] = -f[6]
        opp.append(o)
    cars = [red, white, cam] + opp
    dl = min(abs(zr[i] - zw[i]) - W3 for i in range(n) if uno[i] and abs(xw[i]) < L3 + 1); assert .8 < dl < 2.6, f'distanza laterale {dl:.2f}'
    for i in range(n):
        if abs(zr[i] - DX) < 2.6: assert xc[i] - 7 - L3 / 2 > 24, f'camion troppo vicino a {t[i]:.2f}s ({xc[i] - 9.15:.1f} m)'
        if not uno[i] and zr[i] < DX - .1: assert xw[i] - L3 > 30, f'la bianca e troppo vicina quando la rossa entra ({xw[i] - L3:.1f} m)'
        if not uno[i] and abs(zr[i] - zw[i]) < 2.5 : assert abs(xw[i]) > L3 + 25
    assert r[-1] > entra + CAMB, 'la rossa non finisce di entrare'
    print(f'stessa corsia: distanza laterale minima {dl:.2f} m; bianca a {xw[int((tr + entra) * FPS)]:.0f} m quando la rossa entra; camion a {xc[0]:.0f} m all inizio')
    C_, V_ = CORALLO, '#1e8a46'; tq = lambda i, w: quando(cp, tl, i, w)
    st_ = lambda txt, y, a, b, bg, fg=INK, size=52, rot=-2, x=540: {'type': 'sticker', 'text': txt, 'x': x, 'y': y, 'rot': rot, 't0': a, 't1': b, 'bg': bg, 'fg': fg, 'size': size}
    fu = lambda col, a, b: [{'type': 'path', 'pts': [[3.2, 2.9], [6.5, 1.6], [10.5, .75]], 'color': ROSSA, 't0': a, 't1': b, 'w': .4}, {'type': 'path', 'pts': [[3.8, -2.9], [7.1, -1.6], [11.1, -.75]], 'color': '#f4f4f0', 't0': a, 't1': b, 'w': .4}]
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[4] - .05}, {'type': 'badge', 'car': 'bianca', 'label': 'LUI', 'color': '#3a3f4a', 't0': 1.2, 't1': T0[4] - .05},
          st_('CHI SBAGLIA?', 230, .2, T0[1], GIALLO, INK, 66, -3), *fu(0, T0[1] - .9, T0[4] - .05),
          st_('A: TU · B: LUI · C: TUTTI E DUE', 455, T0[1], T0[2], C_, '#FFF6E8', 42, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          st_('C: TUTTI E DUE', 230, T0[2] + .1, T0[3], C_, '#FFF6E8', 64, -3), st_('LIBERA DAVANTI E DIETRO?', 365, tq(2, 'libera,') - .2, T0[3], GIALLO, INK, 46, 2),
          {'type': 'path', 'pts': [[-7, 0], [19, 0]], 'color': GIALLO, 't0': T0[3] + .2, 't1': T0[4] - .05, 'w': 3.3, 'senza_punta': 1, 'y': -.012, 'op': .4},
          st_('LA CORSIA ERA VUOTA...', 230, T0[3] + .1, T0[4], GIALLO, INK, 52, -2), st_('...MA CI ENTRAVA LUI', 365, tq(3, 'entrando') - .7, T0[4], C_, '#FFF6E8', 52, 2),
          st_('RIFACCIAMOLA', 215, T0[4] + .1, T0[4] + 1.7, V_, '#fff', 58, -2), st_('GUARDA ANCHE LA TERZA CORSIA', 230, tq(4, 'anche') - .3, tq(4, 'Lui') - .05, GIALLO, INK, 44, 2), st_('PRIMA LUI, POI TU', 230, tq(4, 'Lui'), T0[5], V_, '#fff', 58, -2),
          st_('"PER RIENTRARE A DESTRA', 215, T0[5] + .1, T0[6], GIALLO, INK, 42, -2), st_('NON SERVE ATTENZIONE"', 320, T0[5] + .5, T0[6], GIALLO, INK, 42, -2), st_('FALSO', 450, tq(5, 'Falso') - .1, T0[6], C_, '#FFF6E8', 74, 3),
          {'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': T0[4] + .2, 't1': D}, {'type': 'badge', 'car': 'bianca', 'label': 'LUI', 'color': '#3a3f4a', 't0': T0[4] + 1.6, 't1': T0[5] + .5},
          st_('GUARDA TUTTE LE CORSIE', 230, T0[6] + .1, D, V_, '#fff', 50, 2)]
    k = lambda *v: (lambda _: v); e = 1 / FPS
    keys = [(0, k(-19, 10.5, 1.2), k(6, 0, .1), 50), (T0[1] - 1.2, k(-17, 11.5, .6), k(5, 0, 0), 50), (T0[2], k(-13.5, 14.5, .2), k(3, 0, 0), 50), (T0[3], k(-10.5, 16.5, 0), k(3, 0, 0), 50), (T0[4] - e, k(-8.0, 18.5, 0), k(3, 0, 0), 50),
            (T0[4], k(-19, 11.0, .8), k(5, 0, .1), 50), (T0[5], k(-19, 11.0, .8), k(8, 0, .1), 50), (T0[6], k(-14, 7.0, 1.0), k(8, 0, .6), 52), (D, k(-13, 6.0, 1.0), k(8, 0, .5), 52)]
    return {'road': {'type': 'autostrada'}, 'scroll': [round(float(V0 * v), 3) for v in tau], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATO: inversione di marcia in tre mosse (31/12)
def inversione_3d(cp, tl, n):
    """Traiettorie di manovre_inversione (modello a bicicletta, ogni mossa si ferma a 25 cm dal cordolo, controllo 15 cm), strada di 7,5 m. Quiz ministeriali:
    si da' la precedenza ai veicoli che sopraggiungono V; la freccia resta accesa per tutta la manovra V; vietata vicino a incroci, curve e dossi V.
    Mondo: z = L/2 - y del modello. Fasi: 0 domanda (freccia), 1 pausa, 2 errore in un colpo solo, 3 freccia e precedenza, 4..6 mosse 1-3, 7 dove e' vietata."""
    import manovre_inversione as I
    LARGH = cp.get('larghezza', 7.5); H = LARGH / 2; mosse = I.inversione(LARGH); ok, msg = I.controlla(mosse, LARGH)
    if not ok: raise SystemExit('INVERSIONE: ' + msg)
    assert [m[0] for m in mosse] == ['avanti_sx', 'indietro_dx', 'avanti_sx', 'avanti_dritto'], 'il copione racconta 3 mosse'
    g = I.segs(mosse); ep, punto = I.errore_u(LARGH); err = [I.f(ep[0], 0, I.DM, False), I.m(ep, I.DM, False)]
    T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; qr = quando(cp, tl, 6, 'raddrizza') - .2
    fasi = {2: (err, T0[2] + .3, T0[2] + 3.2), 4: (g[1], T0[4] + .3, T1[4] - .4), 5: (g[2], T0[5] + .3, T1[5] - .5), 6: (g[3], T0[6] + .2, qr), 7: (g[4], qr + .05, T1[6] + 2.2)}
    def posa(q):
        prec = None
        for k in sorted(fasi):
            if k == 4 and q >= T0[3]: prec = None
            segs, ta, tb = fasi[k]
            if q < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if q <= tb: return S.posa_segs(segs, q - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        q = i / FPS; x, y, th, sz, retro = posa(q); cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th); mv = bool(prev) and 1e-4 < math.dist(prev, (x, y)) < .5
        if mv: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y)
        fr.append([round(cx, 4), round(H - cy, 4), round(math.pi / 2 + th, 5), round(sz, 4), 0.0 if mv or q > fasi[7][2] else .55, -1 if q < qr + .6 else 0, round(dist, 3), 1 if retro and T0[5] <= q < T1[5] else 0])
    red = {'id': 'rossa', 'color': ROSSA, 'frames': fr}; tp = T0[3] + (T1[3] - T0[3]) * .62
    passa = auto_costante('passa', '#e0a91c', n, 2.0, tp, -H / 2, -1, 9); cars = [red, passa]
    for i in range(0, n, 2):
        assert not P.sat(poligono(*fr[i][:3], .15), poligono(*passa['frames'][i][:3], .15)), f'urto con chi passa a {i / FPS:.2f}s'
        assert max(abs(q[1]) for q in poligono(*fr[i][:3])) < H - .05, 'sul marciapiede'
    pf = [q[1] for q in poligono(*fr[-1][:3])]; assert max(pf) < -.05, 'finale oltre la mezzeria'
    assert passa['frames'][int((T0[4] + .3) * FPS)][0] < -8, 'chi passa e ancora vicino'
    px, pz = punto[0], H - punto[1]; r = .5; V_, C_ = '#1e8a46', CORALLO; print(f'inversione: strada {LARGH} m, contatto errore x={px:.2f} z={pz:.2f}; x min/max {min(f[0] for f in fr):.1f}/{max(f[0] for f in fr):.1f}')
    st_ = lambda txt, y, a, b, bg, fg=INK, size=52, rot=-2, x=540: {'type': 'sticker', 'text': txt, 'x': x, 'y': y, 'rot': rot, 't0': a, 't1': b, 'bg': bg, 'fg': fg, 'size': size}
    qd = lambda i, w: quando(cp, tl, i, w)
    arco = [[1.5, H - 1.4], [4.0, H - 1.7], [5.6, H - 2.9], [5.9, 0], [5.4, -1.4], [3.6, -1.9], [.8, -1.9]]
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .4, 't1': T0[2]}, st_('IN UN COLPO SOLO?', 230, .2, T0[1], GIALLO, INK, 60, -3),
          {'type': 'path', 'pts': arco, 'color': GIALLO, 't0': .8, 't1': T0[2], 'w': .4}, st_('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          st_('NO: MARCIAPIEDE!', 230, T0[2] + .1, T0[3], C_, '#FFF6E8', 60, -3),
          *[{'type': 'path', 'pts': p_, 'color': '#ff3b3b', 't0': T0[2] + 3.1, 't1': T0[3], 'w': .2, 'y': .9, 'senza_punta': 1} for p_ in ([[px - r, pz - r], [px + r, pz + r]], [[px - r, pz + r], [px + r, pz - r]])],
          st_('FRECCIA E PRECEDENZA', 230, T0[3] + .1, T0[4], GIALLO, INK, 54, 2)]
    for txt_, a, b, rot in (('1 · TUTTO A SINISTRA', T0[4], T0[5], -2), ('2 · TUTTO A DESTRA', T0[5], T0[6], 2), ('3 · TUTTO A SINISTRA', T0[6], qr, -2), ('RADDRIZZA', qr, T0[7], 2)): ov.append(st_(txt_, 230, a + .1, b, GIALLO, INK, 44, rot, 400))
    ov += [{'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[4], 't1': T0[7], 'labels': [[T0[4], T0[5], 'TUTTO A SINISTRA'], [T0[5], T0[6], 'TUTTO A DESTRA'], [T0[6], qr, 'TUTTO A SINISTRA'], [qr, T0[7], 'RADDRIZZA']]},
           st_('R', 560, T0[5], T1[5], C_, '#fff', 48, 0, 900), st_('VIETATA VICINO A:', 200, T0[7] + .1, qd(7, 'Tu') - .1, C_, '#FFF6E8', 50, -2),
           st_('INCROCI', 320, qd(7, 'incroci') - .15, qd(7, 'Tu') - .1, GIALLO, INK, 50, 2, 250), st_('CURVE', 320, qd(7, 'curve') - .15, qd(7, 'Tu') - .1, GIALLO, INK, 50, -2, 560), st_('DOSSI', 320, qd(7, 'dossi.') - .15, qd(7, 'Tu') - .1, GIALLO, INK, 50, 2, 840),
           st_('FATTA IN 3 MOSSE!', 230, qd(7, 'Tu'), D, V_, '#fff', 60, 2)]
    k = lambda *v: (lambda _: v); alto, giu = k(-8.0, 15.5, 7.0), k(2.6, 0, -.1); rx = lambda q: fr[min(n - 1, int(q * FPS))][0]; segue, su = (lambda q: (rx(q) - 8.0, 9.5, 5.2)), (lambda q: (rx(q) + .6, 0, -1.2))
    keys = [(0, k(-7.5, 4.6, 4.6), k(2.6, .2, .2), 52), (1.4, k(-7.5, 4.8, 4.6), k(2.6, .2, .2), 52), (T0[1] - .3, k(-8.0, 12.5, 7.0), k(2.6, 0, -.1), 50), (T0[2], k(-8.0, 12.5, 7.0), k(2.6, 0, -.1), 50), (T0[2] + 2.6, k(-5.0, 10.5, 6.0), k(3.0, 0, -.6), 48), (T0[3] - .1, k(-5.0, 10.0, 6.0), k(3.0, 0, -.6), 48),
            (T0[3] + .9, k(-10.5, 11.5, 7.0), k(3.0, 0, 0), 50), (T0[4] - .2, k(-10.5, 11.5, 7.0), k(3.0, 0, 0), 50), (T0[4] + .8, alto, giu, 46), (qr - .8, alto, giu, 46), (qr + 1.6, segue, su, 50), (D, segue, su, 50)]
    return {'road': {'type': 'rettilineo', 'half_r': H, 'half_l': H}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATI dell'1/1/2027
def _st(txt, y, a, b, bg=GIALLO, fg=INK, size=52, rot=-2, x=540):
    return {'type': 'sticker', 'text': txt, 'x': x, 'y': y, 'rot': rot, 't0': a, 't1': b, 'bg': bg, 'fg': fg, 'size': size}

def contromano(cp, tl, n):
    """CdS art. 157 c.2 e c.4 e quiz ministeriali: 'in caso di sosta nei centri abitati, deve collocare il veicolo il piu' vicino possibile al margine
    destro della carreggiata, parallelamente ad esso e secondo il senso di marcia' V; 'nelle strade urbane a senso unico la sosta e' consentita anche
    lungo il margine sinistro, purche' rimanga uno spazio non inferiore a tre metri' V; '... e' sempre consentita anche lungo il margine sinistro' F.
    Strada di 11 m con auto in sosta sui due lati. Dalla battuta 4 la strada diventa a senso unico (road.senso_unico_da: via la mezzeria, frecce a terra).
    Fasi: 0 domanda (la rossa attraversa e si mette contromano), 1 pausa, 2 no + come si fa (blu a destra), 3 ripartenza, 4 senso unico, 5 esame."""
    H = 5.5; ZA = H - .40 - W3 / 2; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; XP = 6.0; s0 = 26.0; MP = math.pi / 2
    red, _ = auto_su_retta('rossa', ROSSA, n, [-2, 0, 4.9, D + 1], [-13, 0, s0, s0 + .001], XP - s0, Z_LANE, 1, 0,
                           lat=lambda s: (ZA + Z_LANE) * smooth(s0 - 18, s0 - 1.5, s), blink=lambda t: -1 if .3 < t < 4.9 else 0)
    blu, _ = auto_su_retta('blu', BLU, n, [-2, 0, T0[2] + .2, T0[2] + 4.4, D + 1], [-.002, -.001, 0, s0 + 8, s0 + 8.001], XP - 1 - s0 - 8, Z_LANE, 1, 0,
                           lat=lambda s: -(ZA - Z_LANE) * smooth(s0 - 3.5, s0 + 7.9, s), blink=lambda t: 1 if T0[2] + .4 < t < T0[2] + 4.6 else 0)
    for i in range(n):                                              # ferme: spente
        if i / FPS > T0[2]: red['frames'][i][4] = 0.0
        if i / FPS > T0[2] + 5.0: blu['frames'][i][4] = 0.0
        if i / FPS < T0[2]: blu['frames'][i][0] = -70.0
    sx = [(-14.5, GRIGIA), (-8.3, BIANCA), (14.0, VERDE), (20.3, GRIGIA), (26.6, BIANCA)]; dx = [(-13.8, '#8c2f2a'), (-7.4, VERDE), (13.2, BIANCA), (19.6, '#35506e'), (26.0, GRIGIA)]
    ferme = [auto_ferma(f's{j}', c, x, -ZA, -MP, n) for j, (x, c) in enumerate(sx)] + [auto_ferma(f'd{j}', c, x, ZA, MP, n) for j, (x, c) in enumerate(dx)]
    for c in ferme[:len(sx)]: c['frames'] = [[f[0], f[1], MP if i / FPS >= T0[4] else -MP] + f[3:] for i, f in enumerate(c['frames'])]    # a senso unico: tutte nello stesso verso
    opp = [auto_costante('opp0', '#e0a91c', n, 1.0, T0[3] + 2.2, -Z_LANE, -1, 7.5), auto_costante('opp1', GRIGIA, n, 55, 0, -Z_LANE, -1, 1.0)]
    for i in range(n):
        t = i / FPS; opp[1]['frames'][i][0] = 200.0
        if not T0[2] + 1 < t < T0[4]: opp[0]['frames'][i][0] = 190.0
    uno = [auto_costante('uno0', '#e0a91c', n, 4.0, T0[4] + 3.4, 0.0, 1, 7.0), auto_costante('uno1', BIANCA, n, 4.0, T0[5] + 5.0, 0.0, 1, 7.0)]
    for i in range(n):
        for c in uno:
            if i / FPS < T0[4]: c['frames'][i][0] = -200.0 - 20 * (c is uno[1])
    cars = [red, blu] + ferme + opp[:1] + uno; nessun_urto(cars, n, marg=.3)
    for i in range(n):
        pz = [q[1] for q in poligono(*red['frames'][i][:3])]; assert min(pz) > -H + .15 and max(pz) < H - .15, f'rossa sul marciapiede a {i / FPS:.2f}s'
        pz = [q[1] for q in poligono(*blu['frames'][i][:3])]; assert min(pz) > .05 and max(pz) < H - .05, f'blu fuori posto a {i / FPS:.2f}s'
    libero = 2 * (ZA - W3 / 2); assert libero > 3; print(f'contromano: spazio libero nel senso unico {libero:.2f} m')
    V_, C_ = '#1e8a46', CORALLO; f3 = quando(cp, tl, 4, 'tre'); fa = quando(cp, tl, 5, 'falso,')
    croce = [{'type': 'path', 'pts': p_, 'color': '#ff3b3b', 't0': T0[2] + .3, 't1': T0[4] - .1, 'w': .28, 'y': 1.5, 'senza_punta': 1} for p_ in ([[XP - 1.3, -ZA - .9], [XP + 1.3, -ZA + .9]], [[XP - 1.3, -ZA + .9], [XP + 1.3, -ZA - .9]])]
    zf = ZA - W3 / 2 - .1
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .4, 't1': T0[2]}, _st('CONTROMANO?', 230, .2, T0[1], size=66, rot=-3),
          _st('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]}, *croce,
          _st('NO, SE È A DOPPIO SENSO', 230, T0[2] + .1, T0[3], C_, '#FFF6E8', 52, -3),
          {'type': 'badge', 'car': 'blu', 'label': '✓', 'color': V_, 't0': T0[2] + 3.6, 't1': T0[4] - .1}, _st('A DESTRA, NEL SENSO DI MARCIA', 365, T0[2] + 2.0, T0[3], V_, '#fff', 42, 2),
          _st('RIPARTI DI FRONTE A LORO', 230, T0[3] + .1, T0[4], size=50, rot=2),
          {'type': 'path', 'pts': [[XP + 2.6, -ZA], [XP + 4.6, -ZA + .7], [XP + 6.4, -Z_LANE - .3], [XP + 8.6, -Z_LANE + .3]], 'color': '#ff3b3b', 't0': T0[3] + .4, 't1': T0[4] - .1, 'w': .35},
          _st('SENSO UNICO: ANCHE A SINISTRA', 230, T0[4] + .1, f3 - .1, V_, '#fff', 44, -2), _st('ALMENO 3 METRI LIBERI', 230, f3, T0[5], size=54, rot=2),
          {'type': 'path', 'pts': [[-1.2, 0], [-1.2, -zf]], 'color': GIALLO, 't0': f3, 't1': D, 'w': .22}, {'type': 'path', 'pts': [[-1.2, 0], [-1.2, zf]], 'color': GIALLO, 't0': f3, 't1': D, 'w': .22},
          _st('"SEMPRE CONSENTITA"', 230, T0[5] + 1.5, fa - .1, size=54, rot=-2), _st('"SEMPRE" = FALSO', 230, fa, D, C_, '#FFF6E8', 64, 2)]
    k = lambda *v: (lambda _: v); e = 1 / FPS; rp = lambda t: red['frames'][min(n - 1, max(0, int(t * FPS)))]
    seg, g0 = (lambda t: (rp(t)[0] - 8.8, 4.2, rp(t)[1] * .55 + 1.7)), (lambda t: (rp(t)[0] + 7, .6, rp(t)[1] * .75 - 1.8))
    keys = [(0, seg, g0, 54), (3.2, seg, g0, 54), (5.0, k(-5.5, 7.6, 3.2), k(5.6, .3, -2.6), 52), (T0[2] - e, k(-4.8, 7.2, 3.2), k(5.6, .3, -2.6), 52),
            (T0[2] + 1.4, k(-9.8, 13.0, .4), k(4.4, 0, -.1), 54), (T0[3], k(-9.4, 13.0, .4), k(4.6, 0, -.1), 54), (T0[3] + 1.0, k(-4.5, 7.0, 1.6), k(8.0, .2, -2.4), 54), (T0[4] - e, k(-4.0, 6.8, 1.6), k(8.4, .2, -2.4), 54),
            (T0[4], k(-12.0, 10.5, 0), k(3.0, 0, 0), 54), (T0[5], k(-11.0, 11.5, 0), k(3.0, 0, 0), 54), (D, k(-11.0, 10.8, 0), k(3.0, 0, 0), 54)]
    return {'road': {'type': 'rettilineo', 'half_r': H, 'half_l': H, 'senso_unico_da': round(T0[4], 3)}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

def moto_emergenza(cp, tl, n):
    """CdS art. 176 c.1 lett. c) e c.4 e quiz ministeriali: 'In caso di traffico intenso, i motocicli possono circolare sulle corsie di emergenza' F;
    '(corsia A) vietata al transito degli autoveicoli ma non al transito dei motocicli' F; 'in caso di guasto o malessere' V; per uscire dal preavviso dei 500 m V.
    La riforma che apre la corsia alle moto e' solo uno schema (Consiglio dei ministri 13/10/2026), non in vigore. Stessa coda di coda_emergenza, noi in moto.
    Fasi: 0 domanda, 1 pausa, 2 no, 3 a cosa serve (passa l'ambulanza), 4 uscita dal cartello, 5 esame, 6 oggi vale questa."""
    DX, CE, SX, EM = 3.75, 0.0, -3.75, 7.3; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; DIM = {'moto': (2.15, .85), 'ambulanza': (5.9, 2.15), 'camion': (14.0, 2.5)}
    inte = lambda v: np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / FPS)])
    coda = lambda a, w, f: inte(np.maximum(.35, a + w * np.sin(2 * math.pi * t / 7.5 + f)))
    sd, sc, ss = coda(1.5, .8, 0), coda(1.7, .9, 1.6), coda(1.8, .9, 3.1); tc, CAMB = quando(cp, tl, 4, 'cinquecento') + .5, 4.6
    xr = sd + inte(np.interp(t, [0, tc - .5, tc + 1.6, tc + CAMB, tc + CAMB + 3, D + 9], [0, 0, 2.0, 3.4, 5.6, 5.8])); vr = np.gradient(xr) * FPS
    zr = np.array([DX + (EM - DX) * smooth(tc, tc + CAMB, q) for q in t]); XS = float(np.interp(tc - .8, t, xr)) + 1.1 - .6
    def fr(x, z, blink=None):
        vx = np.gradient(x) * FPS; vz = np.gradient(z) * FPS; a = np.gradient(vx) * FPS
        return [[round(float(min(170, max(-90, x[i] - xr[i]))), 3), round(float(z[i]), 4), round(math.pi / 2 - math.atan2(vz[i], max(vx[i], .3)), 5), 0,
                 .5 if a[i] < -.25 else 0, blink(t[i]) if blink else 0, round(float(x[i]), 3), 0] for i in range(n)]
    cars = [{'id': 'tu', 'tipo': 'moto', 'color': ROSSA, 'frames': fr(xr, zr, lambda q: 1 if tc - 1.6 < q < tc + CAMB - .3 else 0)}]; dim = {'tu': DIM['moto']}
    L, DA = 118.0, -24.0
    file = [('d', DX, sd, [(8.6, BLU), (21.0, None), (33.5, BIANCA), (43.0, VERDE), (53.0, GRIGIA), (65.7, None), (78.5, BIANCA), (-11.5, GRIGIA)]),
            ('c', CE, sc, [(3.5, GRIGIA), (13.0, BIANCA), (23.5, '#7a2f8a'), (33.5, BLU), (46.5, None), (59.5, GRIGIA), (70.0, BIANCA), (81.0, VERDE), (-7.5, BLU)]),
            ('s', SX, ss, [(-3.0, BIANCA), (8.0, VERDE), (18.0, GRIGIA), (28.5, BLU), (39.5, BIANCA), (51.0, '#d9761c'), (63.0, GRIGIA), (75.0, BLU), (86.0, BIANCA)])]
    for sig, z, s, el in file:
        for j, (x0, col) in enumerate(el):
            x = (x0 + s - xr - DA) % L + DA; f = fr(x0 + s, np.full(n, z)); c = {'id': f'{sig}{j}', 'color': col or ['#1c5fa8', '#2f7d4f'][j % 2], 'frames': f}
            for i in range(n): f[i][0] = round(float(x[i]), 3)
            dim[c['id']] = DIM['camion'] if col is None else (L3, W3)
            if col is None: c['tipo'] = 'camion'
            cars.append(c)
    def passa(cid, tipo, col, tp, v):                               # veicolo a velocita' costante sull'emergenza, accanto a noi all'istante tp
        cars.append({'id': cid, 'tipo': tipo, 'color': col, 'frames': fr(v * (t - tp) + float(np.interp(tp, t, xr)), np.full(n, EM))}); dim[cid] = DIM[tipo]
    passa('furbo0', 'moto', '#e0a91c', 1.5, 9.0); passa('furbo1', 'moto', '#e0a91c', T0[2] + 1.5, 9.0); passa('amb', 'ambulanza', '#f4f4f0', T0[3] + 2.4, 13.0)
    def pol(c, i, m):
        x, z, yaw = c['frames'][i][:3]; fx, fz = math.sin(yaw), math.cos(yaw); hl, hw = dim[c['id']][0] / 2 + m, dim[c['id']][1] / 2 + m
        return [(x + a * fx + b * fz, z + a * fz - b * fx) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]
    for i in range(0, n, 3):
        pr = pol(cars[0], i, .2)
        for c in cars[1:]:
            if abs(c['frames'][i][0]) < 14 and P.sat(pr, pol(c, i, .2)): raise SystemExit(f"URTO moto-{c['id']} a {i / FPS:.2f} s")
        for a, b in (('furbo1', 'amb'), ('furbo0', 'furbo1')):
            A, B = (next(c for c in cars if c['id'] == q) for q in (a, b)); xa, xb = A['frames'][i][0], B['frames'][i][0]
            if -89 < xa < 90 and -89 < xb < 90: assert abs(xa - xb) > 8, f'{a} e {b} troppo vicini a {t[i]:.1f}s'
        zz = [q[1] for q in pol(cars[0], i, 0)]; assert max(zz) < 8.75, 'moto contro il guardrail'
        if t[i] < tc: assert max(zz) < 5.6, 'moto sulla striscia prima del cartello'
    for sig, *_ in file:
        q = [c for c in cars if c['id'][0] == sig and c['id'][1:].isdigit()] + ([cars[0]] if sig == 'd' else [])
        for i in range(0, n, 10):
            o = sorted((c['frames'][i][0], dim[c['id']][0]) for c in q if c['id'] != 'tu' or t[i] < tc)
            for (xa, la), (xb, lb) in zip(o, o[1:]): assert xb - xa - (la + lb) / 2 > 1.5, f'coda {sig}: veicoli sovrapposti a {t[i]:.1f}s ({xa:.1f}, {xb:.1f})'
    assert np.interp(tc + CAMB, t, t) < T1[4] + 3
    print(f'moto: cartello a {XS:.1f} m, cambio corsia a {float(np.interp(tc, t, xr)):.1f} m ({tc:.1f} s), velocita finale {vr[-2] * 3.6:.0f} km/h, veicoli {len(cars)}')
    for j, (col, dz) in enumerate([(VERDE, -3.75), (GRIGIA, 0), (BIANCA, -3.75)]):
        x = np.array([170 - ((float(xr[i]) + 33 * t[i] + j * 95) % 300) for i in range(n)])
        cars.append({'id': f'opp{j}', 'color': col, 'frames': [[round(float(x[i]), 3), -15.4 + dz, -math.pi / 2, 0, 0, 0, round(33 * float(t[i]), 3), 0] for i in range(n)]})
    C_, V_ = CORALLO, '#1e8a46'; qd = lambda i, w: quando(cp, tl, i, w); te = qd(4, 'Allora')
    ov = [{'type': 'badge', 'car': 'tu', 'label': 'TU', 'color': ROSSA, 't0': .4, 't1': T0[3]}, _st('IN MOTO SI PUÒ?', 230, .2, T0[1], size=64, rot=-3),
          {'type': 'path', 'pts': [[3, EM], [22, EM]], 'color': GIALLO, 't0': 3.0, 't1': T0[2], 'w': .55},
          _st('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          _st('NO, NEMMENO IN MOTO', 230, T0[2] + .1, T0[3], C_, '#FFF6E8', 58, -3), {'type': 'badge', 'car': 'furbo1', 'label': '✕', 'color': '#c8102e', 't0': T0[2] + .3, 't1': T0[3]},
          _st('GUASTO O MALESSERE', 230, qd(3, 'guasto') - .2, qd(3, 'deve') - .1, size=54, rot=2), _st('LIBERA PER I SOCCORSI', 230, qd(3, 'deve'), T0[4], V_, '#fff', 54, -2),
          _st('ECCEZIONE: DEVI USCIRE', 200, T0[4] + .1, te, size=52, rot=2), _st('SOLO DA QUESTO CARTELLO', 200, te + .1, tc + 1.2, V_, '#fff', 50, -2),
          {'type': 'img', 'img': 'uscita500', 'x': 330, 'y': 470, 'h': 360, 'rot': -2, 't0': te + .3, 't1': tc + 1.2}, _st("PIANO, FINO ALL'USCITA", 230, tc + 1.3, T0[5], size=52, rot=2),
          _st('QUIZ: "I MOTOCICLI POSSONO"', 230, T0[5] + .3, qd(5, 'falso') - .3, size=46, rot=-2), _st('FALSO', 230, qd(5, 'falso') - .2, T0[6], C_, '#FFF6E8', 84, 2),
          _st('OGGI VALE QUESTA REGOLA', 230, qd(6, 'oggi') - .2, D, size=52, rot=-2)]
    k = lambda *v: (lambda _: v)
    keys = [(0, k(-7.0, 3.1, 5.3), k(8, .6, 5.3), 54), (T0[1], k(-6.8, 3.4, 5.2), k(8, .5, 5.4), 54), (T0[2], k(-7.0, 3.6, 5.2), k(8, .5, 5.4), 54), (T0[3], k(-9.0, 6.4, 4.4), k(9, .3, 5.6), 54),
            (T0[3] + 2.4, k(-9.5, 6.8, 3.4), k(8, .3, 6.0), 54), (T0[4], k(-8.4, 4.4, 4.9), k(10, .8, 6.6), 54), (tc, k(-8.2, 4.2, 5.0), k(9, .8, 6.6), 54), (tc + CAMB, k(-8.2, 4.8, 6.2), k(9, .3, 6.0), 54), (D, k(-7.4, 3.8, 6.6), k(10, .5, 5.8), 56)]
    return {'road': {'type': 'autostrada', 'cartello': {'x': round(XS, 2), 'img': 'uscita500', 'w': 3.8}}, 'scroll': [round(float(v), 3) for v in xr], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'uscita500': os.path.join(QUI, 'img_segnali', 'uscita_500m_autostrada_quiz182.png')}, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

def pettine_storto(cp, tl, n):
    """Pettine in retromarcia entrato storto e correzione (TT.manovra_correzione: modello a bicicletta, controllo 15 cm). Strada 'pettine', z = 5 - y.
    Fasi: 0 entrata storta + domanda, 1 pausa SINISTRA o DESTRA, 2 avanti tutto a sinistra, 3 indietro tutto a destra, 4 dritto in fondo, 5 replay dell'errore, 6 consiglio (di nuovo nel posto)."""
    _, stat = TT.manovra_pettine_retro(); g = TT.manovra_correzione(stat); HR = 5.0
    ok, msg = TT.controlla(g, stat, 0.15, bordo_alto=11.4, bordo_basso=0.1)
    if not ok: raise SystemExit('PETTINE STORTO: ' + msg)
    T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; DM = max(abs(q[3]) for s in g[2] for q in s[0])
    # entrata accorciata: il primo tratto dritto parte da 5 m prima
    a0 = g[1][0]; entr = [(a0[0][int(len(a0[0]) * .72):], a0[1], a0[2])] + list(g[1][1:]); qf = quando(cp, tl, 0, 'Ora') - .1
    fasi = [(0, entr, .1, qf), (2, g[2], T0[2] + .9, T1[2] - .3), (3, g[3], T0[3] + .3, T1[3] - .3), (4, g[4], T0[4] + .2, T1[4] - .7)]; replay = (entr, T0[5] + .1, T1[5] - .8)
    def posa(q):
        if T0[5] <= q < T0[6]: return S.posa_segs(replay[0], q - replay[1], replay[2] - replay[1])
        prec = None
        for _, segs, ta, tb in fasi:
            if q < ta: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if q <= tb: return S.posa_segs(segs, q - ta, tb - ta)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        q = i / FPS; x, y, th, sz, retro = posa(q); cx, cy = x + P.C_OFF * math.cos(th), y + P.C_OFF * math.sin(th); mv = bool(prev) and 1e-4 < math.dist(prev, (x, y)) < 1.0
        if mv: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y); spenta = q >= T0[6]
        fr.append([round(cx, 4), round(HR - cy, 4), round(math.pi / 2 + th, 5), round(sz, 4), 0.0 if mv or spenta else .55, 1 if q < qf or T0[5] <= q < T0[6] else 0, round(dist, 3), 1 if retro and not spenta else 0])
    blu = {'id': 'blu', 'color': BLU, 'frames': fr}; cols = [BIANCA, GRIGIA, '#8c2f2a', BIANCA, GRIGIA, '#35506e', '#c9c2b2']
    parked = [auto_ferma(f'p{j}', cols[j % 7], x, HR - y, 0.0, n) for j, (x, y, th, _) in enumerate(stat)] + [auto_ferma(f'q{j}', c, k_ * TT.POSTO, HR - 2.6, 0.0, n) for j, (c, k_) in enumerate([(BIANCA, -6), (ROSSA, -7), (GRIGIA, 5), (BIANCA, 6)])]
    cars = [blu] + parked; nessun_urto(cars, n, marg=.28)
    st0 = fr[int((T0[1] + .5) * FPS)]; fin = fr[int((T0[6] + .5) * FPS)]; ang = abs(math.degrees(st0[2])) % 180; ang = min(ang, 180 - ang)
    print(f'pettine storto: angolo {ang:.0f} gradi, finale x={fin[0]:.2f} yaw={math.degrees(fin[2]):.1f}'); assert abs(fin[0]) < .15 and 15 < ang < 50
    V_, C_ = '#1e8a46', CORALLO; te = quando(cp, tl, 5, 'Avevi')
    fx, fz = math.sin(st0[2]), math.cos(st0[2])
    mx, mz = st0[0] + fx * 2.4, st0[1] + fz * 2.4
    def arco(verso):                                                # freccia a terra dal muso: verso +1 = sinistra dell'auto
        out, h, x, z = [], st0[2], mx, mz
        for _ in range(9): out.append([round(x, 3), round(z, 3)]); x += math.sin(h) * .36; z += math.cos(h) * .36; h += verso * .11
        return out
    ov = [{'type': 'badge', 'car': 'blu', 'label': 'TU', 'color': BLU, 't0': .4, 't1': T0[1]}, _st('ENTRATO STORTO!', 230, .2, qf + .2, C_, '#FFF6E8', 64, -3), _st('DA CHE PARTE GIRI?', 230, qf + .3, T0[1], size=56, rot=2),
          {'type': 'path', 'pts': arco(1), 'color': GIALLO, 't0': T0[1] - .8, 't1': T0[2], 'w': .26}, {'type': 'path', 'pts': arco(-1), 'color': CORALLO, 't0': T0[1] - .8, 't1': T0[2], 'w': .26},
          _st('SINISTRA', 480, T0[1], T0[2], GIALLO, INK, 50, -3, 290), _st('O DESTRA?', 480, T0[1], T0[2], C_, '#FFF6E8', 50, 3, 780), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          _st('1 · AVANTI', 230, T0[2] + .1, T0[3], size=50, x=370), _st('2 · INDIETRO', 230, T0[3] + .1, T0[4], size=50, x=370, rot=2), _st('3 · DRITTO IN FONDO', 230, T0[4] + .1, T0[5], size=44, x=390),
          {'type': 'volante', 'car': 'blu', 'max': DM, 't0': T0[2] + .1, 't1': T0[5], 'labels': [[T0[2], T0[3], 'TUTTO A SINISTRA'], [T0[3], T0[4], 'TUTTO A DESTRA'], [T0[4], T0[5], 'DRITTO']]},
          _st('R', 560, T0[3] + .1, T0[5], C_, '#fff', 48, 0, 900),
          _st('RIVEDIAMO L\'ERRORE', 230, T0[5] + .1, te - .1, size=54), _st('RUOTE DRITTE TROPPO PRESTO', 230, te, T0[6], C_, '#FFF6E8', 46, 2), _st('RADDRIZZATO IN 3 MOSSE!', 230, T0[6] + .1, D, V_, '#fff', 50, -2)]
    k = lambda *v: (lambda _: v); e = 1 / FPS; alto, giu = k(-4.0, 13.5, -12.0), k(1.7, 0, -1.0)
    keys = [(0, k(-1.4, 10.2, -13.2), k(4.2, 0, -2.2), 57), (2.0, k(-1.4, 10.2, -13.2), k(4.2, 0, -2.2), 57), (qf - .6, k(-3.0, 9.0, -12.0), k(2.2, 0, -1.8), 54), (T0[1], k(-3.0, 11.0, -11.0), k(2.0, 0, -1.8), 50), (T0[2] - e, k(-3.0, 11.0, -11.0), k(2.0, 0, -1.8), 50),
            (T0[2] + .9, alto, giu, 45), (T0[5] - e, alto, giu, 45), (T0[5], k(7.5, 11.0, -11.5), k(1.6, 0, -2.4), 52), (T0[6] - e, k(6.5, 10.0, -11.0), k(1.4, 0, -1.8), 50), (T0[6], k(-4.5, 5.5, -7.5), k(.4, .2, 1.0), 52), (D, k(-3.4, 4.6, -7.0), k(.3, .3, 1.2), 52)]
    return {'road': {'type': 'pettine'}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATI del 2/1/2027
def parcheggio_incrocio(cp, tl, n):
    """CdS art. 158 c.1 f) (fermata e sosta vietate nei centri abitati in corrispondenza delle intersezioni e a meno di 5 m dal prolungamento del bordo
    piu' vicino della carreggiata trasversale, salvo diversa segnalazione) e quiz ministeriale V: 'Nei centri abitati, la fermata e la sosta sono vietate in
    corrispondenza delle aree di intersezione e in prossimita' di esse a meno di 5 metri, salvo diversa segnalazione'. Strada principale nord-sud, chi arriva
    da est e ovest ha il triangolo. La rossa parcheggia sul lato destro del braccio sud. Fasi: 0 domanda (a 2 m), 1 pausa, 2 cinque (arretra), 3 da dove si conta, 4 fermata, 5 replay a 2 m: la blu
    da est non vede la bianca, 6 finale a 5 m."""
    H = 5.5; XP = H - .40 - W3 / 2; LN = 1.75; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS
    z2, z5 = H + 2 + L3 / 2, H + 5 + L3 / 2; s0 = 27.0; ARR = 4.6
    red, _ = auto_su_retta('rossa', ROSSA, n, [-2, 0, ARR, D + 1], [-13, 0, s0, s0 + .001], LN, z2 + s0, 0, -1,
                           lat=lambda s: -(XP - LN) * smooth(s0 - 16, s0 - 1.5, s), blink=lambda t: 1 if .3 < t < ARR + .2 else 0)
    ta, tb = T0[2] + .7, T0[2] + 3.6                                # arretra dritta da 2 a 5 metri
    base = red['frames'][int(T0[1] * FPS)]
    for i in range(n):
        t = i / FPS; f = red['frames'][i]
        if t < T0[2]: continue
        u = 0 if T0[5] <= t < T0[6] else smooth(ta, tb, t)
        f[0], f[1], f[2] = base[0], round(z2 + 3.0 * u, 4), base[2]; f[3] = f[4] = f[5] = 0; f[6] = round(base[6] - 3.0 * u, 3); f[7] = 1 if ta - .2 < t < tb + .1 else 0
    ferme = [auto_ferma(f'p{j}', c, XP, z, math.pi, n) for j, (z, c) in enumerate([(30.5, GRIGIA), (36.8, BIANCA), (43.2, VERDE)])]
    ferme += [auto_ferma(f'o{j}', c, -XP, z, 0.0, n) for j, (z, c) in enumerate([(16.5, '#35506e'), (23.0, BIANCA), (29.4, '#8c2f2a')])]
    # blu: da est, si ferma prima dei triangoli; bianca: da sud verso nord sulla principale, passa mentre la blu aspetta
    XB = H + 1.05 + L3 / 2; blu = auto_ferma('blu', BLU, XB, -LN, -math.pi / 2, n); vw = 7.0; q1 = quando(cp, tl, 5, 'La') - .2; q2 = T1[5] - 1.0; zb0 = H + 13.4
    sw = np.concatenate([[0], np.cumsum(np.interp(np.arange(1, n) / FPS, [0, q1 - .25, q1 + .15, q2, q2 + .5, D + 9], [vw, vw, 1.6, 1.6, vw, vw]) / FPS)]); sw = sw - sw[int(q1 * FPS)]
    bia = {'id': 'bianca', 'color': '#e0a91c', 'frames': [[LN, round(float(zb0 - sw[i]), 4), math.pi, 0, 0, 0, round(float(sw[i]) + 300, 3), 0] for i in range(n)]}
    for i in range(n):
        t = i / FPS; dentro = T0[5] <= t < T0[6]
        if not dentro: blu['frames'][i] = [150.0] + blu['frames'][i][1:]; bia['frames'][i][1] = 150.0
        else:
            for c in ferme[3:]: c['frames'][i] = [150.0] + c['frames'][i][1:]       # nel replay il lato opposto e' vuoto: si vede solo chi arriva
            blu['frames'][i] = blu['frames'][i][:4] + [.55] + blu['frames'][i][5:]
    cars = [red] + ferme + [blu, bia]; nessun_urto(cars, n)
    for i in range(n):
        px = [q[0] for q in poligono(*red['frames'][i][:3])]; assert max(px) < H - .15 and min(px) > .05, f'rossa fuori posto a {i / FPS:.2f}s'
    muso = lambda t: red['frames'][int(t * FPS)][1] - L3 / 2 - H
    print(f'incrocio: muso a {muso(T0[1] + 1):.2f} m nella domanda, {muso(T0[3] + 1):.2f} m dopo, {muso(T0[5] + 1):.2f} m nel replay, {muso(D - .2):.2f} m alla fine')
    assert abs(muso(T0[1] + 1) - 2) < .05 and abs(muso(D - .2) - 5) < .02
    # visibilita' dal posto guida della blu: raggi dall'occhio alla fiancata della gialla, ostacolo = la rossa
    OCCHIO = (XB - .35, -LN + .35)
    def coperta(zr, zb):
        R_ = [(XP - W3 / 2, zr - L3 / 2), (XP + W3 / 2, zr - L3 / 2), (XP + W3 / 2, zr + L3 / 2), (XP - W3 / 2, zr + L3 / 2)]; k = 0
        for q in poligono(LN, zb, math.pi) + [(LN, zb)]:
            seg = [OCCHIO, q, (q[0] + .001, q[1] + .001), (OCCHIO[0] + .001, OCCHIO[1] + .001)]; k += bool(P.sat(seg, R_))
        return k == 5
    nas = [z / 4 for z in range(20, 200) if coperta(z2, z / 4)]; print(f'la gialla e tutta nascosta alla blu tra {min(nas) - H:.1f} e {max(nas) - H:.1f} m dall incrocio (rossa a 2 m)')
    tn = [i / FPS for i in range(int(T0[5] * FPS), int(T0[6] * FPS)) if coperta(z2, bia['frames'][i][1])]; print(f'nascosta nel video da {tn[0]:.2f} a {tn[-1]:.2f} s (fase 5: {T0[5]:.2f}-{T0[6]:.2f})')
    V_, C_ = '#1e8a46', CORALLO; xm = XP - W3 / 2 - .55; qd = lambda i, w: quando(cp, tl, i, w)
    zona = lambda a, b, col, op=.45: {'type': 'path', 'pts': [[XP, H + .02], [XP, H + 5]], 'color': col, 't0': a, 't1': b, 'w': W3 + .5, 'senza_punta': 1, 'y': -.012, 'op': op}
    metro = lambda d, a, b, col: [{'type': 'path', 'pts': [[xm, H], [xm, H + d]], 'color': col, 't0': a, 't1': b, 'w': .16, 'senza_punta': 1},
                                  *[{'type': 'path', 'pts': [[xm - .4, H + q], [xm + .4, H + q]], 'color': col, 't0': a, 't1': b, 'w': .16, 'senza_punta': 1} for q in range(0, d + 1)]]
    bordo = lambda a, b: {'type': 'path', 'pts': [[-.2, H], [H + 2.6, H]], 'color': '#ff3b3b', 't0': a, 't1': b, 'w': .2, 'senza_punta': 1, 'y': .19}
    ov = [{'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .4, 't1': T0[2]}, _st('QUANTI METRI LASCI?', 230, .2, T0[1], size=58, rot=-3),
          _st('A: 2', 480, T0[1], T0[2], size=62, rot=-3, x=230), _st('B: 5', 480, T0[1], T0[2], size=62, rot=2, x=540), _st('C: 10', 480, T0[1], T0[2], size=62, rot=-2, x=850), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          _st('B: 5 METRI', 230, T0[2] + .1, T0[3], V_, '#fff', 72, -3), *metro(5, T0[2] + 1.0, T0[4] - .1, '#10d48e'), zona(T0[2] + .4, T0[4] - .1, '#ff3b3b'),
          _st('DAL BORDO DELLA STRADA', 230, T0[3] + .1, T0[4], size=52, rot=2), bordo(T0[3] + .3, T0[4] - .1),
          _st('NIENTE SOSTA', 230, T0[4] + .1, T0[5], C_, '#FFF6E8', 56, -2), _st('E NIENTE FERMATA', 365, qd(4, 'fermata:') - .1, T0[5], C_, '#FFF6E8', 56, 2), zona(T0[4], T0[5] - .1, '#ff3b3b', .6),
          _st('PARCHEGGI A 2 METRI...', 230, T0[5] + .1, T0[5] + 1.7, size=52, rot=-2), _st('COSA VEDE CHI ESCE', 230, T0[5] + 1.8, qd(5, 'La') - .1, size=54, rot=2), _st('NON LA VEDE ARRIVARE!', 230, qd(5, 'La'), T0[6], C_, '#FFF6E8', 54, -2),
          _st('5 METRI LIBERI', 230, T0[6] + .1, D, V_, '#fff', 64, 2), *metro(5, T0[6] + .2, D, '#10d48e')]
    k = lambda *v: (lambda _: v); e = 1 / FPS; rp = lambda t: red['frames'][min(n - 1, max(0, int(t * FPS)))]
    seg, g0 = (lambda t: (rp(t)[0] - 1.9, 3.7, rp(t)[1] + 8.6)), (lambda t: (rp(t)[0] * .6 + 1.0, .5, rp(t)[1] - 7)); alto, giu = k(-4.4, 12.5, 19.0), k(4.3, 0, 9.0)
    tc = T0[5] + 1.8; occ = k(OCCHIO[0] - .3, 1.36, OCCHIO[1] + .1)
    keys = [(0, seg, g0, 54), (2.4, seg, g0, 54), (ARR, k(-2.2, 8.4, 17.6), k(3.4, 0, 7.2), 52), (T0[2], k(-2.6, 8.6, 17.6), k(3.5, 0, 7.4), 52), (T0[2] + 1.6, alto, giu, 50), (T0[3], alto, giu, 50),
            (T0[3] + 1.2, k(-3.6, 11.5, 16.5), k(4.4, 0, 7.8), 50), (T0[4], k(-3.6, 11.5, 16.5), k(4.4, 0, 7.8), 50), (T0[4] + 1.0, k(-1.4, 8.6, 19.0), k(4.4, 0, 8.4), 52), (T0[5] - e, k(-1.0, 8.2, 18.6), k(4.4, 0, 8.4), 52),
            (T0[5], k(13.5, 9.5, -6.5), k(4.2, .2, 6.0), 54), (tc - e, k(13.0, 8.8, -6.2), k(4.2, .2, 6.2), 54), (tc, occ, k(3.4, .85, 9.0), 54), (q2 + .2, occ, k(3.4, .85, 9.0), 54), (T0[6] - e, occ, k(2.2, .85, 5.0), 56),
            (T0[6], alto, giu, 50), (D, k(-3.8, 11.6, 18.4), giu, 50)]
    return {'road': {'type': 'incrocio', 'rw': 2 * H, 'dare_precedenza': ['est', 'ovest']}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'spente': {'rossa': 0}, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

def ambulanza_coda(cp, tl, n):
    """CdS art. 176 c.3 e quiz ministeriale V: 'In caso di ingorgo su strade extraurbane principali o autostrade, se la corsia di emergenza manca o non e' sufficiente
    alla circolazione dei veicoli di polizia o di soccorso, il conducente del veicolo che occupa la prima corsia di destra deve disporsi il piu' vicino possibile
    alla striscia di sinistra'; V: 'E' vietato sorpassare accodandosi ad un'ambulanza in servizio di emergenza'. Autostrada SENZA corsia di emergenza
    (road.senza_emergenza): coda a passo d'uomo, la colonna di destra si stringe a sinistra e le ambulanze passano a destra. x relative alla rossa.
    Fasi: 0 domanda, 1 pausa, 2 a sinistra, 3 passa l'ambulanza, 4 anche se la corsia non basta, 5 non accodarti (seconda ambulanza + furbo), 6 esame."""
    DX, CE, SX = 3.75, 0.0, -3.75; ZS = 1.875 + .30 + W3 / 2; ZA = 5.60; T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    DIM = {'ambulanza': (5.9, 2.15), 'camion': (14.0, 2.5), None: (L3, W3)}; dim = {}; cars = []
    inte = lambda v: np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / FPS)])
    coda = lambda a, w, f: inte(np.maximum(.35, a + w * np.sin(2 * math.pi * t / 7.5 + f)))
    xr, sc, ss = coda(2.0, .35, 0), coda(1.9, .8, 1.6), coda(2.0, .8, 3.1); tm = T0[2] + .7; CAMB = 3.2
    def fr(x, z, blink=None):
        vx = np.gradient(x) * FPS; vz = np.gradient(z) * FPS
        return [[round(float(min(170, max(-90, x[i] - xr[i]))), 3), round(float(z[i]), 4), round(math.pi / 2 - math.atan2(vz[i], max(vx[i], .3)), 5), 0, 0, blink(t[i]) if blink else 0, round(float(x[i]), 3), 0] for i in range(n)]
    def metti(cid, col, x, z, tipo=None, blink=None):
        c = {'id': cid, 'color': col, 'frames': fr(x, z, blink)}
        if tipo: c['tipo'] = tipo
        cars.append(c); dim[cid] = DIM[tipo]
    dx_ = [(-9.8, GRIGIA), (0.0, ROSSA), (10.4, BLU), (20.6, BIANCA), (31.0, VERDE), (41.5, GRIGIA), (52.0, '#8c2f2a'), (62.5, BIANCA), (73.0, BLU), (-32.5, BIANCA), (-43.0, VERDE), (-53.5, GRIGIA), (-64.0, BLU), (-75.0, BIANCA)]
    for j, (x0, col) in enumerate(dx_):                              # prima corsia di destra: si stringono alla striscia di sinistra, da dietro in avanti
        a = tm + .035 * (x0 + 20) if x0 > -20 else tm + .2; z = np.array([DX + (ZS - DX) * smooth(a, a + CAMB, q) for q in t])
        metti('rossa' if x0 == 0 else f'd{j}', col, xr + x0, z, blink=(lambda q, a=a: -1 if a - .4 < q < a + CAMB - .2 else 0) if x0 == 0 else None)
    L, DA = 150.0, -72.0
    for sig, z, s, el in [('c', CE, sc, [(4.5, GRIGIA), (15, BIANCA), (25.5, '#7a2f8a'), (36, BLU), (49.5, None), (63, GRIGIA), (73.5, BIANCA), (-6.5, VERDE), (-17, BIANCA), (-28, GRIGIA), (-40, BLU), (-51, '#d9761c'), (-62, BIANCA)]),
                          ('s', SX, ss, [(-3, BIANCA), (8, VERDE), (18.5, GRIGIA), (29, BLU), (40, BIANCA), (51.5, '#d9761c'), (63, GRIGIA), (74, BLU), (-14, BLU), (-25, GRIGIA), (-36, BIANCA), (-48, VERDE), (-60, GRIGIA)])]:
        for j, (x0, col) in enumerate(el):
            metti(f'{sig}{j}', col or '#1c5fa8', x0 + s, np.full(n, z), 'camion' if col is None else None); x = (x0 + s - xr - DA) % L + DA
            for i in range(n): cars[-1]['frames'][i][0] = round(float(x[i]), 3)
    # prima ambulanza: in coda dietro di noi (corsia di destra), poi si sposta a destra e passa
    tp = T0[3] + 1.9; ta = tm + CAMB + .3; xa0 = -21.0; v_ = 7.0
    rel = np.array([xa0 + v_ * (max(0, q - ta) - 1.2 * (1 - math.exp(-max(0, q - ta) / 1.2))) for q in t]); z = np.array([DX + (ZA - DX) * smooth(ta, ta + 2.2, q) for q in t]); metti('amb', '#f4f4f0', xr + rel, z, 'ambulanza')
    tq = T0[5] + 1.9; rel2 = 7.0 * (t - tq); metti('amb2', '#f4f4f0', xr + rel2, np.full(n, ZA), 'ambulanza'); metti('furbo', '#e0a91c', xr + rel2 - 10.6, np.full(n, ZA + .1))
    for c, o in ((cars[-2], 0), (cars[-1], 10.6)):                    # fuori scena finche' non arrivano
        for i in range(n):
            if rel2[i] - o < -88: c['frames'][i][0] = -400.0
    ip = int(np.argmin(abs(rel))); print(f'ambulanza: accanto a noi a {t[ip]:.1f} s (fase 3: {T0[3]:.1f}-{T1[3]:.1f}); seconda a {tq:.1f} s')
    assert T0[3] < t[ip] < T1[3] + 1.0
    def pol(c, i, m):
        x, z, yaw = c['frames'][i][:3]; fx, fz = math.sin(yaw), math.cos(yaw); hl, hw = dim[c['id']][0] / 2 + m, dim[c['id']][1] / 2 + m
        return [(x + a * fx + b * fz, z + a * fz - b * fx) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]
    dmin = 9
    for i in range(0, n, 3):
        vis = [c for c in cars if abs(c['frames'][i][0]) < 72]; pp = {c['id']: pol(c, i, .12) for c in vis}
        for a in range(len(vis)):
            for b in range(a + 1, len(vis)):
                if abs(vis[a]['frames'][i][0] - vis[b]['frames'][i][0]) < 11 and P.sat(pp[vis[a]['id']], pp[vis[b]['id']]): raise SystemExit(f"URTO {vis[a]['id']}-{vis[b]['id']} a {t[i]:.2f} s")
        for c in cars:
            zz = [q[1] for q in pol(c, i, 0)]
            if c['id'] in ('amb', 'amb2', 'furbo'): assert max(zz) < 6.95, f"{c['id']} contro il guardrail a {t[i]:.2f}"
            elif c['id'] == 'rossa': assert min(zz) > 1.875, 'rossa oltre la striscia di sinistra'
            if c['id'] == 'rossa' and t[i] > tm + 4: dmin = min(dmin, ZA - 1.075 - max(zz))
    print(f'spazio laterale tra noi e i soccorsi {dmin:.2f} m; veicoli {len(cars)}'); assert dmin > .3
    for j, (col, dz) in enumerate([(VERDE, -3.75), (GRIGIA, 0), (BIANCA, -3.75)]):
        x = np.array([170 - ((float(xr[i]) + 33 * t[i] + j * 95) % 300) for i in range(n)])
        cars.append({'id': f'opp{j}', 'color': col, 'frames': [[round(float(x[i]), 3), -15.4 + dz, -math.pi / 2, 0, 0, 0, round(33 * float(t[i]), 3), 0] for i in range(n)]})
    C_, V_ = CORALLO, '#1e8a46'; qd = lambda i, w: quando(cp, tl, i, w); tcut = qd(0, 'e'); tb = lambda a, b, lab, col: {'type': 'badge', 'car': 'rossa', 'label': lab, 'color': col, 't0': a, 't1': b}
    striscia = lambda a, b: {'type': 'path', 'pts': [[-14, 1.875], [30, 1.875]], 'color': GIALLO, 't0': a, 't1': b, 'w': .3, 'senza_punta': 1}
    largo = lambda a, b, op=.45: {'type': 'path', 'pts': [[-14, 5.5], [40, 5.5]], 'color': '#10d48e', 't0': a, 't1': b, 'w': 2.5, 'senza_punta': 1, 'y': -.012, 'op': op}
    ov = [tb(.4, T0[3], 'TU', ROSSA), _st('SIRENA DIETRO DI TE!', 230, .1, tcut, C_, '#FFF6E8', 60, -3), _st('NIENTE CORSIA DI EMERGENZA', 230, tcut + .1, T0[1], size=46, rot=2),
          _st('SINISTRA', 480, T0[1], T0[2], size=52, rot=-3, x=290), _st('O DESTRA?', 480, T0[1], T0[2], C_, '#FFF6E8', 52, 3, 780), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'path', 'pts': [[3.0, DX - .1], [5.0, DX - .5], [7.0, ZS]], 'color': GIALLO, 't0': T0[1], 't1': T0[2] + .8, 'w': .32}, {'type': 'path', 'pts': [[3.0, DX + .1], [5.0, DX + .8], [7.0, DX + 1.6]], 'color': '#ff3b3b', 't0': T0[1], 't1': T0[2], 'w': .32},
          _st('A SINISTRA', 230, T0[2] + .1, T0[3], V_, '#fff', 72, -3), _st('VICINO ALLA STRISCIA', 365, qd(2, 'vicino') - .1, T0[3], size=48, rot=2), striscia(T0[2] + .6, T0[4] - .1),
          _st('I SOCCORSI PASSANO A DESTRA', 230, T0[3] + .1, T0[4], V_, '#fff', 44, 2), largo(T0[2] + 3.4, T0[4]),
          _st('ANCHE SE LA CORSIA NON BASTA', 230, T0[4] + .1, T0[5], size=44, rot=-2),
          _st('NON SEGUIRLA!', 230, T0[5] + .1, T0[6], C_, '#FFF6E8', 66, 2), {'type': 'badge', 'car': 'furbo', 'label': '✕', 'color': '#c8102e', 't0': tq + .5, 't1': T0[6]}, _st('ACCODARSI È VIETATO', 365, qd(5, 'sorpassare') - .1, T0[6], size=48, rot=-2),
          _st("DOMANDA VERA D'ESAME", 230, T0[6] + .1, D, size=50, rot=-2), tb(T0[6], D, 'TU', ROSSA)]
    k = lambda *v: (lambda _: v); e = 1 / FPS; alto, giu = k(-14.5, 10.5, 3.4), k(5, 0, 2.9)
    keys = [(0, k(10.2, 4.6, 4.2), k(-14, .9, 3.5), 50), (tcut - e, k(9.0, 5.4, 4.6), k(-14, .9, 3.6), 50), (tcut, k(-10.5, 6.0, 4.6), k(8, .3, 3.6), 54), (T0[2], k(-10.5, 7.0, 4.2), k(7, .1, 3.3), 54), (T0[2] + 1.4, alto, giu, 52), (T0[3], alto, giu, 52),
            (T0[4], k(-15.0, 11.5, 3.6), k(6, 0, 3.0), 52), (T0[5] - e, k(-13.0, 8.0, 4.0), k(7, 0, 3.0), 52), (T0[5], k(13.0, 6.6, 1.6), k(-9, .3, 4.6), 52), (T0[6] - e, k(13.0, 7.0, 1.6), k(-6, .3, 4.6), 52), (T0[6], k(-10.0, 5.6, 4.4), k(8, .3, 3.2), 54), (D, k(-9.4, 5.0, 4.4), k(8, .3, 3.2), 54)]
    return {'road': {'type': 'autostrada', 'senza_emergenza': 1}, 'scroll': [round(float(v), 3) for v in xr], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'sfx': [(0.0, 'sirena'), (tp - 1.6, 'sirena')] + [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

# ------------------------------------------------------------------ FORMATI del 3/1/2027 (voci recuperate dagli Shorts 2D mai usciti)
def _cinem(cid, col, n, x, z, tipo=None, blink=None, br=None, dim=(L3, W3), **extra):
    """veicolo su strada lungo X da due curve x(t), z(t): imbardata dalla traiettoria, ruote dalla distanza; ai tagli (salto di x) niente scatti"""
    vx, vz = np.gradient(x) * FPS, np.gradient(z) * FPS; taglio = np.abs(vx) > 40; acc = np.gradient(np.where(taglio, 0, vx)) * FPS
    fr = []; dist = 0.0
    for i in range(n):
        if not taglio[i]: dist += vx[i] / FPS
        yaw = math.pi / 2 - (0 if taglio[i] or abs(vx[i]) < .3 else math.atan2(vz[i], vx[i]))
        b = br(i) if br else (min(1, max(0, -acc[i] / 3)) if not taglio[i] else 0)
        fr.append([round(float(x[i]), 4), round(float(z[i]), 4), round(yaw, 5), 0, round(float(b), 3), blink(i / FPS) if blink else 0, round(dist, 3), 0])
    c = {'id': cid, 'color': col, 'frames': fr, **extra}
    if tipo: c['tipo'] = tipo
    return c, dim

def _urti(cd, n, marg=.3):
    """nessun urto tra veicoli di misure diverse; restituisce la distanza laterale minima quando sono affiancati"""
    def pol(c, d, i, m):
        x, z, yaw = c['frames'][i][:3]; fx, fz = math.sin(yaw), math.cos(yaw); hl, hw = d[0] / 2 + m, d[1] / 2 + m
        return [(x + a * fx + b * fz, z + a * fz - b * fx) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]
    for i in range(0, n, 2):
        for a in range(len(cd)):
            for b in range(a + 1, len(cd)):
                if abs(cd[a][0]['frames'][i][0] - cd[b][0]['frames'][i][0]) < 14 and P.sat(pol(*cd[a], i, marg / 2), pol(*cd[b], i, marg / 2)):
                    raise SystemExit(f"URTO {cd[a][0]['id']}-{cd[b][0]['id']} a {i / FPS:.2f} s")

def divieto_sorpasso_moto(cp, tl, n):
    """Reg. CdS art. 116 (fig. II.48) e quiz ministeriali fig. 56: 'e' consentito il sorpasso dei motocicli' V; 'consente il sorpasso delle biciclette' V;
    'e' vietato sorpassare veicoli a motore diversi dai motocicli e dai ciclomotori' V; striscia continua: 'E' vietato il sorpasso se si deve valicare la striscia
    longitudinale bianca continua' V, ma 'permette la manovra di sorpasso senza superarla' V: per questo la vecchia frase 'non superi nessuno' e' stata tolta.
    Fasi: 0 domanda, 1 pausa, 2 si' (sorpasso della moto), 3 bici si', auto e camion no, 4 linea continua: non si oltrepassa, 5 finale."""
    H = 4.6; LN = 2.3; ZM = 3.45; ZS = .75; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; e = 1 / FPS
    f = lambda i: t - T0[i]; fase = np.searchsorted(np.array(T0), t, side='right') - 1; fase = np.clip(fase, 0, 5)
    A, B, C, E = fase <= 1, fase == 2, fase == 3, fase >= 4; V = 5.5; ts = .9                      # ts: la rossa esce in sorpasso
    lontano = np.full(n, 150.0)
    u = np.maximum(0, f(2) - ts)                                                                    # secondi dall'inizio del sorpasso
    dv = np.where(B, np.interp(u, [0, 1.2, 4.0, 5.6, 20], [0, 4.6, 4.6, .6, .6]), 0); rel = np.cumsum(np.where(B, dv, 0)) / FPS
    xr = np.where(A, -46 + V * t, np.where(B, -42 + V * f(2) + rel, np.where(C, -34 + 4 * f(3), -38 + V * f(4))))
    zr = np.where(B, LN + (ZS - LN) * np.array([smooth(ts, ts + 1.5, q) - smooth(ts + 3.5, ts + 5.0, q) for q in f(2)]), LN)
    xm = np.where(A, -46 + 9.5 + V * t, np.where(B, -42 + 7.5 + V * f(2), np.where(C, lontano, -38 + 9.5 + V * f(4))))
    bl = lambda q: (-1 if ts - .8 < q - T0[2] < ts + 1.4 else 1 if ts + 2.9 < q - T0[2] < ts + 4.9 else 0) if T0[2] <= q < T0[3] else 0
    nb = lambda i: 0
    cd = [_cinem('rossa', ROSSA, n, xr, zr, blink=bl, br=nb), _cinem('moto', '#2456b8', n, xm, np.full(n, ZM), 'moto', br=nb, dim=(2.15, .85)),
          _cinem('bici', '#1e8a46', n, np.where(C, -34 + 8.5 + 4 * f(3), lontano + 10), np.full(n, H - .75), 'bici', br=nb, dim=(1.76, .6)),
          _cinem('bianca', BIANCA, n, np.where(C, -34 + 20 + 4 * f(3), lontano + 20), np.full(n, LN), br=nb),
          _cinem('camion', '#c26a1c', n, np.where(C, -34 + 34 + 4 * f(3), lontano + 40), np.full(n, LN), 'camion', br=nb, dim=(14.0, 2.5)),
          _cinem('opp0', GRIGIA, n, np.where(A, 30 - 8 * t, 170), np.full(n, -LN), br=nb), _cinem('opp1', VERDE, n, np.where(E, 46 - 8 * f(4), 180), np.full(n, -LN), br=nb)]
    for c, _ in cd[5:]:
        for fr_ in c['frames']: fr_[2] = -math.pi / 2; fr_[6] = -fr_[6]
    _urti(cd, n); R, M = cd[0][0]['frames'], cd[1][0]['frames']
    for i in range(n):
        pz = [q[1] for q in poligono(*R[i][:3])]; assert max(pz) < H - .15, 'rossa sul cordolo'
        if not B[i]: assert min(pz) > .1, f'rossa oltre la mezzeria a {t[i]:.2f}'
    lat = min((ZM - .425) - (R[i][1] + W3 / 2) for i in range(n) if B[i] and abs(R[i][0] - M[i][0]) < 3.3); fin = [i for i in range(n) if B[i]][-1]
    print(f'sorpasso moto: spazio laterale {lat:.2f} m, alla fine della fase 2 la rossa e avanti di {R[fin][0] - M[fin][0]:.1f} m, z {R[fin][1]:.2f}'); assert lat > 1.2
    i_r = int((T0[2] + ts + 3.5) * FPS); assert R[i_r][0] - M[i_r][0] > L3 / 2 + 1.1 + 1.5, f'rientra troppo presto ({R[i_r][0] - M[i_r][0]:.1f} m)'
    V_, C_ = '#1e8a46', CORALLO; qd = lambda i, w: quando(cp, tl, i, w); bd = lambda c, l, col, a, b: {'type': 'badge', 'car': c, 'label': l, 'color': col, 't0': a, 't1': b}; ta = qd(3, 'Auto,')
    xb = lambda q: -38 + V * (q - T0[4]); tc = T0[4] + 1.0
    ov = [bd('rossa', 'TU', ROSSA, T0[2] + .1, T0[3]), _st('LA PUOI SUPERARE?', 230, .15, T0[1], size=60, rot=-3), {'type': 'img', 'img': 'ds', 'x': 205, 'y': 480, 'h': 270, 'rot': -4, 't0': .3, 't1': T0[2]},
          _st('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 52, 2, 650), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          _st('SÌ, LA MOTO SÌ', 230, T0[2] + .1, T0[3], V_, '#fff', 66, -3), _st('E I CICLOMOTORI A 2 RUOTE', 380, qd(2, 'ciclomotori') - .1, T0[3], size=44, rot=2),
          _st('BICICLETTE: SÌ', 230, T0[3] + .1, ta - .05, V_, '#fff', 66, 2), bd('bici', '✓', V_, T0[3] + .2, T0[4]),
          _st('AUTO, CAMION E AUTOBUS: NO', 230, ta, T0[4], C_, '#FFF6E8', 46, -2), bd('bianca', '✕', '#c8102e', ta, T0[4]), bd('camion', '✕', '#c8102e', ta + .5, T0[4]),
          _st('LINEA CONTINUA?', 230, T0[4] + .15, T0[5], size=64, rot=-3), _st('NON SI OLTREPASSA MAI', 380, tc + .6, T0[5], C_, '#FFF6E8', 52, 2), _st('NEMMENO PER UNA MOTO', 515, tc + 1.9, T0[5], C_, '#FFF6E8', 48, -2),
          {'type': 'path', 'pts': [[-40, 0], [20, 0]], 'color': '#ff3b3b', 't0': tc + .5, 't1': T0[5], 'w': .34, 'senza_punta': 1}, _st('TU LO SAPEVI?', 230, T0[5] + .1, D, size=64, rot=-2)]
    k = lambda *v: (lambda _: v); rp = lambda q: R[min(n - 1, max(0, int(q * FPS)))][0]; rq = lambda z: (lambda q: rp(q) if q < z - e / 2 else rp(z - e))
    dietro = lambda q: (rp(q) - 7.6, 3.0, .7); g0 = lambda q: (rp(q) + 8, 1.0, 3.2); mx = lambda q: -42 + 7.5 + V * (q - T0[2])
    a2, b2 = rq(T0[1]), rq(T0[2]); c3 = lambda q: -34 + 4 * (q - T0[3]); c4 = lambda q: -38 + V * (q - T0[4])
    keys = [(0, dietro, g0, 54), (T0[1], dietro, g0, 54), (T0[2] - e, lambda q: (b2(q) - 7.0, 4.6, -.6), lambda q: (b2(q) + 7, .6, 2.6), 54),
            (T0[2], lambda q: (mx(q) - 16.5, 12.0, 6.5), lambda q: (mx(q) - .5, 0, 1.6), 54), (T0[3] - e, lambda q: (mx(q) - 12.5, 12.0, 7.0), lambda q: (mx(q) + 5.0, 0, 1.6), 54),
            (T0[3], lambda q: (c3(q) - 5.5, 3.4, -1.4), lambda q: (c3(q) + 9, .7, 3.4), 54), (ta - .2, lambda q: (c3(q) - 4.5, 3.6, -1.6), lambda q: (c3(q) + 9, .7, 3.2), 54), (ta + 1.0, lambda q: (c3(q) + 6, 7.5, -7.0), lambda q: (c3(q) + 24, .8, 2.0), 56), (T0[4] - e, lambda q: (c3(q) + 7, 7.5, -7.0), lambda q: (c3(q) + 25, .8, 2.0), 56),
            (T0[4], lambda q: (c4(q) - 8.5, 6.4, -1.2), lambda q: (c4(q) + 6.5, .2, 1.2), 54), (T0[5], lambda q: (c4(q) - 8.0, 7.2, -1.0), lambda q: (c4(q) + 6.0, .1, 1.2), 54), (D, lambda q: (c4(q) - 7.6, 3.4, .5), lambda q: (c4(q) + 8, .8, 2.8), 54)]
    return {'road': {'type': 'rettilineo', 'half_r': H, 'half_l': H, 'segnali': [{'x': -27, 'img': 'ds', 'd': .9}, {'x': 27, 'img': 'ds', 'd': .9}], 'continua': [[T0[4], D + 1]]}, 'cars': [c for c, _ in cd], 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'ds': 'segnale:divieto_sorpasso'}, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))] + [(tc + .6, 'ding')]}

def semaforo_giallo(cp, tl, n):
    """CdS art. 41 c.10 e quiz ministeriali fig. 154: 'obbliga a fermarsi prima del punto di arresto, purche' lo si possa fare senza creare pericolo' V; 'consentito il
    passaggio ... solo se non ci si puo' arrestare in condizioni di sicurezza' V; 'obbliga chi ha gia' impegnato l'incrocio a liberarlo al piu' presto' V; 'consente in
    ogni caso di proseguire' F; 'ci obbliga ad arrestarci in ogni caso' F. Fisica: 40 km/h; lontano = frenata a circa 3 m/s2, vicino = 9 m (ne servirebbero di piu' solo per reagire).
    Fasi: 0 domanda (giallo, il tempo rallenta), 1 pausa, 2 ti fermi, 3 troppo vicino: passi, 4 trappola d'esame (fermi al rosso), 5 finale (di nuovo giallo, freni)."""
    HALF, ln = 4.0, 2.0; FERMO = HALF + 3.35 + L3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; V0 = 40 / 3.6; qd = lambda i, w: quando(cp, tl, i, w); e = 1 / FPS
    ta0, tf0 = .45, .95; tr = T0[2] + .25; d = np.zeros(n); br = np.zeros(n); t3 = T0[3] + 1.5; tv = qd(3, 'allora') - .15; t5 = T0[5] + .5      # istanti del giallo
    def frena(i0, i1, dist0, t_g, reaz, ritmo):                     # da dist0 al giallo: reazione, poi decelerazione costante fino a fermarsi a 0
        x = dist0 + V0 * 0; tg = 0.0; a = V0 ** 2 / (2 * (dist0 - V0 * reaz))
        for i in range(i0, i1):
            q = (t[i] - t_g) if ritmo is None else ritmo(t[i])
            if q < reaz: d[i] = dist0 - V0 * q
            elif q < reaz + V0 / a: r = q - reaz; d[i] = dist0 - V0 * reaz - V0 * r + a * r * r / 2; br[i] = .8
            else: d[i] = 0; br[i] = .55
        return a
    lento = np.interp(t, [0, tf0, tf0 + .6, tr, tr + .5, D], [1, 1, .03, .03, 1, 1]); tau = np.concatenate([[0], np.cumsum(lento[1:]) / FPS]); g0 = float(np.interp(ta0, t, tau))
    i2, i3, i4, i5 = (int(math.ceil(T0[j] * FPS)) for j in (2, 3, 4, 5)); qr = float(np.interp(tr + .3, t, tau)) - g0
    a1 = frena(0, i3, 33.0, None, qr, lambda q: float(np.interp(q, t, tau)) - g0); stop1 = tr + .3 + V0 / a1
    rit3 = np.interp(t, [0, t3 + .15, t3 + .6, tv, tv + .5, D + 1], [1, 1, .03, .03, 1, 1]); tau3 = np.concatenate([[0], np.cumsum(rit3[1:]) / FPS]); g3 = float(np.interp(t3, t, tau3))
    for i in range(i3, i4): d[i] = 9.0 - V0 * (tau3[i] - g3)        # vicino: non ce la fa, passa e libera l'incrocio
    for i in range(i4, i5): d[i] = 0; br[i] = .55
    a5 = frena(i5, n, 25.0, t5, .45, None); z = FERMO + d
    reale = lambda ta, dur, tt: float(np.interp(np.interp(ta, t, tt) + dur, tt, t))          # secondi veri dopo il giallo -> istante del video
    r1 = reale(ta0, 4.0, tau); r3 = reale(t3, 4.0, tau3); ns = [[0, 'verde'], [ta0, 'giallo'], [r1, 'rosso'], [T0[3], 'verde'], [t3, 'giallo'], [min(r3, T0[4]), 'rosso'], [T0[4], 'rosso'], [T0[5], 'verde'], [t5, 'giallo'], [t5 + 4, 'rosso']]
    eo = [[0, 'rosso'], [T0[4], 'verde'], [T0[5], 'rosso']]
    fr = []; s = 0.0
    for i in range(n):
        if i and abs(z[i] - z[i - 1]) < 1: s += z[i - 1] - z[i]
        fr.append([ln, round(float(z[i]), 4), math.pi, 0, round(float(br[i]), 3), 0, round(s, 3), 0])
    red = {'id': 'rossa', 'color': ROSSA, 'frames': fr}; cars = [red]
    for j, (dv, tc, col) in enumerate([(1, T0[4] + 1.0, BLU), (-1, T0[4] + 2.2, BIANCA), (1, T0[4] + 3.1, '#d9a514'), (-1, T0[4] + 4.6, VERDE)]):
        c = auto_costante(f'tr{j}', col, n, 0, tc, ln * dv, dv, 9.0)
        for i, f_ in enumerate(c['frames']):
            if not T0[4] <= t[i] < T0[5]: f_[0] = 150.0 + 8 * j
        cars.append(c)
    fe = auto_ferma('ferma', GRIGIA, -(FERMO), ln, math.pi / 2, n); cars.append(fe)            # chi aspetta al rosso sulla traversa
    for i in range(n):
        if T0[4] <= t[i] < T0[5]: fe['frames'][i] = [170.0] + fe['frames'][i][1:]
    nessun_urto(cars, n); muso = z - L3 / 2; st = lambda L, q: [b for a, b in L if a <= q][-1]
    assert all('rosso' in (st(ns, q), st(eo, q)) for q in t), 'verde o giallo su tutte e due le strade'
    assert stop1 < T0[3] - .3 and abs(z[i3 - 1] - FERMO) < .01 and min(muso[:i3]) > HALF + 3.1, 'la rossa non si ferma prima della linea'
    k4 = i4 - 1; assert z[k4] + L3 / 2 < -HALF, f'incrocio non liberato ({z[k4]:.1f})'; assert t5 + .45 + V0 / a5 < D - .3
    lib = next(i for i in range(i3, i4) if z[i] + L3 / 2 < -HALF); veri = float(np.interp(t[lib], t, tau3)) - g3; ferma_serve = V0 * 1.0 + V0 ** 2 / (2 * 7.5)
    print(f'giallo: frenata a {a1:.1f} m/s2 (e {a5:.1f}) da 33 m; vicino: 9 m, per fermarsi ne servirebbero almeno {ferma_serve:.0f}; incrocio libero {veri:.1f} s veri dopo il giallo'); assert a1 < 4 and a5 < 4 and ferma_serve > 12 and veri < 4
    V_, C_, G_ = '#1e8a46', CORALLO, '#ffb514'
    ov = [_st('ACCELERI PER PASSARE?', 230, .15, T0[1], size=54, rot=-3), {'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': T0[3] + .1, 't1': T0[5]}, _st('SCRIVI SÌ O NO', 455, T0[1], T0[2], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[1], 't1': T0[2]},
          _st('NO: TI FERMI', 230, T0[2] + .1, T0[3], V_, '#fff', 72, -3), _st('SE PUOI FARLO SENZA PERICOLO', 385, qd(2, 'puoi') - .1, T0[3], size=44, rot=2), {'type': 'path', 'pts': [[.2, HALF + 2.9], [HALF - .2, HALF + 2.9]], 'color': '#10d48e', 't0': qd(2, 'linea') - .2, 't1': T0[3], 'w': .6, 'senza_punta': 1},
          _st('TROPPO VICINO?', 230, T0[3] + .8, tv - .05, size=64, rot=-2), {'type': 'path', 'pts': [[ln + 1.5, HALF + 3.35 + 8.3], [ln + 1.5, HALF + 3.3]], 'color': '#ff3b3b', 't0': t3 + .5, 't1': tv + .2, 'w': .3},
          _st('ALLORA PASSI', 230, tv, qd(3, 'liberi') - .25, V_, '#fff', 68, 2), _st("E LIBERI L'INCROCIO", 230, qd(3, 'liberi') - .2, T0[4], V_, '#fff', 60, -2),
          _st('"COL GIALLO SI PASSA SEMPRE"', 215, T0[4] + .2, T0[5], size=42, rot=-2), _st('FALSO', 320, qd(4, 'sempre.') - .1, T0[5], C_, '#FFF6E8', 56, 3), _st('"TI FERMI IN OGNI CASO"', 440, qd(4, 'Ed'), T0[5], size=42, rot=2), _st('FALSO', 545, qd(4, 'caso.') - .3, T0[5], C_, '#FFF6E8', 56, -3),
          _st('NON È UN VERDE PIÙ LUNGO', 230, T0[5] + .15, qd(5, 'Tu') - .05, G_, INK, 46, -2), _st('TI FERMI O ACCELERI?', 230, qd(5, 'Tu'), D, size=56, rot=2)]
    zp = lambda q: fr[min(n - 1, max(0, int(round(q * FPS))))][1]; k = lambda *v: (lambda _: v)
    seg = lambda q: (.9, 3.0, zp(q) + 7.8); av = lambda q: (2.7, 1.5, zp(q) - 12)
    keys = [(0, seg, av, 54), (tf0 + .2, seg, av, 54), (T0[2] - e, k(-1.6, 3.0, zp(T0[2]) + 8.0), k(5.0, 1.3, zp(T0[2]) - 9), 54), (T0[2] + 1.0, lambda q: (-2.0, 4.2, zp(q) + 8.6), lambda q: (4.8, .9, zp(q) - 7), 54), (T0[3] - e, k(-2.6, 4.6, FERMO + 8.6), k(5.2, .9, FERMO - 7.5), 54),
            (T0[3], k(-3.6, 9.5, 30.0), k(2.4, .3, 12.0), 54), (t3, k(-3.8, 9.2, 29.0), k(2.4, .3, 12.0), 54), (tv, k(-5.6, 9.4, 25.5), k(2.2, .3, 9.0), 54), (T0[4] - e, k(-9.0, 11.0, 18.5), k(1.2, 0, -2.5), 56),
            (T0[4], k(-4.6, 7.4, FERMO + 10.0), k(2.6, .4, 2.5), 56), (T0[5] - e, k(-4.0, 6.8, FERMO + 9.4), k(2.6, .5, 2.5), 56), (T0[5], k(-2.6, 1.9, 17.0), k(4.0, 2.1, 7.0), 50), (D, k(-2.9, 1.9, 16.0), k(3.7, 2.1, 7.0), 50)]
    return {'road': {'type': 'incrocio', 'rw': 2 * HALF, 'semafori': {'ns': ns, 'eo': eo}}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[1] + j, 'tick') for j in range(int(T0[2] - T0[1]))]}

def catene_neve(cp, tl, n):
    """Quiz ministeriali fig. 107: 'prescrive di circolare con catene o pneumatici invernali' V, 'vieta il transito a veicoli sprovvisti' V; 'Chi fa uso di catene da neve non
    omologate e' sanzionabile come se ne fosse sprovvisto' V; 'occorre montare pneumatici invernali su tutte le ruote oppure catene sulle ruote motrici' V.
    Strada di montagna innevata. Fasi: 0 domanda, 1 pausa A/B/C, 2 risposta B (la rossa con le catene passa, la bianca senza resta prima del cartello), 3 vero o falso, 4 pausa, 5 falso."""
    H = 6.4; LN = 2.4; ZP = H - .45 - W3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; e = 1 / FPS; qd = lambda i, w: quando(cp, tl, i, w); XS = 2.0
    tp = T0[2] + .9; v3 = 3.2                                       # 0: arriva piano e si ferma prima del cartello; 2: riparte; 3-5: marcia lenta
    x0 = pchip([-3, 0, T0[1] - .6, tp, tp + 1.5, T0[3], T0[3] + .01], [-29, -20, -6.0, -6.0, -3.9, -3.9 + 3.6 * (T0[3] - tp - 1.5), -3.9 + 3.6 * (T0[3] - tp - 1.5) + .01])(t)
    x = np.where(t < T0[3], x0, -34 + v3 * (t - T0[3])); nb = lambda i: 0
    cd = [_cinem('rossa', ROSSA, n, x, np.full(n, LN), br=lambda i: .6 if T0[1] - 2 < t[i] < tp else 0, catene=1), _cinem('bianca', BIANCA, n, np.where(t < T0[3], -4.5 + 0 * t, 150.0), np.full(n, ZP), br=nb),
          _cinem('opp0', '#35506e', n, np.where(t < T0[2], 34 - 5 * t, np.where(t >= T0[3], 30 - 5 * (t - T0[3]), 170.0)), np.full(n, -LN), br=nb)]
    for f_ in cd[2][0]['frames']: f_[2] = -math.pi / 2; f_[6] = -f_[6]
    lat = (ZP - W3 / 2) - (LN + W3 / 2); print(f'catene: spazio laterale tra rossa e bianca {lat:.2f} m; muso della bianca a {XS + 4.5 - L3 / 2:.1f} m dal cartello'); assert lat > .5; _urti(cd, n)
    assert x[int((T0[3] - .1) * FPS)] - L3 / 2 > XS, 'la rossa non ha superato il cartello'; assert min(q[1] for q in poligono(x[0], LN, math.pi / 2)) > .1
    V_, C_, K_ = '#1e8a46', CORALLO, '#c8102e'; bd = lambda c, l, col, a, b: {'type': 'badge', 'car': c, 'label': l, 'color': col, 't0': a, 't1': b}; B_ = '#FFFDF6'
    ov = [_st('COSA SIGNIFICA?', 210, .15, T0[1], size=64, rot=-3), {'type': 'img', 'img': 'cat', 'x': 540, 'y': 500, 'h': 400, 'rot': -2, 't0': qd(0, 'Una') - .2, 't1': T0[1]}, {'type': 'count', 't0': T0[1], 't1': T0[2]},
          {'type': 'img', 'img': 'cat', 'x': 210, 'y': 270, 'h': 240, 'rot': -3, 't0': T0[1] + .05, 't1': T0[2]}, _st('A · VIETATO USARE LE CATENE', 1120, T0[1] + .1, T0[2], B_, INK, 44, -1), _st('B · SOLO CON CATENE', 1245, T0[1] + .2, T0[2], B_, INK, 44, 1), _st('O GOMME INVERNALI', 1330, T0[1] + .2, T0[2], B_, INK, 44, 1), _st('C · OFFICINA PER LE CATENE', 1455, T0[1] + .3, T0[2], B_, INK, 44, -1),
          _st('B: CATENE O GOMME INVERNALI', 230, T0[2] + .1, qd(2, 'Senza,') - .05, V_, '#fff', 44, -2), _st('SENZA, NON ENTRI', 230, qd(2, 'Senza,'), T0[3], C_, '#FFF6E8', 62, 2), bd('rossa', '✓', V_, T0[2] + .4, T0[3]), bd('bianca', '✕', K_, T0[2] + .4, T0[3]),
          _st("LA TRAPPOLA DELL'ESAME", 215, T0[3] + .1, qd(3, 'Le') - .05, size=52, rot=-2), _st('CATENE NON OMOLOGATE', 215, qd(3, 'Le'), T0[4], size=54, rot=2), _st('SEI IN REGOLA?', 345, qd(3, 'Sei'), T0[4], size=54, rot=-2), {'type': 'count', 't0': T0[4], 't1': T0[5]}, _st('VERO', 480, T0[4] + .05, T0[5], V_, '#fff', 66, -3, 310), _st('FALSO', 480, T0[4] + .15, T0[5], C_, '#FFF6E8', 66, 3, 770),
          _st('FALSO', 215, T0[5] + .05, qd(5, 'E') - .05, C_, '#FFF6E8', 84, -3), _st('COME SE NON LE AVESSI', 365, qd(5, 'rischi') - .1, qd(5, 'E') - .05, size=50, rot=2), _st('SULLE RUOTE MOTRICI', 215, qd(5, 'E'), qd(5, 'Tu') - .05, V_, '#fff', 56, -2), _st('TU LE HAI IN MACCHINA?', 215, qd(5, 'Tu'), D, size=52, rot=2)]
    rx = lambda q: float(x[min(n - 1, max(0, int(round(q * FPS))))]); k = lambda *v: (lambda _: v); tm = qd(5, 'E') - .3
    fianco = lambda q: (rx(q) + 5.4, 1.35, LN - 4.2); ruota = lambda q: (rx(q) + 1.1, .55, LN - .5)
    keys = [(0, lambda q: (rx(q) - 7.8, 2.8, .2), lambda q: (rx(q) + 8, 1.3, 3.4), 54), (1.8, lambda q: (rx(q) - 7.8, 2.8, .2), lambda q: (rx(q) + 8, 1.3, 3.4), 54), (T0[1], k(-11.5, 3.4, -.8), k(1.0, .9, 3.6), 52), (T0[2] - e, k(-11.0, 3.6, -1.0), k(1.0, .9, 3.6), 52),
            (T0[2], k(8.5, 3.4, -4.4), k(-3.2, .8, 3.0), 54), (T0[3] - e, k(10.0, 4.6, -6.0), k(.6, .8, 2.8), 56), (T0[3], lambda q: (rx(q) + 8.2, 2.1, -3.6), lambda q: (rx(q) + .6, .6, LN), 50), (qd(3, 'Le') + .6, fianco, ruota, 46), (T0[5] + 1.0, fianco, ruota, 46),
            (tm - .4, lambda q: (rx(q) + 7.0, 2.6, LN - 6.0), lambda q: (rx(q), .6, LN), 50), (tm + 1.0, lambda q: (rx(q) + 3.9, .8, LN - 3.3), lambda q: (rx(q) + 1.25, .4, LN - .7), 44), (qd(5, 'Tu') - .2, lambda q: (rx(q) + 3.9, .8, LN - 3.3), lambda q: (rx(q) + 1.25, .4, LN - .7), 44), (qd(5, 'Tu') + 1.2, lambda q: (rx(q) + 8.5, 2.9, -4.2), lambda q: (rx(q) - 1, .8, LN), 52), (D, lambda q: (rx(q) + 8.8, 3.1, -4.4), lambda q: (rx(q) - 1, .8, LN), 52)]
    return {'road': {'type': 'rettilineo', 'half_r': H, 'half_l': H, 'neve': 1, 'solco': LN, 'segnali': [{'x': XS, 'img': 'cat', 'd': .95}]}, 'cars': [c for c, _ in cd], 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'img': {'cat': 'segnale:catene'},
            'sfx': [(T0[a] + j, 'tick') for a, b in ((1, 2), (4, 5)) for j in range(int(T0[b] - T0[a]))]}

# ------------------------------------------------------------------ FORMATI del 4/1/2027 (voci di Chris gia' pagate: recupera_voce.py, estrai_voce_lungo.py)
def spina_3d(cp, tl, n):
    """Spina di pesce: T.manovra_spina + T.manovra_uscita_spina (modello a bicicletta, controllo 15 cm da auto e fila opposta). Mondo: z = 5 - y.
    Quiz ministeriali: in retromarcia si da' la precedenza a tutti i veicoli V. L'auto gialla passa al centro della corsia mentre la rossa aspetta.
    Fasi: 0 arrivo, 1 largo + freccia, 2 volante a destra, 3 dritto in fondo, 4 attesa, 5 indietro con il volante a destra, 6 avanti."""
    HR = 5.0; g, st = TT.manovra_spina(); ok, msg = TT.controlla(g, st, .15, bordo_alto=11.4, bordo_basso=.15)
    if not ok: raise SystemExit('SPINA: ' + msg)
    us = TT.manovra_uscita_spina(g, st); ok, msg = TT.controlla(us, st, .15, bordo_alto=11.4, bordo_basso=.15)
    if not ok: raise SystemExit('USCITA SPINA: ' + msg)
    T0 = [s['t0'] for s in tl]; T1 = [s['t1'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS
    arr = [g[1][0]]; fine = (*g[3][-1][0][-1], False)
    fasi = [(arr, 0, T1[1] - .5), (g[2], T0[2] + .1, T1[2] - .2), (g[3], T0[3] + .1, T1[3] - .4), (us[2], T0[5] + .2, T1[5] - .3), (us[3], T0[6] + .1, D + .6)]
    def posa(q):
        prec = None
        for segs, a, b in fasi:
            if q < a: return S.posa_segs(prec, 999, 1) if prec else S.posa_segs(segs, 0, 1)
            if q <= b: return S.posa_segs(segs, q - a, b - a)
            prec = segs
        return S.posa_segs(prec, 999, 1)
    fr, dist, prev = [], 0.0, None
    for i in range(n):
        x, y, th, sz, retro = posa(t[i]); mv = prev is not None and 1e-4 < math.dist(prev, (x, y)) < 1.0
        if mv: dist += (-1 if retro else 1) * math.dist(prev, (x, y))
        prev = (x, y); q = t[i]; fr1 = T0[1] + 2.2 < q < T1[2] - .3                    # freccia a destra per entrare
        fr.append([round(x + P.C_OFF * math.cos(th), 4), round(HR - y - P.C_OFF * math.sin(th), 4), round(math.pi / 2 + th, 5), round(sz, 4),
                   0.0 if mv else .55, 1 if fr1 else 0, round(dist, 3), 1 if T0[4] + .3 < q < T1[5] - .25 else 0])
    rossa = {'id': 'rossa', 'color': ROSSA, 'frames': fr}
    col = [BIANCA, GRIGIA, '#35506e', BIANCA, VERDE, GRIGIA, '#c9c2b2']; cars = [rossa]
    for j, k in enumerate((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)):
        cx, cy = TT.centro45(k); cars.append(auto_ferma(f'p{j}', col[j % 7], round(cx, 4), round(HR - cy, 4), math.pi / 4, n))
    tp = T0[4] + 2.9; gi = auto_costante('gialla', '#e0a91c', n, float(fr[int(T0[4] * FPS)][0]) - 1, tp, HR - 8.25, 1, 6.5)
    for i in range(n):
        if t[i] < T0[3] + .5: gi['frames'][i][0] = -95.0
    cars.append(gi); nessun_urto(cars, n, marg=.28)
    lat = min(abs((HR - 8.25 + W3 / 2) - q[1]) for i in range(int(T0[4] * FPS), int(T0[5] * FPS)) for q in poligono(*fr[i][:3]) if q[1] > HR - 8.25)
    ig = int(T0[5] * FPS); assert gi['frames'][ig][0] - fr[ig][0] > 8, 'la rossa esce prima che la gialla sia passata'
    zmin = min(q[1] for f in fr for q in poligono(*f[:3])); assert zmin > -6.3 and abs(math.degrees(fr[-1][2]) - 90) < 1, 'fuori corsia o storta alla fine'
    print(f'spina: gialla a {lat:.2f} m dalla coda della rossa, bordo corsia a {zmin + 6.5:.2f} m')
    lab = []
    for i in range(int(T0[2] * FPS), n):
        l = 'A DESTRA' if fr[i][3] < -.12 else 'A SINISTRA' if fr[i][3] > .12 else 'DRITTO'
        if not lab or lab[-1][2] != l: lab.append([t[i], D, l]); 
        if len(lab) > 1: lab[-2][1] = lab[-1][0]
    V_, C_ = '#1e8a46', CORALLO; qd = lambda i, w: quando(cp, tl, i, w)
    ov = [_st('SPINA DI PESCE', 230, .15, qd(0, 'entri'), size=66, rot=-3), _st('UN COLPO SOLO', 230, qd(0, 'entri'), T0[1], V_, '#fff', 68, 2), {'type': 'badge', 'car': 'rossa', 'label': 'TU', 'color': ROSSA, 't0': .5, 't1': T0[2]},
          _st('1 · LARGO + FRECCIA', 230, T0[1] + .1, T0[2], size=54, rot=-2), _st('2 · GIRI A DESTRA', 230, T0[2] + .1, T0[3], size=50, rot=2, x=390), _st('3 · RUOTE DRITTE', 230, T0[3] + .1, T0[4], size=50, rot=-2, x=390),
          _st('PER USCIRE: ASPETTA', 230, T0[4] + .1, T0[5], C_, '#FFF6E8', 56, -2), _st('CHI PASSA HA LA PRECEDENZA', 370, qd(4, 'chi'), T0[5], size=46, rot=2),
          _st('INDIETRO PIANO', 230, T0[5] + .1, T0[6], size=54, rot=-2, x=390), _st('E VAI!', 230, T0[6] + .1, D, V_, '#fff', 70, 2, 390),
          {'type': 'badge', 'car': 'gialla', 'label': '1°', 'color': V_, 't0': tp - 1.6, 't1': T0[5]}, {'type': 'badge', 'car': 'rossa', 'label': '2°', 'color': ROSSA, 't0': tp - 1.6, 't1': T0[5]},
          {'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[2] + .1, 't1': T1[3], 'labels': lab}, {'type': 'volante', 'car': 'rossa', 'max': P.DELTA_MAX, 't0': T0[5] + .1, 't1': D, 'labels': lab},
          {'type': 'sticker', 'text': 'R', 'x': 900, 'y': 590, 'rot': 0, 't0': T0[5] + .1, 't1': T1[5] - .1, 'bg': C_, 'fg': '#fff', 'size': 48}]
    R = lambda q: fr[min(n - 1, max(0, int(q * FPS)))]; k = lambda *v: (lambda _: v)
    keys = [(0, lambda q: (R(q)[0] - 7.0, 3.0, -7.6), lambda q: (R(q)[0] + 5, .6, -.6), 54), (T0[1] - .6, lambda q: (R(q)[0] - 7.0, 4.0, -8.0), lambda q: (R(q)[0] + 5, .4, -.6), 54),
            (T0[1] + 2.0, k(-11.0, 14.5, -14.5), k(-3.6, 0, -2.4), 54), (T0[2], k(-8.0, 15.0, -14.5), k(-1.6, 0, -2.0), 54), (T1[3], k(-4.5, 13.0, -12.5), k(.8, 0, -.8), 52),
            (T0[4] + 1.0, k(-8.5, 12.5, -13.0), k(.2, 0, -1.6), 54), (T0[5], k(-7.0, 14.5, -13.5), k(.2, 0, -1.8), 54), (T0[6], k(-7.0, 14.5, -13.5), k(-.4, 0, -2.2), 54), (D, k(-7.0, 11.5, -13.5), k(.8, 0, -2.6), 54)]
    return {'road': {'type': 'pettine', 'spina': 1}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': []}

def uscita_tardi(cp, tl, n):
    """Quiz ministeriali: 'per uscire dalla carreggiata il conducente deve impegnare per tempo la corsia di destra, e quindi immettersi nella corsia di
    decelerazione dal suo inizio' V; '... anche nel tratto successivo al suo inizio' F; frecce per spostarsi nella corsia di decelerazione V (CdS art. 176 c.5-6).
    Quattro scene sulla stessa uscita (corsia che si apre da x -60 a 0, rampa da x1): A la gialla taglia davanti al camion, B la rossa esce bene, C la blu vorrebbe
    entrare a meta' (solo tratteggio, mai percorso), D la rossa entra dall'inizio. Fasi: 0-1 A, 2-3 B, 4-5 C, 6 C poi D dalla parola 'Ci'."""
    DX, CE, SX, DE = 3.75, 0.0, -3.75, 7.5; CONO, X1, K, DR = 60.0, 250.0, .0045, 58; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; e = 1 / FPS
    qd = lambda i, w: quando(cp, tl, i, w); tD = qd(6, 'Ci') - .1; tc = T0[2]; tC = T0[4]
    I = {'A': t < tc, 'B': (t >= tc) & (t < tC), 'C': (t >= tC) & (t < tD), 'D': t >= tD}; ini = {'A': 0.0, 'B': tc, 'C': tC, 'D': tD}
    zr = lambda d: 0.0 if d <= 0 else K * d * d if d < DR else K * DR * DR + 2 * K * DR * (d - DR)
    def corsa(tk, vk, t_a, x_a, ritmo=None):                         # ascissa da velocita' a tratti (m/s); passa in x_a a t_a; ritmo = rallentatore
        v = np.interp(t, tk, vk); w = v * (1 if ritmo is None else ritmo); x = np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 / FPS)]); return x - np.interp(t_a, t, x) + x_a, v
    def zeta(z0, camb, x=None):
        z = np.full(n, float(z0))
        for a, du, z1 in camb: z = np.array([zz + (z1 - zz) * smooth(a, a + du, q) for zz, q in zip(z, t)])
        return z if x is None else z + np.array([zr(q - X1) for q in x])
    V = {}                                                          # V[scena] = [(id, colore, x, z, v, freccia, tipo)]
    # A: la gialla e' al centro, taglia in 2,4 s dentro la corsia di decelerazione quasi finita; il camion frena
    ta = qd(0, 'taglia') - .5; gx, gv = corsa([0, ta + 2.0, ta + 5.5], [30, 30, 15], ta + 2.4, X1 - 6); ig = int((ta + .9) * FPS)
    cx, cv = corsa([0, ta + .5, ta + 2.4, T0[1] + 1.8, T0[2]], [25, 25, 16.5, 16.5, 19], ta + .9, gx[ig] - 17.5); bx, bv = corsa([0, 1], [24.5, 24.5], 0, cx[0] - 46); rx, rv = corsa([0, 1], [33, 33], 0, cx[0] - 44)
    V['A'] = [('gialla', '#e0a91c', gx, zeta(CE, [(ta, 2.4, DE)], gx), gv, lambda q: 1 if ta + .5 < q < ta + 3 else 0, None), ('camion', '#1c5fa8', cx, zeta(DX, []), cv, None, 'camion'),
              ('bianca', BIANCA, bx, zeta(DX, []), bv, None, None), ('grigia', GRIGIA, rx, zeta(SX, []), rv, None, None)]
    # B: la rossa si sposta a destra per tempo, poi entra appena la corsia comincia e frena solo li' dentro
    b1, b2 = qd(2, 'Ti') + .2, qd(2, 'freccia') + 1.0; fB = max(b2 + 3.0, T0[3] + .3); x2, v2 = corsa([tc, fB, tC + .1], [28, 28, 14], b2, -56)
    wx, wv = corsa([0, 1], [28, 28], b2, -56 - 38); gx2, gv2 = corsa([0, 1], [33, 33], b2, -56 - 52); ux, uv = corsa([0, 1], [28.5, 28.5], b2, -56 + 60)
    V['B'] = [('rossa', ROSSA, x2, zeta(CE, [(b1, 2.6, DX), (b2, 2.6, DE)], x2), v2, lambda q: 1 if b1 - .9 < q < b1 + 2.2 or b2 - 1.1 < q < b2 + 2.3 else 0, None),
              ('bianca', BIANCA, wx, zeta(DX, []), wv, None, None), ('grigia', GRIGIA, gx2, zeta(SX, []), gv2, None, None), ('verde', VERDE, ux, zeta(DX, []), uv, None, None)]
    # C: la blu e' gia' a meta' corsia; rallentatore durante la pausa; il taglio a meta' e' solo disegnato
    rit = np.interp(t, [0, T0[5] - .7, T0[5] - .1, D], [1, 1, .05, .05]); x3, v3 = corsa([0, 1], [26, 26], tC, 8, rit); wx3, wv3 = corsa([0, 1], [27, 27], tC, -32, rit)
    V['C'] = [('blu', BLU, x3, zeta(DX, []), v3, None, None), ('bianca', BIANCA, wx3, zeta(SX, []), wv3, None, None)]
    # D: la rossa entra dall'inizio e frena con calma
    d2 = tD + 1.3; x4, v4 = corsa([tD, d2 + 2.7, D + .5], [26, 26, 17], d2, -56); wx4, wv4 = corsa([0, 1], [26, 26], d2, -56 - 40)
    V['D'] = [('rossa', ROSSA, x4, zeta(DX, [(d2, 2.6, DE)], x4), v4, lambda q: 1 if d2 - 1.1 < q < d2 + 2.3 else 0, None), ('bianca', BIANCA, wx4, zeta(DX, []), wv4, None, None)]
    LU = lambda tp: (14.0, 2.5) if tp else (L3, W3)
    bordo = lambda x: 5.625 + 3.75 * min(1, max(0, (x + CONO) / CONO)) + zr(x - X1)         # linea esterna della corsia di decelerazione
    scroll = np.zeros(n); minimi = {}; foco = {'A': cx, 'B': x2, 'C': x3, 'D': x4}; ids = {}
    for s, L in V.items():
        idx = np.where(I[s])[0]; scroll[idx] = foco[s][idx]
        for cid, col, x, z, v, bl, tp in L: ids.setdefault(cid, {'id': cid, 'color': col, 'frames': [[160.0, -3.75, math.pi / 2, 0, 0, 0, 0, 0] for _ in range(n)], **({'tipo': tp} if tp else {})})
        for cid, col, x, z, v, bl, tp in L:
            vx, vz, acc = np.gradient(x), np.gradient(z), np.gradient(v) * FPS
            for i in idx: ids[cid]['frames'][i] = [round(float(min(165, max(-95, x[i] - scroll[i]))), 3), round(float(z[i]), 4), round(math.pi / 2 - math.atan2(vz[i], vx[i]), 5), 0, round(float(min(1, max(0, -acc[i] / 3))), 3) if acc[i] < -.5 else 0, bl(t[i]) if bl else 0, round(float(x[i] + 600), 3), 0]
        for i in idx[::2]:                                           # distanze: nella stessa corsia almeno 6 m, di fianco almeno 60 cm
            for a in range(len(L)):
                for b in range(a + 1, len(L)):
                    (la, wa), (lb, wb) = LU(L[a][6]), LU(L[b][6]); gl = abs(L[a][2][i] - L[b][2][i]) - (la + lb) / 2; gt = abs(L[a][3][i] - L[b][3][i]) - (wa + wb) / 2
                    if gt < .6: minimi[s] = min(minimi.get(s, 1e9), gl); assert gl > 6, f'{s}: {L[a][0]}-{L[b][0]} a {gl:.1f} m ({t[i]:.1f} s)'
            for c in L:
                if c[3][i] > DX + .3 and c[0] != 'camion': assert c[3][i] + W3 / 2 < bordo(c[2][i]) + .05, f"{s}: {c[0]} oltre la linea della corsia di decelerazione a {t[i]:.1f} s (x {c[2][i]:.0f})"
    ir = int((fB + .1) * FPS); assert x2[ir] > 0 and V['B'][0][3][ir] > 7.4, 'la rossa frena prima di essere nella corsia di decelerazione'
    print(f'uscita: distanze minime {({k_: round(v_, 1) for k_, v_ in minimi.items()})} m; la rossa frena da x={x2[ir]:.0f} e a fine scena B e a x={x2[np.where(I["B"])[0][-1]]:.0f} (rampa a {X1:.0f})')
    cars = list(ids.values())
    for j, (col, dz) in enumerate([(VERDE, -3.75), (GRIGIA, 0), (BIANCA, -3.75), (BLU, 0)]):
        x = np.array([165 - ((float(scroll[i]) + 600 + 31 * t[i] + j * 80) % 320) for i in range(n)]); cars.append({'id': f'opp{j}', 'color': col, 'frames': [[round(float(x[i]), 3), -15.4 + dz, -math.pi / 2, 0, 0, 0, round(31 * float(t[i]), 3), 0] for i in range(n)]})
    V_, C_ = '#1e8a46', CORALLO; bd = lambda c, l, col, a, b: {'type': 'badge', 'car': c, 'label': l, 'color': col, 't0': a, 't1': b}; tm = float(x3[int(T0[5] * FPS)])
    mezzo = [[tm + 3 + 21 * q, DX + (DE - DX) * smooth(0, 1, q)] for q in np.linspace(0, 1, 18)]; giu = [[-60 + 66 * q, DX + (DE - DX) * smooth(0, 1, q)] for q in np.linspace(0, 1, 20)] + [[60, DE]]
    ov = [_st('SE NE ACCORGE TARDI', 230, .15, qd(0, 'taglia') - .1, size=56, rot=-3), _st('TAGLIA DAVANTI AL CAMION', 230, qd(0, 'taglia'), T0[1], C_, '#FFF6E8', 50, 2), bd('gialla', '✕', '#c8102e', ta + .6, T0[2]),
          _st('SBAGLIATO', 230, T0[1] + .1, T0[2], C_, '#FFF6E8', 76, -3), bd('rossa', 'TU', ROSSA, T0[2] + .2, T0[3]),
          _st('1 · A DESTRA PER TEMPO', 230, T0[2] + .7, qd(2, 'Poi') - .05, size=50, rot=-2), _st('2 · ENTRI ALL\'INIZIO', 230, qd(2, 'Poi'), T0[3], size=54, rot=2), _st('3 · FRENI QUI DENTRO', 230, T0[3] + .1, qd(3, 'Se') - .05, V_, '#fff', 54, -2),
          _st('PRIMA NO: TI TAMPONANO', 230, qd(3, 'Se'), T0[4], C_, '#FFF6E8', 50, 2), _st('ENTRI ANCHE A METÀ?', 230, T0[4] + .3, T0[5], size=56, rot=-3), _st('VERO O FALSO?', 455, T0[5], T0[6], C_, '#FFF6E8', 56, 2), {'type': 'count', 't0': T0[5], 't1': T0[6]},
          {'type': 'path', 'pts': mezzo, 'terra': 1, 'color': GIALLO, 't0': T0[5] - .6, 't1': T0[6], 'w': .5}, {'type': 'path', 'pts': mezzo, 'terra': 1, 'color': '#ff3b3b', 't0': T0[6], 't1': tD, 'w': .5},
          _st('FALSO', 230, T0[6], tD, C_, '#FFF6E8', 90, -3), _st("DALL'INIZIO", 230, tD + .05, qd(6, 'così') - .05, V_, '#fff', 72, 2), _st('E FRENI CON CALMA', 230, qd(6, 'così'), D, V_, '#fff', 58, -2), {'type': 'path', 'pts': giu, 'terra': 1, 'color': '#10d48e', 't0': tD, 't1': D, 'w': .5, 'op': .6}]
    k = lambda *v: (lambda _: v)
    keys = [(0, k(-16.0, 7.5, -4.5), k(14, .4, 3.0), 54), (ta, k(-16.0, 9.0, -4.0), k(14, .2, 4.0), 54), (T0[1], k(-15.0, 10.5, -3.5), k(12, .0, 5.2), 54), (tc - e, k(-14.0, 9.0, -3.0), k(10, .4, 4.8), 54),
            (tc, k(-13.5, 8.0, -4.0), k(10, 0, 3.2), 54), (b2, k(-14.5, 11.0, -1.0), k(12, 0, 5.4), 54), (T0[3], k(-13.0, 9.0, 3.0), k(9, 0, 7.0), 54), (tC - e, k(-13.0, 8.0, 2.5), k(9, 0, 6.6), 54),
            (tC, k(-12.0, 9.0, -1.0), k(13, 0, 5.4), 54), (T0[5], k(-11.5, 12.0, .0), k(12, 0, 5.6), 54), (tD - e, k(-11.0, 12.0, .0), k(12, 0, 5.6), 54), (tD, k(-13.0, 10.5, .5), k(11, 0, 5.6), 54), (D, k(-13.0, 9.0, 3.0), k(10, 0, 7.0), 54)]
    return {'road': {'type': 'autostrada', 'decel': {'cono': CONO, 'x1': X1, 'k': K}}, 'scroll': [round(float(v), 3) for v in scroll], 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov, 'sfx': [(T0[5] + j, 'tick') for j in range(int(T0[6] - T0[5]))]}

def croce_nera(cp, tl, n):
    """Quiz ministeriali fig. 44: 'preannuncia un incrocio in cui vale la regola generale di dare la precedenza a destra' V; 'procedere a velocita' particolarmente moderata' V;
    'precede il segnale DARE PRECEDENZA' F; 'precede il segnale di STOP' F. Fig. 47 (diritto di precedenza): noi passiamo, ma si rallenta e si controlla.
    Tre scene sullo stesso incrocio (la rossa arriva da sud): A domanda e risposta (la blu da destra passa prima), B trappola (passa la gialla da destra), C con l'altro cartello
    la rossa passa e la blu si ferma al suo DARE PRECEDENZA. Fasi: 0 domanda, 1 pausa, 2 risposta, 3 vero o falso, 4 pausa, 5 falso (B, poi cartelli a confronto e C)."""
    HALF, ln = 4.0, 2.0; FERMO = HALF + 1.4 + L3 / 2; T0 = [s['t0'] for s in tl]; D = n / FPS; t = np.arange(n) / FPS; e = 1 / FPS; qd = lambda i, w: quando(cp, tl, i, w)
    tB, tC = T0[3], qd(5, 'E'); tL = qd(5, 'Lì'); ZS = HALF + 15.0                 # il cartello (in citta' puo' stare vicino all'incrocio)
    f = lambda tk, sk: pchip(tk, sk)(t)
    va = T0[2] + 4.6                                                 # A: la rossa riparte quando la blu ha liberato
    zA = f([-2, 0, 4.9, va, va + 3.6, tB + 1], [FERMO + 48, FERMO + 31, FERMO, FERMO - .001, FERMO - 15, FERMO - 32]); bA = f([-2, 0, 5.2, T0[2] + 1.6, T0[2] + 4.6, tB + 1], [60, FERMO + 27, FERMO + .6, FERMO + .599, -14, -48])
    # B: la rossa resta ferma mentre passa la gialla
    zB = f([tB - 2, tB, T0[4] + .6, D + 1], [FERMO + 30, FERMO + 23, FERMO, FERMO - .001]); gB = f([tB - 2, tB, T0[4] + 1.2, qd(5, 'vale') - 1.3, qd(5, 'vale') + 2.3, D + 1], [60, FERMO + 34, FERMO + .8, FERMO + .799, -20, -60])
    zC = f([tC - 2, tC, tL, tL + 3.0, D + 1], [FERMO + 46, FERMO + 33, FERMO + 11, FERMO - 4, FERMO - 4 - 9 * (D + 1 - tL - 3.0)]); bC = f([tC - 2, tC, tL + .6, D + 1], [70, FERMO + 32, FERMO + .5, FERMO + .499])
    A, B, C = t < tB, (t >= tB) & (t < tC), t >= tC
    z = np.where(A, zA, np.where(B, zB, zC)); bx = np.where(A, bA, np.where(C, bC, 150.0)); gx = np.where(B, gB, 160.0)
    def mk(cid, col, x, zz, yaw, s):
        ds = np.diff(s, prepend=s[0]); ds[np.abs(ds) > 1] = 0; v = -ds * FPS; br = []
        for i in range(n):
            a = (v[min(n - 1, i + 2)] - v[max(0, i - 2)]) * FPS / 4; br.append(.55 if abs(v[i]) < .25 else min(1, max(0, -a / 3)) if abs(a) < 20 else 0)
        dd = np.cumsum(-ds); return {'id': cid, 'color': col, 'frames': [[round(float(x[i]), 4), round(float(zz[i]), 4), yaw, 0, round(float(br[i]), 3), 0, round(float(dd[i]), 3), 0] for i in range(n)]}
    cars = [mk('rossa', ROSSA, np.full(n, ln), z, math.pi, z), mk('blu', BLU, bx, np.full(n, -ln), -math.pi / 2, bx), mk('gialla', '#e0a91c', gx, np.full(n, -ln), -math.pi / 2, gx)]; nessun_urto(cars, n)
    libera = next(i for i in range(int(T0[2] * FPS), n) if bA[i] + L3 / 2 < -.5) / FPS; entra = next(i for i in range(int(va * FPS), n) if zA[i] - L3 / 2 < HALF) / FPS
    assert libera < entra, f'la rossa entra ({entra:.1f}) prima che la blu abbia liberato ({libera:.1f})'; assert all(z[i] - L3 / 2 > HALF + 1.2 for i in range(n) if B[i]), 'B: la rossa deve restare ferma'
    vz = np.abs(np.gradient(z)) * FPS; vz[vz > 40] = 0; print(f'croce nera: blu libera a {libera:.1f} s, rossa entra a {entra:.1f} s; velocita massima {max(vz) * 3.6:.0f} km/h; in C nell incrocio a {vz[int((tL + 2.6) * FPS)] * 3.6:.0f} km/h; C dura {D - tC:.1f} s'); assert max(vz) * 3.6 < 52
    V_, C_ = '#1e8a46', CORALLO; bd = lambda c, l, col, a, b: {'type': 'badge', 'car': c, 'label': l, 'color': col, 't0': a, 't1': b}; im = lambda g, x, y, h, a, b, r=-3: {'type': 'img', 'img': g, 'x': x, 'y': y, 'h': h, 'rot': r, 't0': a, 't1': b}
    opz = [('A · TU', 420, -2), ('B · CHI ARRIVA DA DESTRA', 530, 2), ('C · CHI VA PIÙ VELOCE', 640, -2)]
    ov = [_st('CHI PASSA PER PRIMO?', 230, .15, T0[1], size=56, rot=-3), im('croce', 200, 460, 290, 1.6, T0[1]), bd('rossa', 'TU', ROSSA, 2.6, T0[1]), {'type': 'count', 't0': T0[1], 't1': T0[2]}, *[_st(a, y, T0[1] + .1, T0[2], size=46, rot=r) for a, y, r in opz],
          _st('B · CHI ARRIVA DA DESTRA', 230, T0[2] + .1, tB, V_, '#fff', 50, -2), im('croce', 200, 450, 250, T0[2] + .5, tB), {'type': 'path', 'pts': [[HALF + 1.2, -ln], [-HALF - 4, -ln]], 'color': '#10d48e', 't0': T0[2] + .3, 't1': T0[2] + 4.4, 'w': .5},
          bd('blu', '1°', BLU, T0[2] + .2, va + .3), bd('rossa', '2°', ROSSA, T0[2] + .8, tB), _st('E VAI PIANO', 385, qd(2, 'E'), tB, size=54, rot=3, x=660),
          _st('TRAPPOLA DA ESAME', 230, tB + .1, T0[4], size=58, rot=-2), im('croce', 300, 500, 290, qd(3, 'Questo'), T0[5]), im('dp', 760, 500, 290, qd(3, 'sempre'), T0[5], 3), _st('?', 500, qd(3, 'sempre'), T0[5], C_, '#FFF6E8', 80, 0, 530),
          {'type': 'count', 't0': T0[4], 't1': T0[5]}, _st('VERO O FALSO?', 715, T0[4], T0[5], C_, '#FFF6E8', 54, 2), _st('FALSO', 230, T0[5] + .05, tC, C_, '#FFF6E8', 84, -3), _st('VALE LA DESTRA', 385, qd(5, 'vale'), tC, V_, '#fff', 58, 2),
          bd('gialla', '1°', '#b07f08', qd(5, 'vale') - .4, tC), bd('rossa', '2°', ROSSA, qd(5, 'vale') - .4, tC),
          _st('NON CONFONDERLI', 215, tC + .1, tL, size=56, rot=-2), im('croce', 290, 450, 290, tC + .2, tL), im('dir', 780, 450, 290, qd(5, 'croce') - .1, tL, 3), im('dir', 200, 450, 250, tL, D, 3), _st('QUI PASSI PRIMA TU', 230, tL + .05, qd(5, 'Tu'), V_, '#fff', 56, -2),
          _st('MA RALLENTI', 385, qd(5, 'rallenti') - .1, qd(5, 'Tu'), size=54, rot=3, x=660), _st('TU LO SAPEVI?', 230, qd(5, 'Tu'), D, size=64, rot=2)]
    rz = lambda q: float(z[min(n - 1, max(0, int(round(q * FPS))))]); k = lambda *v: (lambda _: v); seg = lambda q: (.6, 2.9, rz(q) + 7.8); av = lambda q: (3.2, 1.4, rz(q) - 9)
    lim = lambda g, a, b: (lambda q: g(min(max(q, a), b)))
    sA, aA = lim(seg, 0, tB - e), lim(av, 0, tB - e); sB, aB = lim(seg, tB, tC - e), lim(av, tB, tC - e); sC, aC = lim(seg, tC, D), lim(av, tC, D)
    alto = k(-7.5, 15.0, 19.0), k(2.2, 0, 1.0)
    keys = [(0, sA, aA, 54), (3.6, sA, aA, 54), (T0[1], k(-4.5, 8.5, FERMO + 11.5), k(3.4, .3, 1.0), 56), (T0[2], k(-5.5, 10.5, 18.5), k(3.0, 0, .8), 56), (T0[2] + 1.5, *alto, 56), (tB - e, k(-7.0, 14.0, 18.0), k(1.8, 0, .2), 56),
            (tB, sB, aB, 54), (T0[4] - 2.0, sB, aB, 54), (T0[4] + .3, k(-3.4, 6.4, FERMO + 10.0), k(3.6, .3, .8), 56), (T0[5], k(-4.0, 7.6, FERMO + 10.5), k(3.0, .2, .4), 56), (T0[5] + 1.5, *alto, 56), (tC - e, *alto, 56),
            (tC, sC, aC, 54), (tL, sC, aC, 54), (tL + .6, sC, aC, 54), (tL + 2.6, k(-5.5, 13.5, 20.5), k(2.6, 0, .6), 56), (D, k(-5.5, 13.0, 19.0), k(2.4, 0, -.6), 56)]
    return {'road': {'type': 'incrocio', 'rw': 2 * HALF, 'cartelli': [{'img': 'croce', 'z': ZS, 't1': tC}, {'img': 'dir', 'z': ZS, 't0': tC}], 'dare_precedenza': ['est', 'ovest'], 'dare_precedenza_da': tC}, 'cars': cars, 'cam': cam_da_chiavi(keys, n), 'ov': ov,
            'img': {'croce': 'segnale:incrocio_destra', 'dir': 'segnale:intersezione_diritto', 'dp': 'segnale:precedenza'}, 'sfx': [(T0[j] + i, 'tick') for j in (1, 4) for i in range(4)]}

FORMATI = {'spina_3d': spina_3d, 'uscita_tardi': uscita_tardi, 'croce_nera': croce_nera,
           'divieto_sorpasso_moto': divieto_sorpasso_moto, 'semaforo_giallo': semaforo_giallo, 'catene_neve': catene_neve,
           'parcheggio_incrocio': parcheggio_incrocio, 'ambulanza_coda': ambulanza_coda, 'contromano': contromano, 'moto_emergenza': moto_emergenza, 'pettine_storto': pettine_storto,
           'alcol_caffe': alcol_caffe, 'stessa_corsia': stessa_corsia, 'inversione_3d': inversione_3d,
           'vigile_semaforo': vigile_semaforo, 'tempo_guadagnato': tempo_guadagnato, 'uscita_stretta_3d': uscita_stretta_3d,
           'divieto_orari': divieto_orari, 'coda_emergenza': coda_emergenza, 'passo_carrabile': passo_carrabile, 'corsia_accelerazione': corsia_accelerazione,
           'incrocio_triangoli': incrocio_triangoli, 'corsia_centrale': corsia_centrale, 'pettine_ab': pettine_ab,
           'incrocio_ordine': incrocio_ordine, 'sorpasso_destra': sorpasso_destra, 'parcheggio_s_3d': parcheggio_s_3d,
           'fermata_sosta': fermata_sosta, 'clacson_citta': clacson_citta, 'parcheggio_s_errore_3d': parcheggio_s_errore_3d}

# ------------------------------------------------------------------ rendering
def server():
    p = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '--bind', '127.0.0.1'], cwd=ENGINE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0); return p

def cattura(nome, cartella, n, parti=4, solo=None):
    url = f'http://127.0.0.1:8765/guidiamo/short3d.html?aspect=9:16&capture=1&cfg=/guidiamo/cfg/{nome}.json'
    js = os.path.join(QUI, 'stile_3d', 'cattura_parti.mjs')
    os.makedirs(cartella, exist_ok=True)
    if solo:
        subprocess.run(['node', js, url, cartella, '-1', '-1', ','.join(str(t) for t in solo)], check=True); return
    k = math.ceil(n / parti)
    ps = [subprocess.Popen(['node', js, url, cartella, str(a), str(min(n, a + k))]) for a in range(0, n, k)]
    for p in ps:
        if p.wait(): raise SystemExit('cattura fallita')

def main(cp_path, out, senza_voce=False, anteprima=None):
    cp = json.load(open(cp_path)); nome = os.path.splitext(os.path.basename(cp_path))[0]
    tl, con_voce = S.tempi_battute(cp['battute'], senza_voce)
    if not con_voce: print('ATTENZIONE: senza voce (non si pubblica)')
    D = round(tl[-1]['t1'] + 0.3, 2); n = int(D * FPS)
    cfg = FORMATI[cp['formato']](cp, tl, n)
    lines = []
    for b, s in zip(cp['battute'], tl):
        if b.get('voce', '').strip(): lines.append({'s': round(s['t0'], 3), 'd': round(max(.5, s['dur']), 3), 'text': b['voce'], 'key': b.get('chiave', []), 'hold': 0.6})
    cfg.update({'dur': D, 'lines': lines, 'car_scale': SCALE})
    sfx = cfg.pop('sfx')
    for i in cp.get('ding', []): sfx.append((tl[i]['t0'], 'ding'))
    gdir = os.path.join(ENGINE, 'guidiamo'); os.makedirs(os.path.join(gdir, 'cfg'), exist_ok=True)
    shutil.copy(os.path.join(QUI, 'stile_3d', 'short3d.html'), gdir)
    for k, src in list(cfg.get('img', {}).items()):             # segnali: file PNG oppure 'segnale:<tipo>' disegnato da segnali.py
        dst = os.path.join(gdir, 'cfg', f'{nome}_{k}.png')
        if src.startswith('segnale:'):
            import segnali; segnali.segnale(src[8:], 600).save(dst)
        else: shutil.copy(src, dst)
        cfg['img'][k] = f'/guidiamo/cfg/{nome}_{k}.png'
    json.dump(cfg, open(os.path.join(gdir, 'cfg', nome + '.json'), 'w'), separators=(',', ':'))
    lavoro = f'/tmp/s3d_{nome}'; shutil.rmtree(lavoro, ignore_errors=True)
    srv = server()
    try:
        if anteprima:
            cattura(nome, lavoro, n, solo=anteprima); print('anteprima in', lavoro); return
        cattura(nome, lavoro, n)
    finally: srv.terminate()
    wav = lavoro + '.wav'
    S.mix_audio(tl, [(s['wav'], s['dur']) for s in tl], sfx, D, wav)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{lavoro}/f%04d.png', '-i', wav,
                    '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k',
                    '-shortest', '-movflags', '+faststart', out], check=True)
    if con_voce: normalizza(out)
    print(f'{out}: {D:.1f} s, {lufs(out):.1f} LUFS')

if __name__ == '__main__':
    a = sys.argv[1:]; ant = None
    if '--anteprima' in a: ant = [float(x) for x in a[a.index('--anteprima') + 1].split(',')]
    main(a[0], a[1], '--senza-voce' in a, ant)
