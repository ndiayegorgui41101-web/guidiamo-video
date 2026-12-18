"""Guidiamo - miniature 1280x720 in Python. Uso: python3 miniature.py cartella_uscita
Marchio fisso: blu Guidiamo + giallo, testo scuro su box giallo, logo in alto a sinistra, niente testo in basso a destra (durata)."""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_quiz_cartelli as Q
import segnali as SG

TW, TH = 1280, 720
BLU, BLU_SC, GIALLO, BIANCO, SCURO = (11, 95, 176), (8, 30, 66), (255, 198, 41), (255, 255, 255), (20, 22, 28)
VERDE, ROSSO = (29, 170, 80), (226, 40, 52)
f = P.font

def testo_box(img, xy, testo, size, fg=SCURO, bg=GIALLO, pad=(26, 10), r=18, ang=0, ombra=True, anchor='lt'):
    fnt = f(size, 900); d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), testo, font=fnt); w, h = bb[2] - bb[0] + 2 * pad[0], bb[3] - bb[1] + 2 * pad[1]
    lay = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
    if bg: g.rounded_rectangle([20, 20, 20 + w, 20 + h], r, fill=bg)
    g.text((20 + pad[0] - bb[0], 20 + pad[1] - bb[1]), testo, font=fnt, fill=fg, stroke_width=0 if bg else 8, stroke_fill=SCURO)
    if ang: lay = lay.rotate(ang, expand=True, resample=Image.BICUBIC)
    x, y = xy
    if anchor == 'mt': x -= lay.width / 2
    if ombra:
        sh = Image.new('RGBA', lay.size, (0, 0, 0, 255)); sh.putalpha(lay.split()[3].point(lambda v: int(v * 0.55)))
        sh = sh.filter(ImageFilter.GaussianBlur(8)); img.alpha_composite(sh, (int(x - 20 + 8), int(y - 20 + 10)))
    img.alpha_composite(lay, (int(x - 20), int(y - 20)))
    return w, h

def logo(img):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([28, 26, 248, 78], 26, fill=BLU, outline=BIANCO, width=3)
    d.text((138, 52), 'GUIDIAMO', font=f(30, 900), fill=BIANCO, anchor='mm')

def cornice(img, col=GIALLO, w=10):
    ImageDraw.Draw(img).rectangle([0, 0, TW - 1, TH - 1], outline=col, width=w)

def vignetta(img, forza=110):
    m = Image.new('L', (TW, TH), 0); ImageDraw.Draw(m).ellipse([-250, -200, TW + 250, TH + 200], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(120)); scuro = Image.new('RGBA', (TW, TH), (0, 0, 0, forza))
    scuro.putalpha(Image.eval(m, lambda v: int((255 - v) * forza / 255))); img.alpha_composite(scuro)

