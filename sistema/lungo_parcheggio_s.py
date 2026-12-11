"""Guidiamo - minuto di prova per i video lunghi: PARCHEGGIO A S visto dall'alto, stile finto 3D (16:9, 1920x1080, 30 fps).
Uso: python3 lungo_parcheggio_s.py out.mp4 [--senza-voce]
La manovra segue il modello a bicicletta (asse posteriore, raggio di sterzata reale) ed e' controllata contro le collisioni."""
import glob, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SR = 1920, 1080, 30, 44100
PPM = 70.0                                   # pixel per metro
Y_TOP, X_MID = 12.1, 0.0                     # metri visibili: y da Y_TOP in giu', x centrato su X_MID
BLU, GIALLO, BIANCO, SCURO, ROSSO = (11, 95, 176), (255, 198, 41), (255, 255, 255), (24, 27, 32), (228, 52, 62)

# ---------- testi (voce) ----------
TESTI = [
    "Il parcheggio a S mette in difficoltà quasi tutti, all'esame e nella vita di tutti i giorni. Ma se lo guardi dall'alto, diventa semplice. Bastano cinque passaggi.",
    "Uno. Affiancati all'auto parcheggiata davanti allo spazio, a circa un metro di distanza, con i paraurti posteriori allineati. E accendi la freccia a destra.",
    "Due. Inserisci la retromarcia, controlla specchietti e angolo cieco, e indietreggia di mezzo metro. Poi gira il volante tutto a destra, e vai indietro piano finché la tua auto forma un angolo di circa quarantacinque gradi.",
    "Tre. Raddrizza le ruote e continua indietro, finché il tuo angolo anteriore destro ha superato il paraurti posteriore dell'auto davanti.",
    "Quattro. Ora gira il volante tutto a sinistra. Il muso rientra, e l'auto si mette parallela al marciapiede.",
    "Cinque. Raddrizza le ruote e, se serve, avanza un poco per centrarti nello spazio. Fatto: parcheggio a S completato, senza toccare niente.",
]
PASSI = [None,
         ("1", "Affiancati all'auto davanti", "a ~1 metro, paraurti posteriori allineati"),
         ("2", "Indietro di ½ metro, poi tutto a destra", "fino a circa 45°"),
         ("3", "Ruote dritte, continua indietro", "finché l'angolo anteriore supera l'altra auto"),
         ("4", "Volante tutto a sinistra", "l'auto torna parallela al marciapiede"),
         ("5", "Ruote dritte e centrati", "parcheggio completato")]

# ---------- geometria auto (metri) ----------
LUN, LAR, PASSO, SBALZO_P = 4.30, 1.80, 2.60, 0.90
C_OFF = LUN / 2 - SBALZO_P                   # centro auto davanti all'asse posteriore
R, D1 = 4.0, 0.6                             # raggio di sterzata dell'asse posteriore (volante tutto girato)
DELTA_MAX = math.atan(PASSO / R)             # angolo ruote anteriori a fine corsa
Y_PARK, CLEAR_LAT = 1.25, 1.0                # centro auto parcheggiate; distanza laterale in affiancamento
Y_LANE = Y_PARK + LAR + CLEAR_LAT
Y_MEZZERIA = 5.8                             # mezzeria disegnata (gli Shorts la spostano a 6,3: vedi short.ParcheggioSErrore)

def integra(x, y, th, ds, k, n=200):
    pts = []
    for i in range(n + 1):
        s = ds * i / n
        if abs(k) < 1e-9: pts.append((x + s * math.cos(th), y + s * math.sin(th), th))
        else:
            th2 = th + k * s
            pts.append((x + (math.sin(th2) - math.sin(th)) / k, y - (math.cos(th2) - math.cos(th)) / k, th2))
    return pts

def ferma(pt, st0, st1, n=60):
    """volante girato da fermi: stessa posa, sterzo che va da st0 a st1"""
    return [(*pt, st0 + (st1 - st0) * (i / n) ** 1) for i in range(n + 1)]

