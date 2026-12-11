"""Guidiamo - "Tutti i parcheggi spiegati in 10 minuti" (16:9, 1920x1080, 30 fps), vista dall'alto, finto 3D.
Uso: python3 lungo_parcheggi_tutti.py out.mp4 [--senza-voce] [--tempi tempi.json] [--crf 23] [--solo-controlli]
Ogni manovra usa il modello a bicicletta (asse posteriore) e passa il controllo collisioni (margine >= 15 cm) prima del rendering."""
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P

W, H, FPS, SR = 1920, 1080, 30, 44100
L, LA, SP, C = P.LUN, P.LAR, P.SBALZO_P, P.C_OFF
GIALLO, BIANCO, SCURO, BLU, ROSSO = P.GIALLO, P.BIANCO, P.SCURO, P.BLU, P.ROSSO
COLORI = [(64, 120, 196), (238, 238, 232), (60, 60, 66), (200, 200, 205), (40, 120, 80), (230, 150, 40), (150, 40, 60)]
POSTO = 2.5

# ---------------------------------------------------------------- geometria
def centro2asse(cx, cy, th): return (cx - C * math.cos(th), cy - C * math.sin(th), th)
def m(pts, st, retro): return ([(*q, st) for q in pts], 'm', retro)
def f(pt, s0, s1, retro, n=40): return ([(*pt[:3], s0 + (s1 - s0) * i / n) for i in range(n + 1)], 'f', retro)

def manovra_s():
    tr, xA, xB, d2, av = P.costruisci()
    DM = P.DELTA_MAX
    # converte i tratti di lungo_parcheggio_s nel formato (punti, tipo, retro)
    seg = {}
    for p, segs in tr.items():
        seg[p] = [(pts, k, p in (2, 3, 4)) for pts, k in segs]
    statici = [(xA, P.Y_PARK, 0.0, COLORI[0]), (xB, P.Y_PARK, 0.0, COLORI[1])]
    return seg, statici, xA, xB

def manovra_pettine_retro():
    R, y0 = 4.0, 9.25; DM = math.atan(P.PASSO / R)
    x0 = R
    p1 = P.integra(-14.0, y0, 0.0, 14.0 + x0, 0, 160)
    arc = P.integra(x0, y0, 0.0, -math.pi / 2 * R, -1 / R, 180)
    yf = 0.35 + SP
    dr = P.integra(*arc[-1], -(arc[-1][1] - yf), 0, 60)
    seg = {1: [m(p1, 0.0, False)],
           2: [f(p1[-1], 0, -DM, True), m(arc, -DM, True)],
           3: [f(arc[-1], -DM, 0, True)],
           4: [m(dr, 0.0, True)]}
    statici = [(k * POSTO, 2.6, -math.pi / 2, COLORI[(k + 5) % 7]) for k in (-4, -3, -2, -1, 1, 2, 3)]
    return seg, statici

def manovra_pettine_avanti():
    R, y0 = 4.6, 10.0; DM = math.atan(P.PASSO / R)
    x0 = -R
    p1 = P.integra(-16.0, y0, 0.0, 16.0 + x0, 0, 160)
    arc = P.integra(x0, y0, 0.0, math.pi / 2 * R, -1 / R, 180)
    yr_f = 0.35 + (L - SP)
    dr = P.integra(*arc[-1], arc[-1][1] - yr_f, 0, 60)
    seg = {1: [m(p1, 0.0, False)],
           2: [f(p1[-1], 0, -DM, False), m(arc, -DM, False)],
           3: [f(arc[-1], -DM, 0, False), m(dr, 0.0, False)]}
    statici = [(k * POSTO, 2.6, math.pi / 2, COLORI[(k + 9) % 7]) for k in (-4, -3, -2, -1, 2, 3)]   # posto +1 libero
    return seg, statici

A45 = -math.pi / 4; UX, UY = math.cos(A45), math.sin(A45); PASSO45 = POSTO / math.sin(math.pi / 4)
def centro45(k, prof=2.55): return (k * PASSO45 + UX * prof, 5 + UY * prof)
def manovra_spina():
    R, y0 = 6.5, 9.5; DM = math.atan(P.PASSO / R)
    F = centro2asse(*centro45(0), A45)
    Ay = y0 - R * (1 - math.cos(math.pi / 4)); d = (Ay - F[1]) / 0.7071
    Ax = F[0] - d * 0.7071; x0 = Ax - R * 0.7071
    p1 = P.integra(-18.0, y0, 0.0, 18.0 + x0, 0, 160)
    arc = P.integra(x0, y0, 0.0, math.pi / 4 * R, -1 / R, 120)
    dr = P.integra(*arc[-1], d, 0, 60)
    seg = {1: [m(p1, 0.0, False)],
           2: [f(p1[-1], 0, -DM, False), m(arc, -DM, False)],
           3: [f(arc[-1], -DM, 0, False), m(dr, 0.0, False)]}
    statici = [(*centro45(k), A45, COLORI[(k + 4) % 7]) for k in (-3, -2, -1, 1, 2, 3)]
    return seg, statici

def manovra_uscita_s(gS, statici):
    """dal parcheggio a S finito: indietro di poco, volante tutto a sinistra, esci, raddrizza nella corsia"""
    DM = P.DELTA_MAX; R = P.R
    x, y, th, _ = gS[5][-1][0][-1]
    best = None
    for indietro in (0.3, 0.5, 0.7, 0.9, 1.0):
        for ang in (42, 45, 48, 50, 52, 55):
            p0 = P.integra(x, y, th, -indietro, 0, 30)
            a1 = P.integra(*p0[-1], math.radians(ang) * R, 1 / R, 90)
            a2 = P.integra(*a1[-1], math.radians(ang) * R, -1 / R, 90)
            seg = {1: [m(p0, 0.0, True)], 2: [f(p0[-1], 0, DM, False), m(a1, DM, False)], 3: [f(a1[-1], DM, -DM, False), m(a2, -DM, False), f(a2[-1], -DM, 0, False)]}
            yl = a2[-1][1]
            if not (P.Y_LANE - 0.6 < yl < P.Y_LANE + 0.9): continue
            if not controlla(seg, statici)[0]: continue
            if best is None or (indietro, abs(yl - P.Y_LANE)) < best[0]: best = ((indietro, abs(yl - P.Y_LANE)), seg)
    if best is None: raise SystemExit('uscita dal parcheggio a S: nessuna traiettoria senza urti')
    print('uscita S: indietro', best[0][0], 'm')
    return best[1]

def manovra_uscita_pettine(gR, statici):
    """dal pettine in retromarcia: avanti dritto fino alla corsia, poi a destra nel senso di marcia (cerca la traiettoria senza urti)"""
    x, y, th, _ = gR[4][-1][0][-1]
    for d1 in (2.6, 3.0, 3.4, 3.8, 4.2):
        for R in (4.0, 4.3, 4.6):
            DM = math.atan(P.PASSO / R)
            p1 = P.integra(x, y, th, d1, 0, 60)
            arc = P.integra(*p1[-1], math.pi / 2 * R, -1 / R, 150)
            p3 = P.integra(*arc[-1], 3.0, 0, 30)
            seg = {1: [m(p1, 0.0, False)], 2: [f(p1[-1], 0, -DM, False), m(arc, -DM, False)], 3: [f(arc[-1], -DM, 0, False), m(p3, 0.0, False)]}
            if controlla(seg, statici, bordo_alto=11.4)[0]:
                print('uscita pettine: avanti', d1, 'm, raggio', R); return seg
    raise SystemExit('uscita dal pettine: nessuna traiettoria senza urti')