# ---------- scena parcheggio a S (stessa geometria del video) ----------
def scena_parcheggio(fase=2, frac=1.0, freccia=True, freccia_da=0.0, prospettiva=False, fantasma=True, numeri=False, zoom=1.7, cx=900, cy=650):
    tratti, xA, xB, d2, av = P.costruisci()
    P.X_MID = (xA + xB) / 2 + 1.2
    base = P.sfondo().convert('RGBA')
    P.incolla_auto(base, P.auto_sprite((64, 120, 196)), xA - P.C_OFF, P.Y_PARK, 0.0)
    P.incolla_auto(base, P.auto_sprite((238, 238, 232)), xB - P.C_OFF, P.Y_PARK, 0.0)
    tutti = [q for p in (2, 3, 4, 5) for q in P.punti(tratti[p])]
    centro = lambda q: P.w2s(q[0] + P.C_OFF * math.cos(q[2]), q[1] + P.C_OFF * math.sin(q[2]))
    if fantasma:   # posto di arrivo: auto trasparente tratteggiata
        fx, fy, fth, _ = tutti[-1]; spr = P.auto_sprite(P.ROSSO)
        a = spr.split()[3].point(lambda v: int(v * 0.33)); spr.putalpha(a)
        cxp, cyp = centro(tutti[-1]); r = spr.rotate(0, expand=True)
        base.alpha_composite(r, (int(cxp - r.width / 2), int(cyp - r.height / 2)))
        d = ImageDraw.Draw(base, 'RGBA'); hw, hh = P.LUN * P.PPM / 2, P.LAR * P.PPM / 2
        for i in range(0, int(2 * hw), 30):
            for yy in (cyp - hh, cyp + hh): d.line([cxp - hw + i, yy, cxp - hw + i + 16, yy], fill=GIALLO, width=6)
        for i in range(0, int(2 * hh), 30):
            for xx in (cxp - hw, cxp + hw): d.line([xx, cyp - hh + i, xx, cyp - hh + i + 16], fill=GIALLO, width=6)
    if freccia:
        da = int(len(tutti) * freccia_da)
        pts = [centro(q) for q in tutti[da:]][:-36]
        (x1, y1), (x2, y2) = pts[-15], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
        S = 3; lay = Image.new('RGBA', (base.width * S, base.height * S), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
        punta = lambda r1, r2: [(S * (x2 + r1 * math.cos(ang)), S * (y2 + r1 * math.sin(ang))),
                                (S * (x2 + r2 * math.cos(ang + 2.1)), S * (y2 + r2 * math.sin(ang + 2.1))),
                                (S * (x2 + r2 * math.cos(ang - 2.1)), S * (y2 + r2 * math.sin(ang - 2.1)))]
        for rad, col, tip in ((21, (25, 25, 28, 255), (80, 62)), (13, (255, 176, 20, 255), (64, 46))):
            for x, y in pts: g.ellipse([S * (x - rad), S * (y - rad), S * (x + rad), S * (y + rad)], fill=col)
            g.polygon(punta(*tip), fill=col)
        lay = lay.resize(base.size, Image.LANCZOS); base.alpha_composite(lay)
    fino = [q for p in range(2, fase) for q in P.punti(tratti[p])] + P.punti(tratti[fase])[:max(1, int(len(P.punti(tratti[fase])) * frac))]
    x, y, th, st = fino[-1]
    P.incolla_auto(base, P.auto_sprite(P.ROSSO, st, retro=True), x, y, th)
    if numeri:
        d = ImageDraw.Draw(base, 'RGBA'); n2, n3, n4 = (len(P.punti(tratti[p])) for p in (2, 3, 4))
        for n, i in enumerate([0, int(n2 * 0.55), n2 - 1, n2 + n3 + int(n4 * 0.35), n2 + n3 + n4 + len(P.punti(tratti[5])) - 1], 1):
            px, py = centro(tutti[i]); px += {1: 62, 2: -22}.get(n, 0)
            d.ellipse([px - 34, py - 34, px + 34, py + 34], fill=BLU, outline=BIANCO, width=5)
            d.text((px, py), str(n), font=f(44, 900), fill=GIALLO, anchor='mm')
    w, h = P.W / zoom, P.H / zoom
    bx = min(max(0, cx - w / 2), P.W - w); by = min(max(0, cy - h / 2), P.H - h)
    img = base.crop((int(bx), int(by), int(bx + w), int(by + h))).resize((TW, TH), Image.LANCZOS)
    if prospettiva:
        return in_prospettiva(img)
    return img

def coeff(src, dst):
    A = []; B = []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; B += [u, v]
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()

def in_prospettiva(img, alto=0.30, cielo=170):
    # scena piu' larga dell'inquadratura, poi il bordo alto si stringe verso l'orizzonte
    big = img
    W2, H2 = big.size
    dst = [(-TW * 0.12, cielo), (TW * 1.12, cielo), (TW * 1.6, TH + 60), (-TW * 0.6, TH + 60)]
    src = [(0, 0), (W2, 0), (W2, H2), (0, H2)]
    warp = big.transform((TW, TH), Image.PERSPECTIVE, coeff(src, dst), Image.BICUBIC)
    out = Image.new('RGBA', (TW, TH)); d = ImageDraw.Draw(out)
    for y in range(cielo + 4):
        k = y / cielo; d.line([0, y, TW, y], fill=(int(110 + 90 * k), int(170 + 60 * k), int(230 + 20 * k)))
    d.polygon([(0, cielo - 40), (180, cielo - 90), (330, cielo - 55), (520, cielo - 110), (700, cielo - 60), (900, cielo - 100), (1100, cielo - 50), (1280, cielo - 85), (1280, cielo + 4), (0, cielo + 4)], fill=(120, 150, 175))
    d.rectangle([0, cielo - 12, TW, cielo + 4], fill=(96, 150, 80))
    out.alpha_composite(warp)
    for x0, y0 in ((90, 40), (930, 60)):
        for dx, r in ((0, 26), (30, 34), (66, 24)): d2 = ImageDraw.Draw(out); d2.ellipse([x0 + dx - r, y0 - r, x0 + dx + r, y0 + r], fill=(255, 255, 255, 235))
    return out

def etichetta(img, testo, size=104, y=34):
    """etichetta rossa con testo bianco, centrata in alto (stile Zed)"""
    testo_box(img, (TW / 2, y), testo, size, fg=BIANCO, bg=ROSSO, r=10, pad=(30, 12), anchor='mt')

def logo_piccolo(img):
    d = ImageDraw.Draw(img); d.rounded_rectangle([22, TH - 64, 200, TH - 22], 21, fill=BLU, outline=BIANCO, width=3)
    d.text((111, TH - 43), 'GUIDIAMO', font=f(24, 900), fill=BIANCO, anchor='mm')

def parcheggio_A():   # dall'alto: auto a 45°, freccia grossa verso il posto
    img = scena_parcheggio(fase=2, frac=0.75, freccia_da=0.12, zoom=1.65, cx=760, cy=640)
    etichetta(img, 'PARCHEGGIO A S'); logo_piccolo(img); return img

def parcheggio_B():   # dall'alto, promessa
    img = scena_parcheggio(fase=2, frac=0.2, freccia_da=0.0, zoom=1.65, cx=800, cy=640)
    etichetta(img, 'TRUCCO FACILE'); logo_piccolo(img); return img

def parcheggio_C():   # dall'alto, domanda-sfida, auto a meta' manovra (passo 4)
    img = scena_parcheggio(fase=4, frac=0.3, freccia=False, zoom=1.65, cx=780, cy=640)
    etichetta(img, 'SAI FARLO?', 116); logo_piccolo(img); return img

# ---------- quiz cartelli ----------
def sfondo_blu():
    img = Image.new('RGBA', (TW, TH), BLU_SC); d = ImageDraw.Draw(img)
    for i in range(-TH, TW, 70): d.line([i, TH, i + TH, 0], fill=(14, 40, 84), width=26)   # righe diagonali discrete
    for y in (16, TH - 30):                                                                 # bordi tipo strada
        for x in range(0, TW, 80): d.rectangle([x, y, x + 46, y + 12], fill=GIALLO)
    return img

def incolla_segnale(img, tipo, cx, cy, d, ang=0, valore=None):
    sp, pad = SG.con_ombra(SG.segnale(tipo, d, valore), (10, 14), 10, 0.55)
    if ang: sp = sp.rotate(ang, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(sp, (int(cx - sp.width / 2 + pad / 2), int(cy - sp.height / 2 + pad / 2)))

def quiz_A():   # stile DMV pulito: titolo grande + numero + anno
    img = sfondo_blu()
    testo_box(img, (60, 110), 'QUIZ PATENTE B', 86)
    d = ImageDraw.Draw(img)
    d.text((64, 260), 'I SEGNALI CHE', font=f(70, 900), fill=BIANCO)
    d.text((64, 345), 'FANNO SBAGLIARE', font=f(70, 900), fill=BIANCO)
    testo_box(img, (60, 480), 'VERO O FALSO? · 2026', 50, fg=BIANCO, bg=ROSSO)
    incolla_segnale(img, 'sosta', 1010, 250, 300, 8)
    incolla_segnale(img, 'fermata', 1110, 520, 230, -6)
    logo(img); return img

def quiz_B():   # confronto: due cartelli quasi uguali
    img = sfondo_blu()
    incolla_segnale(img, 'sosta', 330, 410, 360)
    incolla_segnale(img, 'fermata', 950, 410, 360)
    d = ImageDraw.Draw(img)
    d.text((640, 410), 'VS', font=f(110, 900), fill=GIALLO, anchor='mm', stroke_width=10, stroke_fill=SCURO)
    testo_box(img, (TW / 2, 100), 'PUOI FERMARTI QUI?', 74, anchor='mt')
    testo_box(img, (330, 585), 'SÌ', 64, fg=BIANCO, bg=VERDE, anchor='mt')
    testo_box(img, (950, 585), 'NO', 64, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img

def quiz_C():   # muro di cartelli + domanda
    img = sfondo_blu()
    tipi = ['sosta', 'transito', 'fermata', 'senso'] * 4
    rng = np.random.default_rng(3)
    for i in range(16):
        r, c = divmod(i, 6) if False else divmod(i, 8)
        incolla_segnale(img, tipi[(i * 3) % 4], 90 + c * 157, 170 + r * 330 + (c % 2) * 50, 175, int(rng.integers(-8, 8)))
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 70)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 250), 'LI CONOSCI', 120, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 420), 'DAVVERO?', 120, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img