def costruisci():
    a = math.pi / 4
    d2 = (Y_LANE - Y_PARK - 2 * R * (1 - math.cos(a))) / math.sin(a)
    DM = DELTA_MAX
    m = lambda pts, st: ([(*z, st) for z in pts], 'm')
    tr = {}
    p1 = integra(0.0, Y_LANE, 0.0, -D1, 0)
    q2 = integra(*p1[-1], -a * R, -1 / R)
    tr[2] = [m(p1, 0.0), (ferma(p1[-1], 0, -DM), 'f'), m(q2, -DM)]
    q3 = integra(*q2[-1], -d2, 0)
    tr[3] = [(ferma(q2[-1], -DM, 0), 'f'), m(q3, 0.0)]
    q4 = integra(*q3[-1], -a * R, 1 / R)
    tr[4] = [(ferma(q3[-1], 0, DM), 'f'), m(q4, DM)]
    xA = -SBALZO_P + LUN / 2                    # paraurti posteriori allineati in partenza
    fin = q4[-1]
    B_front = fin[0] + C_OFF - LUN / 2 - 0.40
    xB = B_front - LUN / 2
    avanti5 = (xA - LUN / 2 + B_front) / 2 - (fin[0] + C_OFF)
    q5 = integra(*fin, avanti5, 0)
    tr[5] = [(ferma(fin, DM, 0), 'f'), m(q5, 0.0)]
    tr[1] = [m(integra(-13.0, Y_LANE, 0.0, 13.0, 0), 0.0)]
    return tr, xA, xB, d2, avanti5

def punti(segs): return [q for pts, _ in segs for q in pts]

def angoli(x, y, th, extra=0.0):
    c, s = math.cos(th), math.sin(th)
    cx, cy = x + C_OFF * c, y + C_OFF * s
    hl, hw = LUN / 2 + extra, LAR / 2 + extra
    return [(cx + a * c - b * s, cy + a * s + b * c) for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]

def sat(p1, p2):
    for poly in (p1, p2):
        for i in range(4):
            x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % 4]; nx, ny = y2 - y1, x1 - x2
            a = [nx * px + ny * py for px, py in p1]; b = [nx * px + ny * py for px, py in p2]
            if max(a) < min(b) or max(b) < min(a): return False
    return True

def controlla(tratti, xA, xB):
    A = angoli(xA - C_OFF, Y_PARK, 0.0); B = angoli(xB - C_OFF, Y_PARK, 0.0)
    min_y, urti = 99, []
    for p, segs in tratti.items():
        for (x, y, th, _) in punti(segs):
            for m, nome in ((0.15, 'margine 15 cm'),):
                poly = angoli(x, y, th, m)
                if sat(poly, A) or sat(poly, B): urti.append((p, nome))
            min_y = min(min_y, min(py for _, py in angoli(x, y, th)))
    return urti, min_y

# ---------- disegno ----------
FONT_DIR = '/usr/share/fonts/truetype/google-fonts/ofl/montserrat/'
def font(size, peso=800):
    path = [p for p in sorted(glob.glob(FONT_DIR + 'Montserrat*.ttf')) if 'Italic' not in p][0]
    f = ImageFont.truetype(path, size); f.set_variation_by_axes([peso]); return f
F_BIG, F_MED, F_SM, F_XS = font(110, 900), font(52, 800), font(36, 700), font(28, 600)

def w2s(x, y): return (W / 2 + (x - X_MID) * PPM, (Y_TOP - y) * PPM)