def controlla(seg, statici, margine=0.15, bordo_alto=None, bordo_basso=None):
    ost = [P.angoli(*centro2asse(x, y, th), 0) for x, y, th, _ in statici]
    pts = [q for segs in seg.values() for s in segs for q in s[0]]
    for x, y, th, _ in pts[::2]:
        pol = P.angoli(x, y, th, margine)
        if any(P.sat(pol, o) for o in ost): return False, 'urto con auto parcheggiata'
        if bordo_alto is not None and max(q[1] for q in P.angoli(x, y, th)) > bordo_alto: return False, 'esce dalla corsia'
        if bordo_basso is not None and min(q[1] for q in P.angoli(x, y, th)) < bordo_basso: return False, 'tocca il fondo/cordolo'
    return True, 'ok'

# ---------------------------------------------------------------- sfondi
def sfondo_parcheggio(tipo):
    """parcheggio visto dall'alto: fila di posti in basso (y 0..5), corsia, fila in alto. tipo 90 o 45."""
    rng = np.random.default_rng(11)
    img = np.full((H, W, 3), (62, 65, 70), np.float32) + rng.normal(0, 7, (H, W, 1)).astype(np.float32)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
    w2s = P.w2s
    # aiuola + cordolo in fondo ai posti (y < 0) e in alto (y > 16.5)
    yb = w2s(0, 0)[1]; d.rectangle([0, yb, W, H], fill=(92, 140, 78)); d.rectangle([0, yb - 6, W, yb + 10], fill=(215, 212, 205))
    yt = w2s(0, 16.5)[1]
    if yt > 0: d.rectangle([0, 0, W, yt], fill=(92, 140, 78)); d.rectangle([0, max(0, yt - 10), W, yt + 6], fill=(215, 212, 205))
    for x in range(60, W, 300):
        cy = yb + 70; d.ellipse([x - 55, cy - 55, x + 55, cy + 55], fill=(52, 112, 58)); d.ellipse([x - 35, cy - 40, x + 30, cy + 25], fill=(76, 150, 80))
    if tipo == 90:
        for row_y0, row_y1 in ((0, 5), (11.5, 16.5)):
            for k in range(-12, 13):
                x = (k + 0.5) * POSTO; a, b = w2s(x, row_y0), w2s(x, row_y1); d.line([a, b], fill=(235, 235, 230), width=6)
            a, b = w2s(-40, row_y1 if row_y0 == 0 else row_y0), w2s(40, row_y1 if row_y0 == 0 else row_y0)
    else:
        for k in range(-12, 13):
            x_in = (k - 0.5) * PASSO45; a = w2s(x_in, 5); b = w2s(x_in + 3.54, 1.46); d.line([a, b], fill=(235, 235, 230), width=6)
            a = w2s(x_in, 11.5); b = w2s(x_in - 3.54, 15.04); d.line([a, b], fill=(235, 235, 230), width=6)
    # frecce di senso di marcia nella corsia
    for x in range(-10, 14, 8):
        cx, cy = w2s(x, 8.25); d.polygon([(cx - 60, cy - 10), (cx + 20, cy - 10), (cx + 20, cy - 26), (cx + 60, cy), (cx + 20, cy + 26), (cx + 20, cy + 10), (cx - 60, cy + 10)], fill=(225, 225, 220, 170))
    return im

def auto_ferme(base, statici):
    for x, y, th, col in statici: P.incolla_auto(base, P.auto_sprite(col), *centro2asse(x, y, th))

# ---------------------------------------------------------------- manovre nuove (01/12): correzione, uscita dalla spina, errori animati
def manovra_correzione(statici):
    """pettine in retromarcia entrato storto (ruote raddrizzate troppo presto), poi correzione: avanti con il volante
    tutto a sinistra, indietro con il volante tutto a destra finche' l'auto e' dritta, poi indietro dritto fino in fondo.
    Cerca la correzione piu' corta che finisce centrata nel posto e senza urti."""
    R = 4.0; DM = math.atan(P.PASSO / R); yf = 0.35 + SP
    arc = P.integra(4.0, 9.25, 0.0, -math.radians(55) * R, -1 / R, 140)
    st = P.integra(*arc[-1], -2.0, 0, 50)
    best = None
    x, y, th = st[-1]
    for d1 in [i * 0.2 for i in range(3, 25)]:
        p1 = P.integra(x, y, th, d1, 1 / R, 70); th1 = p1[-1][2]
        ds2 = (math.pi / 2 - th1) / (-1 / R)
        if ds2 > 0: continue
        p2 = P.integra(*p1[-1], ds2, -1 / R, 70)
        if abs(p2[-1][0]) > 0.1: continue
        dr = P.integra(*p2[-1], -(p2[-1][1] - yf), 0, 60)
        seg = {1: [m(P.integra(-14.0, 9.25, 0.0, 18.0, 0, 160), 0.0, False), f(arc[0], 0, -DM, True), m(arc, -DM, True), f(arc[-1], -DM, 0, True), m(st, 0.0, True)],
               2: [f(st[-1], 0, DM, False), m(p1, DM, False)],
               3: [f(p1[-1], DM, -DM, True), m(p2, -DM, True)],
               4: [f(p2[-1], -DM, 0, True), m(dr, 0.0, True)]}
        if controlla(seg, statici, bordo_alto=11.4, bordo_basso=0.1)[0]:
            best = seg; print('correzione: avanti', round(d1, 1), 'm, indietro sterzando', round(-ds2, 2), 'm'); break
    if best is None: raise SystemExit('correzione: nessuna traiettoria senza urti')
    return best

def manovra_uscita_spina(g45, statici):
    """dalla spina di pesce: attesa (passa un'auto), indietro dritto, indietro con il volante a destra (non tutto) finche'
    l'auto e' nel senso di marcia, poi avanti. Cerca la traiettoria che finisce al centro della corsia."""
    x, y, th, _ = g45[3][-1][0][-1]
    best = None
    for d1 in [i * 0.25 for i in range(0, 17)]:
        for Rr in (5.0, 5.5, 6.0, 6.5, 7.0):
            DMr = math.atan(P.PASSO / Rr)
            p1 = P.integra(x, y, th, -d1, 0, 50); a = P.integra(*p1[-1], -(math.pi / 4) * Rr, -1 / Rr, 130)
            p3 = P.integra(*a[-1], 4.0, 0, 50)
            seg = {1: [f((x, y, th), 0, 0, True, 10)],
                   2: [m(p1, 0.0, True), f(p1[-1], 0, -DMr, True), m(a, -DMr, True)],
                   3: [f(a[-1], -DMr, 0, False), m(p3, 0.0, False)]}
            if not controlla(seg, statici, bordo_alto=11.4)[0]: continue
            sc = (abs(a[-1][1] - 8.25), d1)
            if best is None or sc < best[0]: best = (sc, seg, d1, Rr)
    if best is None: raise SystemExit('uscita dalla spina: nessuna traiettoria senza urti')
    print('uscita spina: indietro dritto', best[2], 'm, raggio', best[3]); return best[1]