# ---------- quiz a tema: segnali di precedenza ----------
def precedenza_A():   # titolo-ricerca + 3 cartelli grandi
    img = sfondo_blu()
    testo_box(img, (60, 150), 'VERO', 120, fg=BIANCO, bg=VERDE)
    testo_box(img, (60, 330), 'O FALSO?', 120)
    incolla_segnale(img, 'precedenza', 1040, 200, 290, 6)
    incolla_segnale(img, 'stop', 900, 520, 250, -6)
    incolla_segnale(img, 'diritto_precedenza', 1150, 530, 240, 4)
    logo(img); return img

def precedenza_B():   # confronto: cartelli gemelli del senso unico alternato
    img = sfondo_blu()
    incolla_segnale(img, 'alternato_dare', 330, 400, 360)
    incolla_segnale(img, 'alternato_diritto', 950, 400, 340)
    d = ImageDraw.Draw(img)
    d.text((640, 400), 'VS', font=f(110, 900), fill=GIALLO, anchor='mm', stroke_width=10, stroke_fill=SCURO)
    testo_box(img, (TW / 2, 70), 'CHI PASSA PRIMA?', 80, anchor='mt')
    testo_box(img, (330, 590), 'ASPETTI', 60, fg=BIANCO, bg=ROSSO, anchor='mt')
    testo_box(img, (950, 590), 'PASSI TU', 60, fg=BIANCO, bg=VERDE, anchor='mt')
    logo(img); return img

def precedenza_C():   # muro di cartelli + regola d'esame
    img = sfondo_blu()
    tipi = ['precedenza', 'stop', 'diritto_precedenza', 'incrocio_destra', 'intersezione_diritto', 'alternato_dare', 'alternato_diritto']
    rng = np.random.default_rng(5)
    for i in range(16):
        r, c = divmod(i, 8)
        incolla_segnale(img, tipi[(i * 3) % len(tipi)], 90 + c * 157, 170 + r * 330 + (c % 2) * 50, 165, int(rng.integers(-8, 8)))
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 90)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 230), 'MAX 3 ERRORI', 118, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 410), 'CE LA FAI?', 118, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img

# ---------- limiti di velocita' ----------
def limiti_A():   # i 4 limiti principali in fila + domanda
    img = sfondo_blu()
    for i, v in enumerate((130, 110, 90, 50)):
        incolla_segnale(img, 'limite', 190 + i * 300, 420, 270, (-5, 4, -3, 5)[i], valore=v)
    testo_box(img, (TW / 2, 70), 'LI SAI TUTTI?', 104, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img

def limiti_B():   # neopatentato: 130 barrato -> 100
    img = sfondo_blu()
    incolla_segnale(img, 'limite', 330, 410, 330, valore=130)
    d = ImageDraw.Draw(img, 'RGBA')
    for o in (0,):
        d.line([175, 255, 485, 565], fill=ROSSO + (210,), width=20); d.line([485, 255, 175, 565], fill=ROSSO + (210,), width=20)
    d.text((640, 410), '→', font=f(150, 900), fill=GIALLO, anchor='mm', stroke_width=8, stroke_fill=SCURO)
    incolla_segnale(img, 'limite', 950, 410, 360, valore=100)
    testo_box(img, (TW / 2, 70), 'NEOPATENTATO?', 92, anchor='mt')
    logo(img); return img

def limiti_C():   # pioggia: 130 -> 110
    img = sfondo_blu()
    d = ImageDraw.Draw(img); rng = np.random.default_rng(2)
    for _ in range(140):
        x, y = int(rng.integers(0, TW)), int(rng.integers(0, TH)); d.line([x, y, x - 10, y + 34], fill=(150, 190, 235), width=3)
    incolla_segnale(img, 'limite', 330, 420, 330, valore=130)
    d.text((640, 420), '→', font=f(150, 900), fill=GIALLO, anchor='mm', stroke_width=8, stroke_fill=SCURO)
    incolla_segnale(img, 'limite', 950, 420, 360, valore=110)
    testo_box(img, (TW / 2, 60), 'SE PIOVE', 104, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img


# ---------- tutti i parcheggi (vista dall'alto, stessa geometria del video lungo) ----------
def scena_lotto(segs, statici, tipo=90, frac=0.6, cam=(1.5, 13.0), zoom=1.5, cx=960, cy=560, freccia=True, x_err=None, auto_extra=()):
    import lungo_parcheggi_tutti as T
    P.X_MID, P.Y_TOP = cam
    base = T.sfondo_parcheggio(tipo); T.auto_ferme(base, list(statici) + list(auto_extra))
    tutti = [q for s_ in segs for q in s_[0]]
    centro = lambda q: P.w2s(q[0] + P.C_OFF * math.cos(q[2]), q[1] + P.C_OFF * math.sin(q[2]))
    fino = tutti[:max(1, int(len(tutti) * frac))]
    if freccia:
        pts = [centro(q) for q in tutti][int(len(tutti) * 0.25):][:-20]
        (x1, y1), (x2, y2) = pts[-12], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
        S = 3; lay = Image.new('RGBA', (base.width * S, base.height * S), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
        punta = lambda r1, r2: [(S * (x2 + r1 * math.cos(ang)), S * (y2 + r1 * math.sin(ang))),
                                (S * (x2 + r2 * math.cos(ang + 2.1)), S * (y2 + r2 * math.sin(ang + 2.1))),
                                (S * (x2 + r2 * math.cos(ang - 2.1)), S * (y2 + r2 * math.sin(ang - 2.1)))]
        for rad, col, tip in ((21, (25, 25, 28, 255), (80, 62)), (13, (255, 176, 20, 255), (64, 46))):
            for x, y in pts: g.ellipse([S * (x - rad), S * (y - rad), S * (x + rad), S * (y + rad)], fill=col)
            g.polygon(punta(*tip), fill=col)
        lay = lay.resize(base.size, Image.LANCZOS); base.alpha_composite(lay)
    x, y, th, st = fino[-1]
    P.incolla_auto(base, P.auto_sprite(P.ROSSO, st, retro=True), x, y, th)
    if x_err is not None:
        d = ImageDraw.Draw(base, 'RGBA'); px, py = P.w2s(*x_err); r = 52
        d.ellipse([px - r, py - r, px + r, py + r], fill=(230, 40, 50, 230), outline=BIANCO, width=7); e = 24
        d.line([px - e, py - e, px + e, py + e], fill=BIANCO, width=12); d.line([px - e, py + e, px + e, py - e], fill=BIANCO, width=12)
    w, h = P.W / zoom, P.H / zoom
    bx = min(max(0, cx - w / 2), P.W - w); by = min(max(0, cy - h / 2), P.H - h)
    return base.crop((int(bx), int(by), int(bx + w), int(by + h))).resize((TW, TH), Image.LANCZOS)

def tutti_A():   # pettine in retromarcia a meta' manovra, freccia grossa nel posto
    import lungo_parcheggi_tutti as T
    g, st = T.manovra_pettine_retro(); segs = [s_ for p in sorted(g) for s_ in g[p]]
    img = scena_lotto(segs, st, frac=0.62, cam=(1.5, 15.2), zoom=1.22, cx=1010, cy=470)
    etichetta(img, 'TUTTI I PARCHEGGI', 100); logo_piccolo(img); return img

def tutti_B():   # parcheggio a S dall'alto, con i tre nomi
    img = scena_parcheggio(fase=2, frac=0.75, freccia_da=0.12, zoom=1.65, cx=760, cy=640)
    etichetta(img, 'S · PETTINE · SPINA', 92); logo_piccolo(img); return img

def tutti_C():   # entrato storto nel pettine: X rossa vicino alla linea
    import lungo_parcheggi_tutti as T
    g, st = T.manovra_pettine_retro(); gc = T.manovra_correzione(st)
    segs = gc[1]
    x, y, th, _ = segs[-1][0][-1]
    img = scena_lotto(segs, st, frac=1.0, cam=(1.0, 15.2), zoom=1.22, cx=1010, cy=470, freccia=True, x_err=None)
    etichetta(img, 'ENTRI STORTO?', 104); logo_piccolo(img); return img

# ---------- quiz fermata e sosta ----------
def sosta_A():   # domanda diretta: puoi fermarti? SI / NO (esperimento 01/12)
    return quiz_B()

def sosta_B():   # titolo-ricerca + 3 cartelli
    img = sfondo_blu()
    testo_box(img, (60, 120), 'QUIZ PATENTE', 92)
    testo_box(img, (60, 300), 'SOSTA O', 104, fg=BIANCO, bg=None)
    testo_box(img, (60, 430), 'FERMATA?', 104, fg=BIANCO, bg=ROSSO)
    incolla_segnale(img, 'fermata', 1010, 230, 280, 6)
    incolla_segnale(img, 'sosta', 880, 530, 240, -6)
    incolla_segnale(img, 'parcheggio', 1150, 540, 220, 4)
    logo(img); return img

def sosta_C():   # muro di cartelli + regola d'esame
    img = sfondo_blu()
    tipi = ['sosta', 'fermata', 'parcheggio']
    rng = np.random.default_rng(9)
    for i in range(16):
        r, c = divmod(i, 8)
        incolla_segnale(img, tipi[(i * 2 + r) % 3], 90 + c * 157, 170 + r * 330 + (c % 2) * 50, 165, int(rng.integers(-8, 8)))
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 90)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 230), 'MAX 3 ERRORI', 118, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 410), 'CE LA FAI?', 118, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img