def sfondo():
    rng = np.random.default_rng(7)
    img = np.zeros((H, W, 3), np.float32)
    yy = np.arange(H)[:, None] / PPM
    wy = Y_TOP - yy                            # metri mondo per riga
    asf = np.array([58, 61, 66], np.float32)
    img[:] = asf
    img += rng.normal(0, 7, (H, W, 1)).astype(np.float32)       # grana asfalto
    # marciapiedi
    marc = np.array([196, 190, 178], np.float32)
    for lo, hi in ((-9, 0.0), (9.3, 99)):
        m = ((wy >= lo) & (wy < hi)).repeat(W, 1)
        img[m] = marc + rng.normal(0, 5, (m.sum(), 1))
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    # piastrelle
    for lo, hi in ((-9, 0.0), (9.3, 13)):
        y0, y1 = w2s(0, hi)[1], w2s(0, lo)[1]
        for x in range(0, W, 84): d.line([x, y0, x, y1], fill=(176, 170, 158), width=2)
        y = y0
        while y < y1: d.line([0, y, W, y], fill=(176, 170, 158), width=2); y += 84
    # cordoli con bordo chiaro e ombra (finto 3D)
    for yc, su in ((0.0, True), (9.3, False)):
        ys = w2s(0, yc)[1]
        if su:
            d.rectangle([0, ys, W, ys + 16], fill=(222, 218, 210)); d.rectangle([0, ys - 8, W, ys], fill=(40, 42, 46))
        else:
            d.rectangle([0, ys - 16, W, ys], fill=(222, 218, 210)); d.rectangle([0, ys, W, ys + 8], fill=(40, 42, 46))
    # linee: bordo corsia di sosta (tratteggio bianco sottile), mezzeria tratteggiata
    yb = w2s(0, 2.45)[1]
    d.rectangle([0, yb - 3, W, yb + 3], fill=(225, 225, 220))
    ym = w2s(0, Y_MEZZERIA)[1]
    for x in range(-40, W, 210): d.rectangle([x, ym - 6, x + 125, ym + 6], fill=(240, 240, 235))
    # alberi sul marciapiede in alto (ombra + chioma con sfumatura)
    alberi = Image.new('RGBA', (W, H), (0, 0, 0, 0)); da = ImageDraw.Draw(alberi)
    for x in range(120, W, 420):
        cx, cy = x, w2s(0, 11.3)[1]
        da.ellipse([cx - 95 + 26, cy - 95 + 30, cx + 95 + 26, cy + 95 + 30], fill=(0, 0, 0, 90))
    alberi = alberi.filter(ImageFilter.GaussianBlur(14)); im.paste(alberi, (0, 0), alberi)
    d = ImageDraw.Draw(im)
    for x in range(120, W, 420):
        cx, cy = x, w2s(0, 11.3)[1]
        for r, col in ((95, (46, 112, 58)), (75, (62, 138, 70)), (48, (86, 166, 88)), (22, (120, 192, 110))):
            d.ellipse([cx - r - (95 - r) * 0.3, cy - r - (95 - r) * 0.3, cx + r - (95 - r) * 0.3, cy + r - (95 - r) * 0.3], fill=col)
    return im