def ruota_post_dx(x, y, th):
    """centro della ruota posteriore destra (asse posteriore, lato destro)"""
    hw = LA / 2 - 0.08
    return x + hw * math.sin(th), y - hw * math.cos(th)

def tronca(segs, statici, curb=None, margine=0.15):
    """errore animato: segue la traiettoria sbagliata e si ferma alla prima posa che urterebbe (margine 15 cm)
    o con la ruota sul cordolo. Ritorna (segs troncati, punto di contatto)."""
    ost = [P.angoli(*centro2asse(x, y, th), 0) for x, y, th, _ in statici]
    out = []
    for pts, k, retro in segs:
        for i, q in enumerate(pts):
            x, y, th = q[:3]; pol = P.angoli(x, y, th, margine)
            hit = next((o for o in ost if P.sat(pol, o)), None)
            sul_cordolo = curb is not None and ruota_post_dx(x, y, th)[1] - 0.12 < curb + 0.05
            if hit or sul_cordolo:
                out.append((pts[:max(1, i)], k, retro))
                if sul_cordolo: punto = ruota_post_dx(x, y, th)
                else:
                    cx = sum(p[0] for p in hit) / 4; cy = sum(p[1] for p in hit) / 4
                    punto = min(P.angoli(x, y, th), key=lambda c: math.dist(c, (cx, cy)))
                return out, punto
        out.append((pts, k, retro))
    raise SystemExit('errore animato: la traiettoria sbagliata non urta niente (non mostrerebbe l\'errore)')

def errore_s(gS, statS):
    """parcheggio a S: troppo indietro dritto prima di girare a sinistra -> ruota posteriore sul marciapiede"""
    tr, xA, xB, d2, av = P.costruisci(); DM = P.DELTA_MAX
    st = gS[2][-1][0][-1]
    q3 = P.integra(*st[:3], -(d2 + 0.9), 0, 80); q4 = P.integra(*q3[-1], -math.pi / 4 * P.R, 1 / P.R, 120)
    segs = gS[2] + [f(st, -DM, 0, True), m(q3, 0.0, True), f(q3[-1], 0, DM, True), m(q4, DM, True)]
    return tronca(segs, statS, curb=0.0)

def errore_s_presto(gS, statS, phi=30):
    """parcheggio a S: volante tutto a sinistra troppo presto (a ~30 gradi invece di 45, senza il tratto dritto)
    -> l'angolo anteriore destro va addosso al paraurti posteriore dell'auto davanti (si ferma al margine di 15 cm)"""
    DM = P.DELTA_MAX; a = math.radians(phi); p1 = gS[2][0][0][-1]
    q2 = P.integra(*p1[:3], -a * P.R, -1 / P.R, 120); q4 = P.integra(*q2[-1], -a * P.R, 1 / P.R, 120)
    segs = [gS[2][0], f(p1, 0, -DM, True), m(q2, -DM, True), f(q2[-1], -DM, DM, True), m(q4, DM, True)]
    return tronca(segs, statS)

def errore_r90(statR):
    """pettine in retromarcia partendo troppo vicino alla fila: lo spigolo posteriore tocca l'auto accanto"""
    R, y0 = 4.0, 7.0; DM = math.atan(P.PASSO / R)
    p1 = P.integra(-14.0, y0, 0.0, 14.0 + R, 0, 160); arc = P.integra(R, y0, 0.0, -math.pi / 2 * R, -1 / R, 180)
    return tronca([m(p1, 0.0, False), f(p1[-1], 0, -DM, True), m(arc, -DM, True)], statR)

def errore_f90(gF, statF):
    """pettine in avanti con il posto accanto occupato: l'angolo anteriore tocca l'auto vicina"""
    extra = statF + [(POSTO, 2.6, math.pi / 2, COLORI[3])]
    segs = [s for p in sorted(gF) for s in gF[p]]
    return tronca(segs, extra), extra

def traffico_ok(posa, traffico, margine=0.15):
    """l'auto che passa nella corsia non deve mai avvicinarsi a meno di 15 cm alla nostra auto ferma"""
    noi = P.angoli(*posa[:3], margine)
    for tr in traffico:
        for i in range(0, 101):
            xx = tr['x0'] + (tr['x1'] - tr['x0']) * i / 100
            if P.sat(noi, P.angoli(*centro2asse(xx, tr['y'], 0.0), 0)): return False
    return True

# ---------------------------------------------------------------- copione
INTRO = ("Parcheggio a S, a pettine in retromarcia e in avanti, a spina di pesce, e come uscire da ognuno. In dieci minuti li vedi tutti dall'alto, "
         "passo per passo, con gli specchietti da guardare e gli errori da evitare. Alla fine non avrai più paura di nessun parcheggio.")