# ---------- quiz distanza di sicurezza (5/12) ----------
def _auto_lato(img, col, cx, cy, scala=1.0):
    ppm, P.PPM = P.PPM, 70.0; sp = P.auto_sprite(col); P.PPM = ppm
    sp = sp.resize((int(sp.width * scala), int(sp.height * scala)), Image.LANCZOS)
    a = np.array(sp.split()[3]); om = Image.fromarray((a * 0.55).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9))
    nero = Image.new('RGBA', sp.size, (0, 0, 0, 255)); nero.putalpha(om)
    img.alpha_composite(nero, (int(cx - sp.width / 2 + 10), int(cy - sp.height / 2 + 14))); img.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
    return sp.width

def _strada(img, y0, y1):
    d = ImageDraw.Draw(img); d.rectangle([0, y0, TW, y1], fill=(62, 65, 70))
    d.rectangle([0, y0 + 10, TW, y0 + 18], fill=(235, 235, 230)); d.rectangle([0, y1 - 18, TW, y1 - 10], fill=(235, 235, 230))

def _freccia_h(img, x0, x1, y, col=GIALLO, sp=22):
    d = ImageDraw.Draw(img); d.line([x0 + 40, y, x1 - 40, y], fill=SCURO, width=sp + 12); d.line([x0 + 40, y, x1 - 40, y], fill=col, width=sp)
    for xa, s in ((x0, 1), (x1, -1)):
        d.polygon([(xa - 6 * s, y), (xa + 66 * s, y - 46), (xa + 66 * s, y + 46)], fill=SCURO)
        d.polygon([(xa, y), (xa + 58 * s, y - 38), (xa + 58 * s, y + 38)], fill=col)

def distanza_A():   # due auto dall'alto + "? METRI" + velocita'
    img = sfondo_blu(); _strada(img, 330, 600)
    _auto_lato(img, P.ROSSO, 250, 465, 1.25); _auto_lato(img, (238, 238, 232), 1060, 465, 1.25)
    _freccia_h(img, 440, 870, 465)
    testo_box(img, (655, 380), '? METRI', 76, anchor='mt', fg=SCURO, bg=GIALLO)
    testo_box(img, (TW / 2, 60), 'QUIZ PATENTE B', 104, fg=BIANCO, bg=ROSSO, anchor='mt')
    testo_box(img, (110, 225), '50 km/h', 60, fg=SCURO, bg=BIANCO)
    logo_piccolo(img); return img