def auto_sprite(col, sterzo=0.0, retro=False, freno=False, freccia=False, scala=2):
    """Auto vista dall'alto, muso a destra. Ritorna RGBA (scala 1) + ombra."""
    s = PPM * scala; mx = 40 * scala
    w, h = int(LUN * s + 2 * mx), int(LAR * s + 2 * mx)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    X = lambda m: mx + (m + LUN / 2) * s       # m: metri lungo l'auto dal centro
    Y = lambda m: mx + (m + LAR / 2) * s
    # ruote (posteriori fisse, anteriori sterzanti) che sporgono un filo
    def ruota(cxm, cym, ang):
        rw, rh = 0.66 * s, 0.24 * s
        r = Image.new('RGBA', (int(rw + 4), int(rh + 4)), (0, 0, 0, 0))
        ImageDraw.Draw(r).rounded_rectangle([2, 2, rw + 2, rh + 2], int(rh * 0.3), fill=(20, 20, 22, 255))
        r = r.rotate(math.degrees(ang), expand=True, resample=Image.BICUBIC)
        im.alpha_composite(r, (int(X(cxm) - r.width / 2), int(Y(cym) - r.height / 2)))
    xa_r, xa_f = -LUN / 2 + SBALZO_P, -LUN / 2 + SBALZO_P + PASSO
    for yw in (-LAR / 2 + 0.08, LAR / 2 - 0.08):
        ruota(xa_r, yw, 0.0); ruota(xa_f, yw, sterzo)
    d = ImageDraw.Draw(im)
    c = np.array(col, float)
    scuro, chiaro = tuple((c * 0.62).astype(int)), tuple(np.minimum(255, c * 1.25 + 30).astype(int))
    rr = int(0.38 * s)
    d.rounded_rectangle([X(-LUN / 2), Y(-LAR / 2 + 0.05), X(LUN / 2), Y(LAR / 2 - 0.05)], rr, fill=scuro)
    d.rounded_rectangle([X(-LUN / 2 + 0.05), Y(-LAR / 2 + 0.12), X(LUN / 2 - 0.05), Y(LAR / 2 - 0.12)], rr, fill=col)
    # fascia luce centrale (curvatura del tetto/cofano)
    d.rounded_rectangle([X(-LUN / 2 + 0.3), Y(-0.33), X(LUN / 2 - 0.3), Y(0.33)], int(0.3 * s), fill=chiaro)
    d.rounded_rectangle([X(-LUN / 2 + 0.3), Y(-0.20), X(LUN / 2 - 0.3), Y(0.20)], int(0.2 * s), fill=col)
    # vetri: parabrezza, lunotto, abitacolo
    vetro, vetro2 = (36, 52, 74), (88, 120, 158)
    d.polygon([(X(0.55), Y(-0.72)), (X(1.15), Y(-0.62)), (X(1.15), Y(0.62)), (X(0.55), Y(0.72))], fill=vetro)
    d.polygon([(X(0.62), Y(-0.55)), (X(0.95), Y(-0.48)), (X(0.95), Y(-0.1)), (X(0.62), Y(-0.15))], fill=vetro2)
    d.polygon([(X(-1.55), Y(-0.66)), (X(-1.1), Y(-0.72)), (X(-1.1), Y(0.72)), (X(-1.55), Y(0.66))], fill=vetro)
    d.rounded_rectangle([X(-1.1), Y(-0.70), X(0.55), Y(0.70)], int(0.12 * s), fill=tuple((c * 0.85).astype(int)))
    d.rounded_rectangle([X(-0.95), Y(-0.58), X(0.4), Y(0.58)], int(0.1 * s), fill=chiaro)
    d.rounded_rectangle([X(-0.85), Y(-0.48), X(0.3), Y(0.48)], int(0.1 * s), fill=col)
    for sgn in (-1, 1):  # finestrini laterali
        d.polygon([(X(-1.05), Y(sgn * 0.70)), (X(0.5), Y(sgn * 0.70)), (X(0.4), Y(sgn * 0.80)), (X(-0.95), Y(sgn * 0.80))], fill=vetro)
        # specchietti
        d.rounded_rectangle([X(0.45), Y(sgn * 0.88) - 0.09 * s, X(0.62), Y(sgn * 1.02) + 0.09 * s] if sgn > 0 else
                            [X(0.45), Y(sgn * 1.02) - 0.09 * s, X(0.62), Y(sgn * 0.88) + 0.09 * s], int(0.05 * s), fill=scuro)
        # fari e luci posteriori
        d.rounded_rectangle(sorted_box(X(LUN / 2 - 0.16), Y(sgn * 0.55), X(LUN / 2 - 0.02), Y(sgn * 0.82)), int(0.04 * s), fill=(250, 246, 220))
        luce = (255, 60, 60) if freno else (170, 24, 30)
        d.rounded_rectangle(sorted_box(X(-LUN / 2 + 0.02), Y(sgn * 0.52), X(-LUN / 2 + 0.14), Y(sgn * 0.82)), int(0.04 * s), fill=luce)
        if retro:
            d.rounded_rectangle(sorted_box(X(-LUN / 2 + 0.02), Y(sgn * 0.30), X(-LUN / 2 + 0.12), Y(sgn * 0.46)), int(0.03 * s), fill=(255, 255, 255))
    lati = (-1, 1) if freccia == 'entrambe' else ((-1,) if freccia == 'sx' else (1,))   # True o 'dx': destra; 'sx': sinistra; 'entrambe': quattro frecce
    if freccia:   # destra = +y in coordinate auto quando il muso e' a destra (lato basso dello schermo)
        for xm in (LUN / 2 - 0.1, -LUN / 2 + 0.1):
            for lato in lati: d.ellipse([X(xm) - 0.14 * s, Y(lato * 0.80) - 0.14 * s, X(xm) + 0.14 * s, Y(lato * 0.80) + 0.14 * s], fill=(255, 160, 20))
    im = im.resize((w // scala, h // scala), Image.LANCZOS)
    if freccia or retro:   # alone luminoso
        glow = Image.new('RGBA', im.size, (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
        sc = PPM; mxx = 40; Xs = lambda m: mxx + (m + LUN / 2) * sc; Ys = lambda m: mxx + (m + LAR / 2) * sc
        if freccia:
            for xm in (LUN / 2 - 0.1, -LUN / 2 + 0.1):
                for lato in lati: g.ellipse([Xs(xm) - 24, Ys(lato * 0.8) - 24, Xs(xm) + 24, Ys(lato * 0.8) + 24], fill=(255, 150, 20, 150))
        if retro:
            g.ellipse([Xs(-LUN / 2) - 40, Ys(0) - 70, Xs(-LUN / 2) + 30, Ys(0) + 70], fill=(255, 255, 235, 35))
        glow = glow.filter(ImageFilter.GaussianBlur(10)); im = Image.alpha_composite(glow, im)
    return im

def sorted_box(x0, y0, x1, y1): return [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]

def incolla_auto(base, spr, x, y, th):
    """x,y,th: asse posteriore (metri, rad). Ombra morbida spostata in basso a destra."""
    cx, cy = x + C_OFF * math.cos(th), y + C_OFF * math.sin(th)
    r = spr.rotate(math.degrees(th), expand=True, resample=Image.BICUBIC)
    px, py = w2s(cx, cy)
    a = np.array(r.split()[3]); ombra = Image.fromarray((a * 0.55).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9))
    nero = Image.new('RGBA', r.size, (0, 0, 0, 255)); nero.putalpha(ombra)
    base.alpha_composite(nero, (int(px - r.width / 2 + 10), int(py - r.height / 2 + 13)))
    base.alpha_composite(r, (int(px - r.width / 2), int(py - r.height / 2)))

def ease(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def volante(d, cx, cy, ang, testo):
    d.ellipse([cx - 92, cy - 92, cx + 92, cy + 92], fill=(18, 22, 30, 210))
    d.ellipse([cx - 70, cy - 70, cx + 70, cy + 70], outline=(240, 240, 240), width=14)
    for a in (math.pi / 2, math.pi * 7 / 6, -math.pi / 6):
        aa = a - ang
        d.line([cx, cy, cx + 62 * math.cos(aa), cy - 62 * math.sin(aa)], fill=(240, 240, 240), width=12)
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=GIALLO)
    d.text((cx, cy + 112), testo, font=F_XS, fill=BIANCO, anchor='mt', stroke_width=4, stroke_fill=(0, 0, 0))

def card_passo(d, t, passo):
    n, tit, sub = passo; k = ease(t / 0.45); x0 = 40 - (1 - k) * 700
    tw = max(d.textlength(tit, font=F_MED), d.textlength(sub, font=F_SM)) + 210
    d.rounded_rectangle([x0, 36, x0 + tw, 200], 26, fill=(255, 255, 255, 238))
    d.rounded_rectangle([x0 + 22, 58, x0 + 142, 178], 22, fill=BLU)
    d.text((x0 + 82, 118), n, font=F_BIG, fill=GIALLO, anchor='mm')
    d.text((x0 + 170, 70), tit, font=F_MED, fill=SCURO)
    d.text((x0 + 170, 140), sub, font=F_SM, fill=(70, 78, 92))

def marcia(d, retro):
    d.rounded_rectangle([W - 330, 40, W - 230, 140], 20, fill=(18, 22, 30, 210))
    d.text((W - 280, 90), 'R' if retro else 'D', font=F_MED, fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')

def logo(d):
    d.rounded_rectangle([W - 300, H - 86, W - 40, H - 34], 26, fill=BLU)
    d.text((W - 170, H - 60), 'GUIDIAMO', font=F_SM, fill=BIANCO, anchor='mm')

# ---------- audio ----------
def tono(f, dur, vol=0.3, dec=8.0):
    t = np.arange(int(SR * dur)) / SR; return (np.sin(2 * np.pi * f * t) * np.exp(-t * dec) * vol).astype(np.float32)
def whoosh():
    n = int(SR * 0.45); x = np.random.default_rng(1).normal(0, 1, n).astype(np.float32)
    x = np.convolve(x, np.ones(30) / 30, 'same'); env = np.sin(np.linspace(0, np.pi, n)) ** 2; return x * env * 0.5
def click(): return np.concatenate([tono(2400, 0.012, 0.35, 300), np.zeros(int(SR * 0.01), np.float32)])
def ding(): return tono(1318, 0.6, 0.25, 6) + tono(1975, 0.6, 0.12, 7)

def leggi_wav(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768

# ---------- montaggio ----------
def main(out, senza_voce):
    tratti, xA, xB, d2, avanti5 = costruisci()
    urti, min_y = controlla(tratti, xA, xB)
    print(f'tratto dritto {d2:.2f} m, avanzamento finale {avanti5:.2f} m, punto piu basso {min_y:.2f} m dal cordolo, urti: {urti[:3]}')
    if urti or min_y < 0.15: raise SystemExit('MANOVRA NON VALIDA: collisione o marciapiede')
    global X_MID
    X_MID = (xA + xB) / 2 + 1.2

    if senza_voce: voci = [(None, len(t.split()) / 2.55) for t in TESTI]
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from voce import tts_molti
        voci = tts_molti(TESTI)
    # timeline: ogni clip ha 0.5 s prima e 0.6 s dopo; il movimento occupa la clip (passo 1 un po' prima)
    clip, t = [], 0.6
    for i, (_, dur) in enumerate(voci):
        lun = dur + 1.1 if i else dur + 0.9
        clip.append((t, t + lun, dur)); t += lun
    fine = t + 2.4
    print('durata', round(fine, 1), 's')

    base = sfondo().convert('RGBA')
    colA, colB = (64, 120, 196), (238, 238, 232)
    incolla_auto(base, auto_sprite(colA), xA - C_OFF, Y_PARK, 0.0)
    incolla_auto(base, auto_sprite(colB), xB - C_OFF, Y_PARK, 0.0)
    base_scena = base

    T_F = 1.0                                    # secondi per girare il volante da fermi
    def posa_fase(segs, u, durata):
        """u: secondi dall'inizio del movimento della fase"""
        nf = sum(1 for _, k in segs if k == 'f'); tm = max(0.5, durata - nf * T_F)
        lun = [abs(math.dist(pts[0][:2], pts[-1][:2])) + 0.3 * abs(pts[0][2] - pts[-1][2]) * R for pts, k in segs if k == 'm']
        tot = sum(lun) or 1; i_m = 0; ult = segs[0][0][0]
        for pts, k in segs:
            d = T_F if k == 'f' else tm * lun[i_m] / tot
            if u < d:
                f = u / d if k == 'f' else ease(u / d)
                return pts[int(f * (len(pts) - 1))]
            u -= d; ult = pts[-1]
            if k == 'm': i_m += 1
        return ult
    def stato(tt):
        x, y, th, ster = tratti[1][0][0][0]; retro, pas = False, 0
        for p in range(1, 6):
            t0, t1, dur = clip[p]
            m0, m1 = (t0 + 0.2, t1 - 0.5) if p > 1 else (t0 - 0.2, t1 - 1.5)
            if tt >= t0: pas = p; retro = p in (2, 3, 4)
            if tt >= m0: x, y, th, ster = posa_fase(tratti[p], tt - m0, m1 - m0)
        return x, y, th, ster, retro, pas

    # mix audio
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    for i, (wav, dur) in enumerate(voci):
        if wav: metti(clip[i][0], leggi_wav(wav))
        if i: metti(clip[i][0] - 0.25, whoosh(), 0.5)
    for tt in np.arange(clip[1][0] + 2.5, clip[5][1] - 1.0, 0.75): metti(tt, click(), 0.6)   # freccia
    metti(clip[5][1] - 0.2, ding(), 0.8)
    a = np.clip(a, -1, 1)
    with wave.open('/tmp/ps_mix.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/ps_mix.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', '/tmp/ps_mix_n.wav'], check=True)

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', '/tmp/ps_mix_n.wav', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache, scia = {}, []
    for f in range(int(fine * FPS)):
        tt = f / FPS
        x, y, th, ster, retro, pas = stato(tt)
        frm = base_scena.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        # scia della manovra (puntini del centro auto)
        if pas >= 2:
            cxy = (x + C_OFF * math.cos(th), y + C_OFF * math.sin(th))
            if not scia or math.dist(scia[-1], cxy) > 0.25: scia.append(cxy)
            for sx, sy in scia:
                px, py = w2s(sx, sy); d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(255, 198, 41, 170))
        # aiuti visivi per passo
        if pas == 1 and tt > clip[1][1] - 3.5:
            xr = w2s(xA - LUN / 2, 0)[0]
            for yy in range(int(w2s(0, Y_LANE + 1.3)[1]), int(w2s(0, Y_PARK - 1.1)[1]), 26): d.line([xr, yy, xr, yy + 14], fill=GIALLO, width=5)
            yt, yb = w2s(0, Y_LANE - LAR / 2)[1], w2s(0, Y_PARK + LAR / 2)[1]; xm = w2s(xA + 0.5, 0)[0]
            d.line([xm, yt + 4, xm, yb - 4], fill=BIANCO, width=5)
            d.text((xm + 18, (yt + yb) / 2), '~1 m', font=F_SM, fill=BIANCO, anchor='lm', stroke_width=5, stroke_fill=(0, 0, 0))
        if pas == 2 and tt > clip[2][1] - 2.8:
            px, py = w2s(x, y)
            d.line([px, py, px + 230, py], fill=BIANCO, width=4)
            d.line([px, py, px + 230 * math.cos(th), py - 230 * math.sin(th)], fill=GIALLO, width=6)
            d.arc([px - 150, py - 150, px + 150, py + 150], -math.degrees(th), 0, fill=GIALLO, width=6)
            d.text((px + 175, py - 70), '45°', font=F_MED, fill=GIALLO, anchor='mm', stroke_width=5, stroke_fill=(0, 0, 0))
        if pas == 3:
            fx, fy = angoli(x, y, th)[1]; px, py = w2s(fx, fy)
            k = 0.5 + 0.5 * math.sin(tt * 8); r = 18 + 8 * k
            d.ellipse([px - r, py - r, px + r, py + r], outline=GIALLO, width=6)
            xr = w2s(xA - LUN / 2, 0)[0]
            for yy in range(int(w2s(0, Y_LANE)[1]), int(w2s(0, Y_PARK - 1.1)[1]), 26): d.line([xr, yy, xr, yy + 14], fill=GIALLO, width=5)
        # auto
        blink = pas >= 1 and tt > clip[1][0] + 2.5 and (tt * 1.333) % 1 < 0.5 and pas < 5
        key = (round(math.degrees(ster)), retro, blink, pas == 5 and tt > clip[5][1] - 1.5)
        if key not in cache: cache[key] = auto_sprite(ROSSO, ster, retro, freno=False, freccia=blink)
        incolla_auto(frm, cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        # HUD
        if pas >= 1:
            card_passo(d, tt - clip[pas][0], PASSI[pas])
            if pas in (2, 3, 4, 5):
                vang = ster / DELTA_MAX * math.pi * 1.5
                volante(d, W - 140, 140 if pas else 0, vang,
                        'TUTTO A DESTRA' if ster < -0.2 else 'TUTTO A SINISTRA' if ster > 0.2 else 'DRITTO')
                marcia(d, retro)
        logo(d)
        # intro: titolo
        if tt < clip[0][1]:
            k = ease(tt / 0.5) * (1 - ease((tt - (clip[0][1] - 0.5)) / 0.5))
            ov = Image.new('RGBA', (W, H), (8, 20, 40, int(150 * k))); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            yy = 380 + (1 - k) * 60
            d.rounded_rectangle([W / 2 - 560, yy - 20, W / 2 + 560, yy + 150], 30, fill=(255, 198, 41, int(255 * k)))
            d.text((W / 2, yy + 65), 'PARCHEGGIO A S', font=F_BIG, fill=SCURO + (int(255 * k),), anchor='mm')
            d.text((W / 2, yy + 230), 'in 5 passaggi, visto dall\'alto', font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm')
        # finale
        if tt > clip[5][1] - 1.2:
            k = ease((tt - (clip[5][1] - 1.2)) / 0.5)
            d.rounded_rectangle([W / 2 - 330, 470 - 10 * k, W / 2 + 330, 590 - 10 * k], 60, fill=(29, 154, 78, int(240 * k)))
            d.text((W / 2, 530 - 10 * k), 'PARCHEGGIATO!', font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm')
        ff.stdin.write(frm.convert('RGB').tobytes())
    ff.stdin.close(); ff.wait(); print('ok', out)

if __name__ == '__main__':
    main(sys.argv[1], '--senza-voce' in sys.argv)