SEZIONI = [
 {'nome': 'PARCHEGGIO A S', 'tipo': 'S', 'titolo': "Partiamo dal più temuto: il parcheggio a S, tra due auto lungo il marciapiede. Ti serve uno spazio di circa una volta e mezza la lunghezza della tua auto.",
  'passi': [(1, P.TESTI[1], P.PASSI[1]), (2, P.TESTI[2], P.PASSI[2]), (3, P.TESTI[3], P.PASSI[3]), (4, P.TESTI[4], P.PASSI[4]), (5, P.TESTI[5], P.PASSI[5])],
  'specchi': {'passo': 4, 'frac': 0.45, 'coni': ['dx'], 'cieco': False,
              'card': ('SPECCHIETTO DESTRO', 'inclinato in basso: vedi il marciapiede'),
              'testo': "Il tuo punto di riferimento è lo specchietto destro. In retromarcia inclinalo un po' verso il basso, e molte auto lo fanno da sole: così vedi il marciapiede e capisci quanto ti manca. Devi arrivare vicino al bordo, senza toccarlo."},
  'errori': "Guarda cosa succede se continui troppo indietro prima di girare a sinistra: l'auto entra troppo, e la ruota posteriore sale sul marciapiede. Se invece giri a sinistra troppo presto, resti lontano dal bordo. E prima di partire in retromarcia, guarda sempre l'angolo cieco.",
  'errore_anim': 'S'},
 {'nome': 'A PETTINE IN RETROMARCIA', 'tipo': 'R90', 'titolo': "Secondo: il parcheggio a pettine in retromarcia, quello dei posti perpendicolari dei supermercati. Sembra più difficile, ma è il modo più preciso, e quando riparti esci in avanti, vedendo bene chi arriva.",
  'passi': [(1, "Uno. Tieniti larga dalla fila, a circa tre metri dalle linee dei posti, e supera il posto libero. Fermati quando il tuo paraurti posteriore lo ha superato di quasi due metri, e accendi la freccia a destra.", ('1', 'Supera il posto, tieniti larga', 'paraurti ~2 m oltre il posto · freccia')),
            (2, "Due. Inserisci la retromarcia, controlla dietro e gira il volante tutto a destra. Indietreggia piano: il posteriore entra nel posto, mentre il muso gira verso il centro della corsia.", ('2', 'Retromarcia, volante tutto a destra', 'il posteriore entra, il muso gira')),
            (3, "Tre. Quando l'auto è dritta, parallela alle linee del posto, raddrizza le ruote.", ('3', 'Auto dritta? Ruote dritte', 'parallela alle linee')),
            (4, "Quattro. Continua indietro dritto, piano, finché il paraurti posteriore è a una trentina di centimetri dal fondo. Controlla le distanze con gli specchietti e, se li hai, con i sensori.", ('4', 'Indietro dritto fino in fondo', '~30 cm dal fondo · specchietti'))],
  'specchi': {'passo': 4, 'frac': 0.35, 'coni': ['dx', 'sx'], 'cieco': False,
              'card': ('I DUE SPECCHIETTI', 'linee alla stessa distanza, a destra e a sinistra'),
              'testo': "Mentre entri, guarda alternando i due specchietti: le linee del posto devono restare alla stessa distanza dalla tua auto, a destra e a sinistra. Se una linea si avvicina, sei storto: fermati e correggi."},
  'errori': "Guarda l'errore più comune: partire troppo vicino alla fila. Giri tutto, ma lo spigolo posteriore va verso l'auto accanto, e la tocca. Per questo si parte larghi, a circa tre metri dalle linee.",
  'errore_anim': 'R90'},
 {'nome': 'SE ENTRI STORTO', 'tipo': 'CORR', 'titolo': "E se entri storto? Succede a tutti. Non insistere: si corregge in tre mosse.",
  'passi': [(1, "Ecco l'errore: hai raddrizzato le ruote troppo presto. L'auto entra storta, e una linea si avvicina troppo. Fermati subito.", ('!', 'Ruote raddrizzate troppo presto', "l'auto entra storta: fermati")),
            (2, "Prima mossa. Metti la prima, gira il volante tutto a sinistra e avanza piano, poco più di un metro. L'auto si raddrizza.", ('1', 'Avanti, volante tutto a sinistra', "poco più di un metro: l'auto si raddrizza")),
            (3, "Seconda mossa. Retromarcia, volante tutto a destra, e indietro piano finché l'auto è dritta, parallela alle linee.", ('2', 'Indietro, volante tutto a destra', 'finché sei parallela alle linee')),
            (4, "Terza mossa. Ruote dritte e indietro fino in fondo. Meglio una correzione in più che un'auto toccata.", ('3', 'Ruote dritte, indietro in fondo', 'meglio una correzione in più'))],
  'errori': "Rivediamola tutta di seguito: ti fermi, avanti con il volante tutto a sinistra, indietro con il volante tutto a destra, ruote dritte e in fondo. Lo stesso trucco funziona ogni volta che entri storto.",
  'etichetta': 'RIPASSO VELOCE'},
 {'nome': 'A PETTINE IN AVANTI', 'tipo': 'F90', 'titolo': "Terzo: il pettine in avanti. È il più veloce, ma attenzione: in avanti l'auto taglia la curva, e il muso passa sopra il posto accanto. Per questo devi partire larga, e funziona bene quando c'è spazio.",
  'passi': [(1, "Uno. Spostati verso il lato opposto della corsia, lontano dai posti, rallenta e accendi la freccia a destra.", ('1', 'Lato opposto della corsia', 'larga dai posti · freccia')),
            (2, "Due. Quando il tuo specchietto arriva poco prima della prima linea del posto, gira il volante tutto a destra ed entra piano, guardando lo spazio sul lato destro.", ('2', 'Volante tutto a destra', 'specchietto poco prima della linea')),
            (3, "Tre. Quando l'auto è dritta nel posto, raddrizza le ruote e avanza fino in fondo, senza toccare il cordolo.", ('3', 'Ruote dritte, avanti fino in fondo', 'senza toccare il cordolo'))],
  'specchi': {'passo': 2, 'frac': 0.55, 'coni': ['dx'], 'cieco': False,
              'card': ('SPECCHIETTO DESTRO', "la ruota posteriore passa più all'interno"),
              'testo': "In avanti guarda lo specchietto destro: quando giri, la ruota posteriore destra passa più all'interno di quella anteriore. Controlla che il fianco resti lontano dall'auto o dalla linea alla tua destra."},
  'errori': "E se il posto accanto è occupato? Guarda: con la stessa manovra, l'angolo anteriore va a toccare l'auto vicina. In quel caso non forzare: entra in retromarcia, oppure fai una correzione.",
  'errore_anim': 'F90'},
 {'nome': 'A SPINA DI PESCE', 'tipo': 'F45', 'titolo': "Quarto: la spina di pesce, i posti inclinati. È il parcheggio più facile, perché i posti sono già girati nel tuo senso di marcia.",
  'passi': [(1, "Uno. Procedi piano lungo la corsia, a qualche metro dalle auto parcheggiate, e accendi la freccia a destra.", ('1', 'Piano lungo la corsia', 'a qualche metro dalle auto · freccia')),
            (2, "Due. Quando vedi arrivare il posto libero, gira il volante a destra con decisione, ma senza arrivare a fine corsa: l'auto si allinea da sola all'inclinazione del posto.", ('2', 'Volante a destra, non tutto', "l'auto segue l'inclinazione")),
            (3, "Tre. Quando l'auto è parallela alle linee, raddrizza le ruote e avanza piano fino in fondo.", ('3', 'Ruote dritte, avanti piano', 'parallela alle linee'))],
  'specchi': {'passo': 3, 'frac': 0.1, 'coni': ['dx'], 'cieco': False,
              'card': ('SPECCHIETTO DESTRO', 'linea parallela alla fiancata? ruote dritte'),
              'testo': "Il riferimento è lo specchietto destro: quando la linea del posto è parallela alla tua fiancata, è il momento di raddrizzare le ruote."},
  'errori': "Riguardala tutta, veloce: freccia, volante a destra senza arrivare a fine corsa, e ruote dritte appena sei parallela alle linee.",
  'etichetta': 'RIPASSO VELOCE'},
 {'nome': 'USCIRE DAL PARCHEGGIO A S', 'tipo': 'ES', 'titolo': "Quinto: uscire dal parcheggio. È qui che succedono tanti piccoli incidenti, perché chi riprende la marcia deve dare la precedenza a chi sta già passando.",
  'passi': [(1, "Uscita dal parcheggio a S. Accendi la freccia a sinistra, indietreggia di poco per avere spazio davanti, e controlla specchietto e angolo cieco.", ('1', 'Freccia a sinistra, indietro di poco', 'specchietto e angolo cieco')),
            (2, "Gira il volante tutto a sinistra e avanza piano, solo se non arriva nessuno: chi sta passando ha la precedenza.", ('2', 'Volante tutto a sinistra, piano', 'precedenza a chi passa')),
            (3, "Quando il muso ha superato l'auto davanti, controsterza a destra e raddrizza: sei nella tua corsia.", ('3', 'Controsterza e raddrizza', 'sei nella tua corsia'))],
  'specchi': {'passo': 1, 'frac': 1.0, 'coni': ['sx'], 'cieco': True,
              'card': ('ANGOLO CIECO', 'lo specchietto non vede tutto: girati'),
              'testo': "Lo specchietto sinistro non vede tutto. Accanto alla tua auto, un po' dietro, c'è l'angolo cieco: lì un'auto o una bici possono sparire dallo specchietto. Prima di partire, girati a guardare."},
  'errori': "L'errore più pericoloso è partire guardando solo davanti. Guarda: un'auto arriva da dietro, nella tua corsia. Chi sta passando ha la precedenza: aspetta che passi, poi esci.",
  'traffico_errori': True, 'freccia': 'sx'},
 {'nome': 'USCIRE DAL PETTINE', 'tipo': 'EP', 'titolo': "Sesto: uscire dal pettine. Qui si capisce perché conviene entrare in retromarcia.",
  'passi': [(1, "Se sei entrato in retromarcia, esci in avanti: avanza piano e dritto finché il muso arriva nella corsia e vedi bene chi arriva.", ('1', 'Avanti piano e dritto', 'vedi bene chi arriva')),
            (2, "Poi gira nel senso di marcia della corsia, dando la precedenza a chi sta già passando.", ('2', 'Gira nel senso di marcia', 'precedenza a chi passa')),
            (3, "Raddrizza e riparti. Semplice, perché hai la visuale libera davanti a te.", ('3', 'Raddrizza e riparti', 'visuale libera'))],
  'specchi': {'passo': 1, 'frac': 1.0, 'coni': ['guarda_sx'], 'cieco': False,
              'card': ('GUARDA PRIMA A SINISTRA', 'da lì arrivano le auto in questa corsia'),
              'testo': "Quando il muso entra nella corsia, guarda prima dal lato da cui arrivano le auto, qui a sinistra, e poi dall'altro. Se arriva qualcuno, fermati: ha la precedenza."},
  'errori': "Se invece sei entrato in avanti, dovrai uscire in retromarcia, e vedere chi arriva è molto più difficile. Un motivo in più per entrare in retromarcia.",
  'etichetta': 'RIPASSO VELOCE'},
 {'nome': 'USCIRE DALLA SPINA DI PESCE', 'tipo': 'EF45', 'titolo': "Settimo: uscire dalla spina di pesce. Qui esci per forza in retromarcia, e chi passa nella corsia ha la precedenza.",
  'passi': [(1, "Uno. Freccia, retromarcia, e prima di muoverti guarda bene dietro. Sta passando un'auto: aspetta che sia passata.", ('1', "Freccia, guarda dietro, aspetta", 'chi passa ha la precedenza')),
            (2, "Due. Ora indietro piano e dritto, finché il muso è uscito dal posto. Poi gira il volante a destra, senza arrivare a fine corsa, e continua indietro finché l'auto è nel senso di marcia.", ('2', 'Indietro dritto, poi volante a destra', "finché sei nel senso di marcia")),
            (3, "Tre. Ruote dritte, prima, e riparti nella tua corsia.", ('3', 'Ruote dritte e riparti', 'nella tua corsia'))],
  'specchi': {'passo': 2, 'frac': 0.35, 'coni': ['dx', 'sx'], 'cieco': False,
              'card': ('GUARDA DIETRO E NEGLI SPECCHIETTI', 'a passo d\'uomo, centimetro per centimetro'),
              'testo': "In retromarcia guarda dietro e in tutti e due gli specchietti, e vai a passo d'uomo. Uscendo dalla spina di pesce vedi poco chi arriva, quindi esci centimetro per centimetro."},
  'errori': "Ripassiamo: freccia, guarda dietro, aspetta chi passa, indietro dritto, volante a destra, e riparti.",
  'etichetta': 'RIPASSO VELOCE', 'traffico_passo1': True},
]
FINALE = ("Ricapitoliamo. Parcheggio a S: affiancati, retromarcia, quarantacinque gradi, poi volante a sinistra. A pettine: in retromarcia è più preciso, in avanti serve spazio. "
          "Se entri storto, avanti, raddrizza e riprova. A spina di pesce: entri in avanti ed esci in retromarcia, dando la precedenza. "
          "Quando esci, freccia, angolo cieco e precedenza a chi passa. E in tutti: piano, specchietti e freccia. Salva questo video e riguardalo prima dell'esame.")