def distanza_B():   # troppo vicino: auto attaccate + X rossa
    img = sfondo_blu(); _strada(img, 330, 600)
    _auto_lato(img, P.ROSSO, 470, 465, 1.25); _auto_lato(img, (238, 238, 232), 860, 465, 1.25)
    d = ImageDraw.Draw(img, 'RGBA'); cx, cy = 668, 465
    for w, c in ((34, SCURO), (22, ROSSO)):
        d.line([cx - 70, cy - 70, cx + 70, cy + 70], fill=c, width=w); d.line([cx - 70, cy + 70, cx + 70, cy - 70], fill=c, width=w)
    testo_box(img, (TW / 2, 60), 'TROPPO VICINO?', 104, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo_piccolo(img); return img

def distanza_C():   # sfida d'esame
    img = sfondo_blu(); _strada(img, 400, 650)
    _auto_lato(img, P.ROSSO, 300, 525, 1.1); _auto_lato(img, (238, 238, 232), 980, 525, 1.1); _freccia_h(img, 470, 810, 525)
    testo_box(img, (TW / 2, 60), 'MAX 3 ERRORI', 110, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 220), 'CE LA FAI?', 96, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo_piccolo(img); return img

# ---------- rotatoria dall'alto (5/12): stessa grafica e geometria del video ----------
def _rot_scena(variante, auto, cx=-4.0, cy=-4.0, zoom=1.45):
    import lungo_rotatoria as R
    global _RSD
    if '_RSD' not in globals(): _RSD = R.costruisci_maschera()[1]
    base = R.sfondo(_RSD, variante)
    cache = {}
    for col, ref_da, ref_a, s, fr in auto:
        A = R.Auto('x', col, R.riferimento(ref_da, ref_a)[0])
        cxs = A.traj[:, 0] + R.C_OFF * np.cos(A.traj[:, 2]); cys = A.traj[:, 1] + R.C_OFF * np.sin(A.traj[:, 2])
        i = int(np.argmin(np.hypot(cxs - s[0], cys - s[1]))); x, y, th, de, _ = A.traj[i]     # s = punto (m) dove sta il centro dell'auto
        R.incolla(base, R.sprite(col, de, fr, cache), x, y, th)
    px, py = R.w2s(cx, cy); w, h = 1280 / zoom, 720 / zoom
    return base.crop((int(px - w / 2), int(py - h / 2), int(px + w / 2), int(py + h / 2))).resize((TW, TH), Image.LANCZOS), R, (px - w / 2, py - h / 2, zoom)

def _rot_freccia(img, R, cam, punti, col=GIALLO, sp=34):
    ox, oy, z = cam; pts = [((R.w2s(x, y)[0] - ox) * z, (R.w2s(x, y)[1] - oy) * z) for x, y in punti]
    d = ImageDraw.Draw(img)
    for w, c in ((sp + 16, SCURO), (sp, col)): d.line(pts[:-1], fill=c, width=w, joint='curve')
    (x1, y1), (x2, y2) = pts[-3], pts[-1]; a = math.atan2(y2 - y1, x2 - x1); L = 80
    for k, c in ((1.2, SCURO), (1.0, col)):
        d.polygon([(x2 + math.cos(a) * 14 * k, y2 + math.sin(a) * 14 * k), (x2 - math.cos(a) * L * k + math.sin(a) * 52 * k, y2 - math.sin(a) * L * k - math.cos(a) * 52 * k),
                   (x2 - math.cos(a) * L * k - math.sin(a) * 52 * k, y2 - math.sin(a) * L * k + math.cos(a) * 52 * k)], fill=c)

def rotatoria_A():   # chi passa? rossa ferma al dare precedenza, blu nell'anello, freccia della rossa
    img, R, cam = _rot_scena('precedenza', [(P.ROSSO, 'O', 'E', (-17.6, -2.4), False), ((64, 120, 196), 'N', 'S', (11.25 * math.cos(math.radians(163)), 11.25 * math.sin(math.radians(163))), False)], cx=-6.0, cy=-1.5, zoom=1.25)
    ang = np.radians(np.linspace(205, 290, 30)); _rot_freccia(img, R, cam, [(-14.8, -2.6), (-12.5, -3.6)] + [(11.25 * math.cos(a), 11.25 * math.sin(a)) for a in ang])
    etichetta(img, 'CHI PASSA?', 104, y=40); logo_piccolo(img); return img

def rotatoria_B():   # senza dare precedenza: la blu si ferma, la rossa entra
    img, R, cam = _rot_scena('destra', [(P.ROSSO, 'O', 'E', (11.25 * math.cos(math.radians(212)), 11.25 * math.sin(math.radians(212))), False), ((64, 120, 196), 'N', 'S', (11.25 * math.cos(math.radians(152)), 11.25 * math.sin(math.radians(152))), False)], cx=-6.0, cy=-1.5, zoom=1.25)
    ang = np.radians(np.linspace(236, 300, 30)); _rot_freccia(img, R, cam, [(11.25 * math.cos(a), 11.25 * math.sin(a)) for a in ang])
    etichetta(img, 'NON SEMPRE!', 104, y=40); logo_piccolo(img); return img

def rotatoria_C():   # uscita con la freccia
    img, R, cam = _rot_scena('precedenza', [(P.ROSSO, 'O', 'S', (11.25 * math.cos(math.radians(218)), 11.25 * math.sin(math.radians(218))), 'dx')], cx=-3.0, cy=-5.0, zoom=1.3)
    ang = np.radians(np.linspace(234, 244, 6)); _rot_freccia(img, R, cam, [(11.25 * math.cos(a), 11.25 * math.sin(a)) for a in ang] + [(-4.3, -12.6), (-3.0, -15.0), (-2.4, -18.0), (-2.4, -21.0)])
    etichetta(img, 'QUALE FRECCIA?', 104, y=40); logo_piccolo(img); return img

# ---------- uscire da un parcheggio stretto (stessa geometria di lungo_uscita_stretto.py) ----------
def _freccia_percorso(base, pts):
    """freccia grossa gialla con bordo scuro lungo una lista di punti schermo"""
    (x1, y1), (x2, y2) = pts[-12], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
    S = 3; lay = Image.new('RGBA', (base.width * S, base.height * S), (0, 0, 0, 0)); g = ImageDraw.Draw(lay)
    punta = lambda r1, r2: [(S * (x2 + r1 * math.cos(ang)), S * (y2 + r1 * math.sin(ang))),
                            (S * (x2 + r2 * math.cos(ang + 2.1)), S * (y2 + r2 * math.sin(ang + 2.1))),
                            (S * (x2 + r2 * math.cos(ang - 2.1)), S * (y2 + r2 * math.sin(ang - 2.1)))]
    for rad, col, tip in ((21, (25, 25, 28, 255), (80, 62)), (13, (255, 176, 20, 255), (64, 46))):
        for x, y in pts: g.ellipse([S * (x - rad), S * (y - rad), S * (x + rad), S * (y + rad)], fill=col)
        g.polygon(punta(*tip), fill=col)
    base.alpha_composite(lay.resize(base.size, Image.LANCZOS))

def _ritaglia(base, zoom, cx, cy):
    w, h = P.W / zoom, P.H / zoom
    bx = min(max(0, cx - w / 2), P.W - w); by = min(max(0, cy - h / 2), P.H - h)
    return base.crop((int(bx), int(by), int(bx + w), int(by + h))).resize((TW, TH), Image.LANCZOS)

def _scena_s_stretto(passo_auto, freccia=True, zoom=2.0, cx=1000, cy=700, x_err=None):
    import manovre_uscita as U, lungo_parcheggi_tutti as T
    mo, stat = U.uscita_s_stretta(0.7); g = U.segs_s(mo)
    P.X_MID, P.Y_TOP = 1.8, 12.1
    base = P.sfondo().convert('RGBA')
    for x, y, th, col in stat: P.incolla_auto(base, P.auto_sprite(col), *T.centro2asse(x, y, th))
    centro = lambda q: P.w2s(q[0] + P.C_OFF * math.cos(q[2]), q[1] + P.C_OFF * math.sin(q[2]))
    if freccia:
        pts = [centro(q) for p in (4, 5) for s_ in g[p] for q in s_[0]]
        _freccia_percorso(base, pts[10:-25])
    x, y, th, st = g[passo_auto][0][0][0]
    P.incolla_auto(base, P.auto_sprite(P.ROSSO, st, freccia='sx'), x, y, th)
    return _ritaglia(base, zoom, cx, cy)

def uscita_A():   # S stretto, auto gia' girata, freccia di uscita: domanda dello spettatore (esperimento 08/12)
    img = _scena_s_stretto(4, zoom=1.75, cx=1000, cy=560)
    etichetta(img, 'COME ESCO?', 112, y=40); logo_piccolo(img); return img

def uscita_B():   # stessa scena, promessa con il numero vero di mosse
    img = _scena_s_stretto(4, zoom=1.75, cx=1000, cy=560)
    etichetta(img, 'IN 3 MOSSE', 112, y=40); logo_piccolo(img); return img

def uscita_C():   # pettine: uscire in retromarcia, freccia del percorso
    import manovre_uscita as U, lungo_parcheggi_tutti as T
    g, st, _ = U.uscita_pettine_retro(0.12)
    P.X_MID, P.Y_TOP = 1.5, 13.0
    base = T.sfondo_parcheggio(90); T.auto_ferme(base, st)
    centro = lambda q: P.w2s(q[0] + P.C_OFF * math.cos(q[2]), q[1] + P.C_OFF * math.sin(q[2]))
    pts = [centro(q) for p in (2, 3, 4) for s_ in g[p] for q in s_[0]]
    _freccia_percorso(base, pts[5:-15])
    x, y, th, s0 = g[1][0][0][0]
    P.incolla_auto(base, P.auto_sprite(P.ROSSO, 0.0, retro=True), x, y, th)
    img = _ritaglia(base, 1.3, 1000, 440)
    etichetta(img, 'ESCI IN RETRO', 104, y=40); logo_piccolo(img); return img

# ---------- quiz sorpasso (10/12) ----------
def _strada_sorpasso(img, y0, y1, continua=False):
    d = ImageDraw.Draw(img); _strada(img, y0, y1); ym = (y0 + y1) / 2
    if continua: d.rectangle([0, ym - 6, TW, ym + 6], fill=(240, 240, 235))
    else:
        for x in range(10, TW, 120): d.rectangle([x, ym - 6, x + 70, ym + 6], fill=(240, 240, 235))
    return (y0 + ym) / 2, (ym + y1) / 2

def sorpasso_A():   # la domanda dell'hook: con il divieto puoi superare la moto? SI / NO (esperimento 10/12)
    img = sfondo_blu()
    incolla_segnale(img, 'divieto_sorpasso', 1010, 340, 440, 4)
    testo_box(img, (60, 70), 'QUIZ PATENTE B', 70, fg=BIANCO, bg=ROSSO)
    testo_box(img, (60, 215), 'LA MOTO', 104, fg=BIANCO, bg=None)
    testo_box(img, (60, 345), 'LA SUPERI?', 104, fg=SCURO, bg=GIALLO)
    testo_box(img, (90, 520), 'SI', 92, fg=BIANCO, bg=VERDE); testo_box(img, (330, 520), 'NO', 92, fg=BIANCO, bg=ROSSO)
    logo_piccolo(img); return img

def sorpasso_B():   # dall'alto: sorpasso sulla linea continua con X rossa
    img = sfondo_blu(); ys, yg = _strada_sorpasso(img, 300, 660, continua=True)
    _auto_lato(img, (238, 238, 232), 760, yg, 1.15); _auto_lato(img, P.ROSSO, 300, yg, 1.15)
    d = ImageDraw.Draw(img)
    tr = [(430, yg), (460, yg), (600, ys), (1000, ys), (1140, yg), (1240, yg)]; C = []
    for (xa, ya), (xb, yb) in zip(tr[:-1], tr[1:]):
        for k in range(20): u = k / 20; C.append((xa + (xb - xa) * u, ya + (yb - ya) * (1 - math.cos(math.pi * u)) / 2))
    d.line(C, fill=SCURO, width=34, joint='curve'); d.line(C, fill=GIALLO, width=22, joint='curve')
    cx, cy = 560, (ys + yg) / 2
    for w, c in ((40, SCURO), (26, ROSSO)):
        d.line([cx - 75, cy - 75, cx + 75, cy + 75], fill=c, width=w); d.line([cx - 75, cy + 75, cx + 75, cy - 75], fill=c, width=w)
    etichetta(img, 'SORPASSO', 104, y=60); logo_piccolo(img); return img

def sorpasso_C():   # muro di cartelli + sfida d'esame
    img = sfondo_blu(); rng = np.random.default_rng(10); tipi = ['divieto_sorpasso', 'fine_divieto_sorpasso']
    for i in range(16):
        r, c = divmod(i, 8)
        incolla_segnale(img, tipi[(i + r) % 2], 90 + c * 157, 170 + r * 330 + (c % 2) * 50, 165, int(rng.integers(-8, 8)))
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 90)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 230), 'MAX 3 ERRORI', 118, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 410), 'CE LA FAI?', 118, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img