RIEPILOGO = [('PARCHEGGIO A S', 'affiancati · retro · 45° · volante a sinistra'), ('PETTINE IN RETRO', 'il più preciso · esci in avanti'),
             ('PETTINE IN AVANTI', 'parti larga · serve spazio'), ('SE ENTRI STORTO', 'avanti · raddrizza · riprova'),
             ('SPINA DI PESCE', 'entri in avanti · esci in retro dando precedenza'), ('USCIRE', 'freccia · angolo cieco · precedenza a chi passa')]

# ---------------------------------------------------------------- disegno HUD
F_BIG, F_MED, F_SM, F_XS = P.F_BIG, P.F_MED, P.F_SM, P.F_XS
def titolo_sezione(d, k, n, nome, tot=4):
    a = int(255 * k)
    d.rectangle([0, H / 2 - 150, W, H / 2 + 150], fill=(8, 20, 40, int(200 * k)))
    d.text((W / 2, H / 2 - 60), f'{n} / {tot}', font=F_MED, fill=GIALLO + (a,), anchor='mm')
    fn = P.font(110, 900)
    while d.textlength(nome, font=fn) > W - 160: fn = P.font(fn.size - 6, 900)
    d.text((W / 2, H / 2 + 40), nome, font=fn, fill=(255, 255, 255, a), anchor='mm')

def etichetta_errore(d, k, testo='ERRORI DA EVITARE', col=(214, 64, 69)):
    a = int(255 * k); w = d.textlength(testo, font=F_MED) + 80
    d.rounded_rectangle([40, 36, 40 + w, 130], 24, fill=col + (a,)); d.text((40 + w / 2, 83), testo, font=F_MED, fill=(255, 255, 255, a), anchor='mm')

def card_specchio(d, t, tit, sub):
    """come card_passo, ma con l'icona di uno specchietto al posto del numero"""
    k = P.ease(t / 0.45); x0 = 40 - (1 - k) * 900
    tw = max(d.textlength(tit, font=F_MED), d.textlength(sub, font=F_SM)) + 210
    d.rounded_rectangle([x0, 36, x0 + tw, 200], 26, fill=(255, 255, 255, 238))
    d.rounded_rectangle([x0 + 22, 58, x0 + 142, 178], 22, fill=BLU)
    d.rounded_rectangle([x0 + 40, 86, x0 + 124, 146], 18, fill=GIALLO)            # specchietto
    d.rounded_rectangle([x0 + 50, 95, x0 + 114, 137], 12, fill=(120, 170, 220))
    d.line([x0 + 82, 146, x0 + 82, 166], fill=GIALLO, width=10)
    d.text((x0 + 170, 70), tit, font=F_MED, fill=SCURO)
    d.text((x0 + 170, 140), sub, font=F_SM, fill=(70, 78, 92))

def punto_specchio(x, y, th, lato):
    """specchietto: 1.78 m davanti all'asse posteriore, appena fuori dalla carrozzeria (lato 'dx' o 'sx')"""
    s = -1 if lato == 'dx' else 1; a, b = 1.78, s * (LA / 2 + 0.12)
    return x + a * math.cos(th) - b * math.sin(th), y + a * math.sin(th) + b * math.cos(th)