# ---------- quiz inverno: neve, ghiaccio, nebbia (11/12) ----------
def _meteo(img, var, cx, cy, scala=1.0, et=None):
    fi = Q.figura({'tipo': 'meteo', 'variante': var, **({'etichetta': et} if et else {})})
    fi = fi.resize((int(fi.width * scala), int(fi.height * scala)), Image.LANCZOS); img.alpha_composite(fi, (int(cx - fi.width / 2), int(cy - fi.height / 2)))

def inverno_A():   # la domanda dell'hook: sul ghiaccio in discesa, in folle? SI / NO (esperimento: miniatura legata all'hook)
    img = sfondo_blu(); _meteo(img, 'ghiaccio', 975, 470, 0.66)
    testo_box(img, (60, 70), 'QUIZ PATENTE B', 70, fg=BIANCO, bg=ROSSO)
    testo_box(img, (60, 215), 'GHIACCIO:', 96, fg=BIANCO, bg=None)
    testo_box(img, (60, 345), 'IN FOLLE?', 110, fg=SCURO, bg=GIALLO)
    testo_box(img, (90, 520), 'SI', 92, fg=BIANCO, bg=VERDE); testo_box(img, (330, 520), 'NO', 92, fg=BIANCO, bg=ROSSO)
    logo_piccolo(img); return img