def disegna_cono(d, posa, lato, k):
    x, y, th = posa[:3]
    if lato == 'guarda_sx':                               # sguardo del conducente verso sinistra (non uno specchietto)
        ox, oy = x + 1.3 * math.cos(th) - 0.35 * math.sin(th), y + 1.3 * math.sin(th) + 0.35 * math.cos(th)
        pts = [P.w2s(ox, oy)] + [P.w2s(ox + 6.5 * math.cos(th + math.pi / 2 + a), oy + 6.5 * math.sin(th + math.pi / 2 + a)) for a in (-0.32, 0.32)]
        d.polygon(pts, fill=(255, 210, 60, int(95 * k)), outline=(255, 210, 60, int(220 * k))); return
    mx, my = punto_specchio(x, y, th, lato); s = -1 if lato == 'dx' else 1
    pts = [P.w2s(mx, my)]
    for ang in (s * 0.10, s * 0.42):                      # il cono guarda indietro e un po' in fuori
        a = th + math.pi - ang; pts.append(P.w2s(mx + 7.0 * math.cos(a), my + 7.0 * math.sin(a)))
    d.polygon(pts, fill=(255, 210, 60, int(95 * k)), outline=(255, 210, 60, int(220 * k)))
    px, py = pts[0]; d.ellipse([px - 12, py - 12, px + 12, py + 12], fill=(255, 210, 60, int(255 * k)))

def disegna_cieco(d, posa, k, t):
    """angolo cieco a sinistra: zona accanto all'auto, poco dietro lo specchietto, che lo specchietto non copre"""
    x, y, th = posa[:3]; c, s = math.cos(th), math.sin(th)
    def w(a, b): return P.w2s(x + a * c - b * s, y + a * s + b * c)
    q = [w(1.7, LA / 2 + 0.6), w(-0.6, LA / 2 + 1.25), w(-0.6, LA / 2 + 3.2), w(1.7, LA / 2 + 3.2)]
    al = 0.6 + 0.4 * math.sin(t * 5)
    d.polygon(q, fill=(230, 50, 60, int(110 * k * al)), outline=(255, 90, 90, int(230 * k)))
    cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
    d.text((cx, cy), 'ANGOLO CIECO', font=F_SM, fill=(255, 255, 255, int(255 * k)), anchor='mm', stroke_width=4, stroke_fill=(120, 0, 0, int(255 * k)))

def disegna_x(d, punto, k, t):
    px, py = P.w2s(*punto); r = 46 + 6 * math.sin(t * 8)
    d.ellipse([px - r, py - r, px + r, py + r], fill=(230, 40, 50, int(200 * k)), outline=(255, 255, 255, int(255 * k)), width=6)
    e = r * 0.45
    d.line([px - e, py - e, px + e, py + e], fill=(255, 255, 255, int(255 * k)), width=10); d.line([px - e, py + e, px + e, py - e], fill=(255, 255, 255, int(255 * k)), width=10)