def inverno_B():   # i tre nemici dell'inverno
    img = sfondo_blu()
    for j, v in enumerate(('neve', 'ghiaccio', 'nebbia')): _meteo(img, v, 230 + j * 410, 440, 0.47)
    etichetta(img, 'NEVE · GHIACCIO · NEBBIA', 80, y=70); logo_piccolo(img); return img

def inverno_C():   # sfida d'esame su strada innevata
    img = sfondo_blu(); _meteo(img, 'neve', TW / 2, 470, 1.25)
    testo_box(img, (TW / 2, 50), 'MAX 3 ERRORI', 110, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 210), 'CE LA FAI?', 96, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo_piccolo(img); return img

# ---------- auto in panne: quattro frecce, triangolo, giubbotto (12/12) ----------
def _auto_frecce(img, col, cx, cy, scala=1.0):
    ppm, P.PPM = P.PPM, 70.0; sp = P.auto_sprite(col, freccia='entrambe'); P.PPM = ppm
    sp = sp.resize((int(sp.width * scala), int(sp.height * scala)), Image.LANCZOS)
    a = np.array(sp.split()[3]); om = Image.fromarray((a * 0.55).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9))
    nero = Image.new('RGBA', sp.size, (0, 0, 0, 255)); nero.putalpha(om)
    img.alpha_composite(nero, (int(cx - sp.width / 2 + 10), int(cy - sp.height / 2 + 14))); img.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))

def _triangolo(img, cx, cy, r):         # segnale mobile di pericolo: bordo rosso, centro vuoto
    d = ImageDraw.Draw(img)
    pts = lambda rr, dy=0: [(cx, cy - rr + dy), (cx + rr * 0.87, cy + rr * 0.5 + dy), (cx - rr * 0.87, cy + rr * 0.5 + dy)]
    d.polygon(pts(r + 14, 10), fill=(0, 0, 0)); d.polygon(pts(r + 10), fill=BIANCO); d.polygon(pts(r), fill=ROSSO); d.polygon(pts(r * 0.5), fill=BIANCO)

def _strada2(img, y0, y1):              # doppio senso: mezzeria tratteggiata, auto ferma nella corsia di destra (in basso)
    _strada(img, y0, y1); d = ImageDraw.Draw(img); ym = (y0 + y1) / 2
    for x in range(10, TW, 110): d.rectangle([x, ym - 5, x + 60, ym + 5], fill=(240, 240, 235))
    return ym

def panne_A():   # la domanda dell'hook: a quanti metri metti il triangolo? (triangolo dietro, auto ferma con le quattro frecce)
    img = sfondo_blu(); ym = _strada2(img, 230, 680); yc = (ym + 680) / 2 + 4
    _auto_frecce(img, P.ROSSO, 1030, yc, 1.1); _triangolo(img, 190, yc - 6, 72)
    _freccia_h(img, 280, 820, yc - 4); testo_box(img, (550, yc - 50), '?', 80, anchor='mt')
    etichetta(img, 'A QUANTI METRI?', 104, y=40); logo_piccolo(img); return img

def panne_B():   # i tre oggetti: quattro frecce, triangolo, giubbotto
    img = sfondo_blu(); d = ImageDraw.Draw(img)
    d.rounded_rectangle([110, 260, 430, 580], 56, fill=(30, 32, 36), outline=(110, 114, 120), width=8)
    for rr, w in ((120, 22), (52, 18)):
        cy = 440; pts = [(270, cy - rr), (270 + rr * 0.87, cy + rr * 0.5), (270 - rr * 0.87, cy + rr * 0.5)]
        d.line(pts + [pts[0]], fill=(235, 40, 45), width=w, joint='curve')
    _triangolo(img, 640, 440, 150)
    d.rounded_rectangle([880, 270, 1170, 590], 40, fill=(214, 255, 40), outline=SCURO, width=6)
    d.polygon([(970, 270), (1025, 340), (1080, 270)], fill=BLU_SC)
    for yy in (430, 500): d.rectangle([880, yy, 1170, yy + 26], fill=(205, 205, 205))
    etichetta(img, 'AUTO IN PANNE', 110, y=60); logo_piccolo(img); return img

def panne_C():   # sfida d'esame sulla scena
    img = sfondo_blu(); ym = _strada2(img, 380, 690); yc = (ym + 690) / 2 + 10
    _auto_frecce(img, P.ROSSO, 900, yc, 0.92); _triangolo(img, 330, yc - 4, 52)
    testo_box(img, (TW / 2, 50), 'MAX 3 ERRORI', 110, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 210), 'CE LA FAI?', 96, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo_piccolo(img); return img

# ---------- inversione di marcia (14/12) ----------
def _scena_inversione(err=False, zoom=1.45, cx=1000, cy=560):
    import manovre_inversione as MI, lungo_inversione as LI, lungo_parcheggi_tutti as T
    P.X_MID, P.Y_TOP = LI.CAM['I3']; base = LI.sfondo_strada(7.5)
    centro = lambda q: P.w2s(q[0] + P.C_OFF * math.cos(q[2]), q[1] + P.C_OFF * math.sin(q[2]))
    if err:
        pts, pt = MI.errore_u(7.5)
        _freccia_percorso(base, [centro(q) for q in pts[::3]][:-4])
        x, y, th = pts[-1]; P.incolla_auto(base, P.auto_sprite(P.ROSSO, MI.DM, freccia='sx'), x, y, th)
        d = ImageDraw.Draw(base, 'RGBA'); T.disegna_x(d, pt, 1.0, 0.0)
        return _ritaglia(base, zoom, cx, cy)
    mv = MI.inversione(7.5); d = ImageDraw.Draw(base, 'RGBA')
    for t, pts in mv[:2]:
        for q in pts[::6]:
            px, py = centro(q); d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(255, 198, 41, 200))
    fin = [centro(q) for t, pts in mv[2:] for q in pts[::3]]
    _freccia_percorso(base, fin[:-38])
    x, y, th = mv[2][1][0]; P.incolla_auto(base, P.auto_sprite(P.ROSSO, MI.DM, freccia='sx'), x, y, th)
    return _ritaglia(base, zoom, cx, cy)

def inversione_A():   # dall'alto, percorso delle 3 manovre, promessa con il numero vero di manovre
    img = _scena_inversione(); etichetta(img, 'IN 3 MANOVRE', 104, y=34); logo_piccolo(img); return img

def inversione_B():   # l'errore dell'hook: girare in una volta sola, il muso sul marciapiede (X)
    img = _scena_inversione(err=True, cy=380); etichetta(img, 'SBAGLIATO?', 104, y=34); logo_piccolo(img); return img