# ---------------------------------------------------------------- montaggio
def main(out, senza_voce):
    # geometrie + controlli (tutte le manovre corrette: margine 15 cm dalle auto, dentro la corsia, cordolo)
    gS, statS, xA, xB = manovra_s(); gR, statR = manovra_pettine_retro(); gF, statF = manovra_pettine_avanti(); g45, stat45 = manovra_spina()
    for nome, g, st, kw in (('S', gS, statS, {}), ('R90', gR, statR, {'bordo_alto': 11.4, 'bordo_basso': 0.1}),
                            ('F90', gF, statF, {'bordo_alto': 11.4, 'bordo_basso': 0.1}), ('F45', g45, stat45, {'bordo_alto': 11.4})):
        ok, msg = controlla(g, st, **kw); print('controllo', nome, msg)
        if not ok: raise SystemExit(f'MANOVRA {nome} NON VALIDA: {msg}')
    urti, min_y = P.controlla({p: [(pts, k) for pts, k, _ in segs] for p, segs in gS.items()}, xA, xB)
    print('controllo S (lungo_parcheggio_s): urti', len(urti), 'cordolo min', round(min_y, 2), 'm')
    if urti or min_y < 0.15: raise SystemExit('PARCHEGGIO A S NON VALIDO')
    gES = manovra_uscita_s(gS, statS); gEP = manovra_uscita_pettine(gR, statR)
    gC = manovra_correzione(statR); gEF = manovra_uscita_spina(g45, stat45)
    for nome, g, st, kw in (('ES', gES, statS, {}), ('EP', gEP, statR, {'bordo_alto': 11.4}),
                            ('CORR', gC, statR, {'bordo_alto': 11.4, 'bordo_basso': 0.1}), ('EF45', gEF, stat45, {'bordo_alto': 11.4})):
        ok, msg = controlla(g, st, **kw); print('controllo', nome, msg)
        if not ok: raise SystemExit(f'MANOVRA {nome} NON VALIDA: {msg}')
    # errori animati: la traiettoria sbagliata si ferma prima dell'urto, con una X rossa
    eS, eR, (eF, statFx) = errore_s(gS, statS), errore_r90(statR), errore_f90(gF, statF)
    ERR = {'S': eS, 'R90': eR, 'F90': eF}
    # traffico: un'auto blu passa nella corsia mentre noi aspettiamo (deve restare a piu' di 15 cm)
    TRAF = {'EF45': [{'x0': -20.0, 'x1': 20.0, 'y': 8.25, 'col': (40, 90, 170)}],
            'ES': [{'x0': -18.0, 'x1': 22.0, 'y': P.Y_LANE + 0.1, 'col': (40, 90, 170)}]}
    if not traffico_ok(gEF[1][0][0][0], TRAF['EF45']): raise SystemExit('traffico spina: troppo vicino')
    if not traffico_ok(gES[1][0][0][0], TRAF['ES']): raise SystemExit('traffico uscita S: troppo vicino')
    print('controllo traffico ok')
    GEO = {'S': (gS, statS), 'R90': (gR, statR), 'F90': (gF, statF), 'F45': (g45, stat45), 'ES': (gES, statS), 'EP': (gEP, statR),
           'CORR': (gC, statR), 'EF45': (gEF, stat45)}

    # clip: (tipo_clip, sezione, passo, testo)
    clips = [('intro', None, None, INTRO)]
    for i, s in enumerate(SEZIONI):
        clips.append(('titolo', i, None, s['titolo']))
        for p, testo, card in s['passi']: clips.append(('passo', i, p, testo))
        if s.get('specchi'): clips.append(('specchi', i, None, s['specchi']['testo']))
        if s.get('errori'): clips.append(('errori', i, None, s['errori']))
    clips.append(('finale', None, None, FINALE))
    testi = [c[3] for c in clips]
    if senza_voce: voci = [(None, len(t.split()) / 2.55) for t in testi]
    else:
        from voce import tts_molti; voci = tts_molti(testi)
    tl, t = [], 0.4
    for c, (wav, dur) in zip(clips, voci):
        lun = dur + (1.4 if c[0] in ('titolo', 'errori', 'specchi') else 1.1)
        if c[0] == 'errori': lun = max(lun, 8.0 if SEZIONI[c[1]].get('errore_anim') or SEZIONI[c[1]].get('traffico_errori') else 7.0)
        if c[0] == 'passo' and SEZIONI[c[1]].get('traffico_passo1') and c[2] == 1: lun = max(lun, 7.5)
        if c[0] == 'finale': lun = max(lun, 1.0 + len(RIEPILOGO) * 2.6 + 2.0)
        tl.append({'tipo': c[0], 'sez': c[1], 'passo': c[2], 't0': t, 't1': t + lun, 'wav': wav}); t += lun
    fine = t + 1.5
    print('durata', round(fine, 1), 's =', round(fine / 60, 2), 'min')
    if TEMPI:
        import json
        cap = [{'t': 0, 'titolo': 'Cosa vedrai'}] + [{'t': round(c['t0'], 1), 'titolo': SEZIONI[c['sez']]['nome'].capitalize().replace(' a s', ' a S')} for c in tl if c['tipo'] == 'titolo'] + \
              [{'t': round(c['t0'], 1), 'titolo': 'Ripasso finale'} for c in tl if c['tipo'] == 'finale']
        json.dump({'durata': round(fine, 1), 'capitoli': cap}, open(TEMPI, 'w'), ensure_ascii=False, indent=1)
    if SOLO: return

    # sfondi per sezione (camera diversa)
    CAM = {'S': (None, 12.1), 'ES': (None, 12.1), 'R90': (1.5, 13.0), 'EP': (3.5, 13.0), 'CORR': (1.0, 13.0), 'F90': (0.5, 13.0), 'F45': (-1.0, 13.0), 'EF45': (0.0, 13.0)}
    sfondi = {}
    def fai_sfondo(tp, statici):
        P.X_MID = (xA + xB) / 2 + 1.2 if tp in ('S', 'ES') else CAM[tp][0]; P.Y_TOP = CAM[tp][1]
        base = P.sfondo().convert('RGBA') if tp in ('S', 'ES') else sfondo_parcheggio(45 if tp in ('F45', 'EF45') else 90)
        if tp in ('S', 'ES'):
            for x, y, th, col in statici: P.incolla_auto(base, P.auto_sprite(col), x - C, y, th)
        else: auto_ferme(base, statici)
        return (base, P.X_MID, P.Y_TOP)
    for s in SEZIONI: sfondi[s['tipo']] = fai_sfondo(s['tipo'], GEO[s['tipo']][1])
    sfondi['F90x'] = fai_sfondo('F90', statFx)
    # hook: nell'intro un'auto parcheggia gia' a pettine in retromarcia dietro al titolo
    P.X_MID, P.Y_TOP = 0.0, 13.0; intro_bg = sfondo_parcheggio(90); auto_ferme(intro_bg, statR)
    intro_segs = [s for p in sorted(gR) for s in gR[p]]

    T_F = 1.0
    def posa_segs(segs, u, durata):
        nf = sum(1 for s in segs if s[1] == 'f'); tm = max(0.5, durata - nf * T_F)
        lun = [abs(math.dist(s[0][0][:2], s[0][-1][:2])) + 0.3 * abs(s[0][0][2] - s[0][-1][2]) * 4 + 0.01 for s in segs if s[1] == 'm']
        tot = sum(lun) or 1; i_m = 0; ult = segs[0][0][0], segs[0][2]
        for pts, k, retro in segs:
            dd = T_F if k == 'f' else tm * lun[i_m] / tot
            if u < dd:
                fr = u / dd if k == 'f' else P.ease(u / dd); return pts[int(fr * (len(pts) - 1))], retro
            u -= dd; ult = (pts[-1], retro)
            if k == 'm': i_m += 1
        return ult

    def stato(c, tt):
        """posa (x,y,th,sterzo), retro per la sezione della clip c"""
        sez = SEZIONI[c['sez']]; tp = sez['tipo']; g = GEO[tp][0]; passi = sorted(g)
        if c['tipo'] == 'titolo': return g[passi[0]][0][0][0], False
        if c['tipo'] == 'specchi':
            sp = sez['specchi']; return posa_segs(g[sp['passo']], sp['frac'] * 100.0, 100.0)
        if c['tipo'] == 'errori':
            u = tt - c['t0'] - 0.3; dur = c['t1'] - c['t0'] - 2.2
            if tp in ERR: return posa_segs(ERR[tp][0], max(0, u), dur)
            if sez.get('traffico_errori'): return g[1][0][0][0], False          # resta fermo: aspetta che passi
            tutti = [s for p in passi for s in g[p]]; return posa_segs(tutti, max(0, u), dur + 1.2)
        p = c['passo']; m0 = c['t0'] + (0.2 if p > 1 else -0.2); m1 = c['t1'] - (0.5 if p > 1 else 1.2)
        if sez.get('traffico_passo1') and p == 1: return g[1][0][0][0], True     # in retromarcia, fermo: aspetta
        return posa_segs(g[p], max(0, tt - m0), m1 - m0)

    def traffico(c):
        sez = SEZIONI[c['sez']]
        if c['tipo'] == 'errori' and sez.get('traffico_errori'): return TRAF[sez['tipo']], c['t0'] + 0.8, c['t1'] - 1.0
        if c['tipo'] == 'passo' and c['passo'] == 1 and sez.get('traffico_passo1'): return TRAF[sez['tipo']], c['t0'] + 0.5, c['t1'] - 0.8
        return None

    # audio
    MIX, MIXN = out + '.mix.wav', out + '.mixn.wav'
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    for c in tl:
        if c['wav']: metti(c['t0'] + (0.5 if c['tipo'] in ('titolo',) else 0.15), P.leggi_wav(c['wav']))
        if c['tipo'] in ('titolo', 'finale', 'errori', 'specchi'): metti(c['t0'] - 0.2, P.whoosh(), 0.5)
        if c['tipo'] == 'passo' and c['passo'] > 1: metti(c['t0'] - 0.1, P.whoosh(), 0.3)
    for c in tl:
        if c['tipo'] == 'passo':
            for tt in np.arange(c['t0'] + 0.5, c['t1'], 0.75): metti(tt, P.click(), 0.35)
        if c['tipo'] == 'errori': metti(c['t0'] - 0.5, P.ding(), 0.6)
        if c['tipo'] == 'errori' and SEZIONI[c['sez']]['tipo'] in ERR: metti(c['t1'] - 2.0, P.tono(220, 0.35, 0.25, 4), 0.8)   # "buzz" dell'errore
    a = np.clip(a, -1, 1)
    with wave.open(MIX, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', MIXN], check=True)

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', MIXN, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(CRF), '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache, scia, scia_sez = {}, [], None
    def sprite(tp, ster, retro, blink, lato=True, col=ROSSO):
        key = (col, round(math.degrees(ster)), retro, blink and lato)
        if key not in cache: cache[key] = P.auto_sprite(col, ster, retro, freccia=lato if blink else False)
        return cache[key]
    for fr in range(int(fine * FPS)):
        tt = fr / FPS
        c = next((c for c in tl if c['t0'] <= tt < c['t1']), tl[-1] if tt >= tl[-1]['t0'] else tl[0])
        if c['tipo'] in ('intro', 'finale'):
            P.X_MID, P.Y_TOP = 0.0, 13.0; frm = intro_bg.copy()
            if c['tipo'] == 'intro':     # hook visivo: la manovra completa scorre dietro al titolo
                (x, y, th, ster), retro = posa_segs(intro_segs, max(0, tt - 0.3), c['t1'] - c['t0'] - 1.5)
                P.incolla_auto(frm, sprite('R90', ster, retro, False), x, y, th)
            ov = Image.new('RGBA', (W, H), (8, 20, 40, 120 if c['tipo'] == 'intro' else 150)); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            k = P.ease((tt - c['t0']) / 0.5)
            if c['tipo'] == 'intro':
                d.rounded_rectangle([W / 2 - 720, 300, W / 2 + 720, 470], 34, fill=GIALLO + (int(255 * k),))
                d.text((W / 2, 385), 'TUTTI I PARCHEGGI', font=F_BIG, fill=SCURO + (int(255 * k),), anchor='mm')
                d.text((W / 2, 560), 'spiegati dall\'alto, passo per passo', font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm')
                nomi = ['A S', 'PETTINE', 'SPINA DI PESCE', 'USCITE']
                for j, n in enumerate(nomi):
                    kk = P.ease((tt - c['t0'] - 1.0 - j * 0.5) / 0.4)
                    x = W / 2 + (j - 1.5) * 430
                    d.rounded_rectangle([x - 200, 680, x + 200, 760], 20, fill=(11, 95, 176, int(240 * kk)))
                    d.text((x, 720), n, font=F_XS, fill=(255, 255, 255, int(255 * kk)), anchor='mm')
            else:
                d.text((W / 2, 120), 'RIPASSO', font=F_BIG, fill=GIALLO + (int(255 * k),), anchor='mm')
                for j, (n, s) in enumerate(RIEPILOGO):
                    kk = P.ease((tt - c['t0'] - 1.0 - j * 2.6) / 0.4); y = 210 + j * 134
                    d.rounded_rectangle([200, y, W - 200, y + 118], 24, fill=(255, 255, 255, int(235 * kk)))
                    d.text((250, y + 14), n, font=F_MED, fill=BLU + (int(255 * kk),)); d.text((250, y + 90), s, font=F_SM, fill=SCURO + (int(255 * kk),), anchor='lm')
            P.logo(d); ff.stdin.write(frm.convert('RGB').tobytes()); continue
        sez = SEZIONI[c['sez']]; tp = sez['tipo']
        bg_key = 'F90x' if (tp == 'F90' and c['tipo'] == 'errori') else tp
        base, P.X_MID, P.Y_TOP = sfondi[bg_key]
        if scia_sez != (c['sez'], c['tipo'] == 'errori'): scia, scia_sez = [], (c['sez'], c['tipo'] == 'errori')
        (x, y, th, ster), retro = stato(c, tt)
        frm = base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        errore = c['tipo'] == 'errori' and tp in ERR
        if c['tipo'] in ('passo', 'errori') and (c['tipo'] == 'errori' or c['passo'] >= 2 or tp != 'S'):
            cxy = (x + C * math.cos(th), y + C * math.sin(th))
            if not scia or math.dist(scia[-1], cxy) > 0.25: scia.append(cxy)
            for sx, sy in scia:
                px, py = P.w2s(sx, sy); d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(255, 90, 90, 190) if errore else (255, 198, 41, 170))
        tr = traffico(c)
        if tr:
            cars, ta, tb = tr
            for car in cars:
                u = min(1.0, max(0.0, (tt - ta) / (tb - ta)))
                xx = car['x0'] + (car['x1'] - car['x0']) * u
                P.incolla_auto(frm, sprite(tp, 0.0, False, False, col=car['col']), xx, car['y'], 0.0)
        blink = c['tipo'] in ('passo', 'specchi') and (tt * 1.333) % 1 < 0.5
        DMs = max(abs(s[0][-1][3]) for segs in GEO[tp][0].values() for s in segs) or 1
        P.incolla_auto(frm, sprite(tp, ster, retro, blink, sez.get('freccia', True)), x, y, th); d = ImageDraw.Draw(frm, 'RGBA')
        if c['tipo'] == 'titolo':
            k = P.ease((tt - c['t0']) / 0.5) * (1 - P.ease((tt - c['t1'] + 0.6) / 0.6))
            titolo_sezione(d, k, c['sez'] + 1, sez['nome'], len(SEZIONI))
        elif c['tipo'] == 'passo':
            card = next(cd for p, _, cd in sez['passi'] if p == c['passo'])
            P.card_passo(d, tt - c['t0'], card)
            r = ster / DMs
            parziale = tp in ('F45', 'EF45')
            P.volante(d, W - 140, 140, r * math.pi * 1.5, ('A DESTRA' if parziale else 'TUTTO A DESTRA') if r < -0.9 else 'A DESTRA' if r < -0.2 else
                      ('A SINISTRA' if parziale else 'TUTTO A SINISTRA') if r > 0.9 else 'A SINISTRA' if r > 0.2 else 'DRITTO')
            P.marcia(d, retro)
        elif c['tipo'] == 'specchi':
            sp = sez['specchi']; k = P.ease((tt - c['t0'] - 0.3) / 0.6)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); do = ImageDraw.Draw(ov)      # strato a parte: trasparenza vera
            for lato in sp['coni']: disegna_cono(do, (x, y, th), lato, k)
            if sp.get('cieco'): disegna_cieco(do, (x, y, th), P.ease((tt - c['t0'] - 2.5) / 0.6), tt)
            frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            card_specchio(d, tt - c['t0'], *sp['card'])
        else:
            etichetta_errore(d, P.ease((tt - c['t0']) / 0.4), sez.get('etichetta', 'ERRORI DA EVITARE'),
                             (11, 95, 176) if sez.get('etichetta') else (214, 64, 69))
            if errore and tt > c['t1'] - 2.0:
                disegna_x(d, ERR[tp][1], P.ease((tt - c['t1'] + 2.0) / 0.3), tt)
            if tr and sez.get('traffico_errori'):
                kk = P.ease((tt - c['t0'] - 0.8) / 0.4)
                d.rounded_rectangle([W / 2 - 230, H - 190, W / 2 + 230, H - 110], 22, fill=(214, 64, 69, int(235 * kk)))
                d.text((W / 2, H - 150), 'ASPETTA', font=F_MED, fill=(255, 255, 255, int(255 * kk)), anchor='mm')
        P.logo(d)
        ff.stdin.write(frm.convert('RGB').tobytes())
    ff.stdin.close(); ff.wait()
    for x in (MIX, MIXN):
        if os.path.exists(x): os.remove(x)
    try:
        from lungo_quiz_cartelli import normalizza; normalizza(out)
    except Exception as e: print('normalizza:', e)
    print('ok', out)

TEMPI, CRF, SOLO = None, 23, False
if __name__ == '__main__':
    TEMPI = sys.argv[sys.argv.index('--tempi') + 1] if '--tempi' in sys.argv else None
    if '--crf' in sys.argv: CRF = int(sys.argv[sys.argv.index('--crf') + 1])
    SOLO = '--solo-controlli' in sys.argv
    main(sys.argv[1], '--senza-voce' in sys.argv)