def inversione_C():   # parola chiave di ricerca
    img = _scena_inversione(); etichetta(img, 'INVERSIONE A U', 104, y=34); logo_piccolo(img); return img

# ---------- scheda d'esame (30 domande miste) ----------
def scheda_A():   # titolo-serie grande + 3 cartelli di capitoli diversi + promosso?
    img = sfondo_blu()
    testo_box(img, (60, 120), 'SCHEDA N°1', 110)
    d = ImageDraw.Draw(img)
    d.text((64, 300), '30 DOMANDE', font=f(76, 900), fill=BIANCO)
    d.text((64, 390), 'MISTE', font=f(76, 900), fill=BIANCO)
    testo_box(img, (60, 520), 'PROMOSSO?', 70, fg=BIANCO, bg=ROSSO)
    incolla_segnale(img, 'stop', 1030, 210, 250, 6)
    incolla_segnale(img, 'divieto_sorpasso', 830, 470, 230, -6)
    incolla_segnale(img, 'fermata', 1110, 520, 220, 8)
    logo(img); return img

def scheda_B():   # punteggio: 3 X rosse = limite
    img = sfondo_blu(); d = ImageDraw.Draw(img)
    testo_box(img, (TW / 2, 70), 'QUANTE NE SBAGLI?', 78, anchor='mt')
    for i in range(3):
        cx = 300 + i * 340
        d.rounded_rectangle([cx - 130, 250, cx + 130, 510], 30, fill=BIANCO)
        d.line([cx - 80, 300, cx + 80, 460], fill=ROSSO, width=40); d.line([cx + 80, 300, cx - 80, 460], fill=ROSSO, width=40)
    testo_box(img, (TW / 2, 560), 'MASSIMO 3', 74, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img

def scheda_C():   # muro di cartelli misti + sfida
    img = sfondo_blu()
    tipi = ['stop', 'divieto_sorpasso', 'fermata', 'rotatoria', 'pericolo', 'senso', 'diritto_precedenza', 'limite']
    rng = np.random.default_rng(5)
    for i in range(16):
        r, c = divmod(i, 8)
        t = tipi[(i * 3) % 8]
        incolla_segnale(img, t, 90 + c * 157, 170 + r * 330 + (c % 2) * 50, 175, int(rng.integers(-8, 8)), 90 if t == 'limite' else None)
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 70)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 250), "SAI TUTTO?", 120, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 420), 'ESAME 2026', 110, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img

# ---------- tutti i segnali di precedenza spiegati (richiesta di Khadim 18/12) ----------
TUTTI_PREC = ['precedenza', 'stop', 'preavviso_precedenza', 'preavviso_stop', 'diritto_precedenza', 'fine_diritto_precedenza', 'intersezione_diritto',
              'intersezione_t_destra', 'intersezione_t_sinistra', 'confluenza_destra', 'confluenza_sinistra', 'incrocio_destra', 'alternato_dare', 'alternato_diritto']

def segnaliprec_A():   # il dilemma dell'hook: dare precedenza grande + DEVI FERMARTI? SI/NO
    img = sfondo_blu()
    incolla_segnale(img, 'precedenza', 300, 400, 470, -4)
    testo_box(img, (920, 150), 'DEVI', 104, anchor='mt')
    testo_box(img, (920, 290), 'FERMARTI?', 104, anchor='mt')
    testo_box(img, (800, 470), 'SÌ', 90, fg=BIANCO, bg=(29, 154, 78), anchor='mt')
    testo_box(img, (1040, 470), 'NO', 90, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img

def segnaliprec_B():   # muro con tutti e 14 + TUTTI E 14
    img = sfondo_blu(); rng = np.random.default_rng(3)
    for i, t in enumerate(TUTTI_PREC):
        r, c = divmod(i, 7)
        incolla_segnale(img, t, 110 + c * 177, 200 + r * 330 + (c % 2) * 40, 190, int(rng.integers(-7, 7)))
    ov = Image.new('RGBA', (TW, TH), (8, 20, 40, 80)); img.alpha_composite(ov)
    testo_box(img, (TW / 2, 250), 'TUTTI E 14', 130, anchor='mt', ang=-2)
    testo_box(img, (TW / 2, 440), 'LI SAI?', 110, fg=BIANCO, bg=ROSSO, anchor='mt', ang=2)
    logo(img); return img

def segnaliprec_C():   # confronto: quale ti obbliga a fermarti?
    img = sfondo_blu()
    testo_box(img, (TW / 2 + 60, 110), 'QUALE TI FERMA?', 96, anchor='mt')
    incolla_segnale(img, 'precedenza', 380, 430, 360, -3)
    incolla_segnale(img, 'stop', 900, 430, 330, 3)
    logo(img); return img

GRUPPI = {'segnaliprec': (segnaliprec_A, segnaliprec_B, segnaliprec_C), 'scheda': (scheda_A, scheda_B, scheda_C), 'inversione': (inversione_A, inversione_B, inversione_C), 'panne': (panne_A, panne_B, panne_C), 'inverno': (inverno_A, inverno_B, inverno_C), 'sorpasso': (sorpasso_A, sorpasso_B, sorpasso_C), 'uscita': (uscita_A, uscita_B, uscita_C), 'distanza': (distanza_A, distanza_B, distanza_C), 'rotatoria': (rotatoria_A, rotatoria_B, rotatoria_C), 'tutti': (tutti_A, tutti_B, tutti_C), 'sosta': (sosta_A, sosta_B, sosta_C), 'parcheggio': (parcheggio_A, parcheggio_B, parcheggio_C), 'quiz': (quiz_A, quiz_B, quiz_C),
          'precedenza': (precedenza_A, precedenza_B, precedenza_C), 'limiti': (limiti_A, limiti_B, limiti_C)}

def griglia(imgs, out):
    g = Image.new('RGB', (TW * 3 // 2 + 30, TH // 2 * 2 + 20 + 40), (24, 24, 24))
    for i, im in enumerate(imgs):
        g.paste(im.convert('RGB').resize((TW // 2, TH // 2)), (10 + (i % 3) * (TW // 2 + 10) - (i % 3) * 0, 10 + (i // 3) * (TH // 2 + 20)))
    g.save(out)

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/miniature'; os.makedirs(out, exist_ok=True)
    fatti = {}
    scelti = [g for g in sys.argv[2:] if g in GRUPPI] or ['parcheggio', 'quiz']
    for nome, fn in [(fn.__name__, fn) for g in scelti for fn in GRUPPI[g]]:
        im = fn().convert('RGB'); im.save(f'{out}/{nome}.jpg', quality=92); fatti[nome] = im; print('ok', nome)
