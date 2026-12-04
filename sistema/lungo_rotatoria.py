"""Guidiamo - ROTATORIA vista dall'alto (16:9, 1920x1080, 30 fps): precedenza con e senza DARE PRECEDENZA, uscite con la freccia,
errori. Stessi sprite e stile di lungo_parcheggio_s.py. Le auto seguono il modello a bicicletta (pure pursuit su asse posteriore,
sterzo massimo come il parcheggio) e ogni scena passa il controllo: nessun urto tra auto con margine 15 cm, cordoli/isole a piu' di
15 cm, mai a cavallo della mezzeria sui bracci. Circolazione antioraria (Italia, guida a destra).
Uso: python3 lungo_rotatoria.py out.mp4 [--senza-voce] [--tempi tempi.json] [--solo-controlli] [--crf 20] [--fotogrammi dir]
Regole nel copione: solo quelle verificate sui quiz ministeriali (vedi FONTI)."""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as LP
import segnali as SG
from lungo_parcheggio_s import font, ease, whoosh, ding, click, leggi_wav, BLU, GIALLO, BIANCO, SCURO, ROSSO

W, H, FPS, SR = 1920, 1080, 30, 44100
PPM = 26.0
LP.PPM = PPM                                   # sprite delle auto in scala con questa vista
RI, RO = 8.0, 14.5                             # isola centrale e bordo esterno dell'anello (m)
RC = 11.25                                     # centro della corsia dell'anello
LANE = 2.4                                     # distanza del centro corsia dall'asse del braccio
HW = 4.0                                       # mezza larghezza del braccio
APEX = 25.0                                    # punta dell'isola spartitraffico
L_PASSO, DMAX = LP.PASSO, math.atan(LP.PASSO / 4.0)
LUN, LAR, C_OFF = LP.LUN, LP.LAR, LP.C_OFF
ARMS = {'O': 180, 'S': 270, 'E': 0, 'N': 90}  # ordine antiorario partendo da ovest
RES, X0, Y0, NX, NY = 0.05, -62.0, -42.0, 2480, 1680
MARGINE = 0.15
VERDE = (29, 154, 78)
F_MED, F_SM, F_XS = font(52, 800), font(36, 700), font(28, 600)

FONTI = ['norme-di-circolazione/incroci-circolazione-rotatoria/0,1,2,3,4,6,7,8,9', 'norme-di-circolazione/obbligo-precedenza/7',
         'segnali-obbligo/rotatoria/0,2', 'luci-dispositivi-acustici/utilizzo-degli-indicatori-direzione/2',
         'norme-di-circolazione/svolte-cambi-direzioni/0', 'norme-di-circolazione/svolta-carreggiata-doppio-senso/2',
         'MIT 13/10/2026: nuovo Codice approvato in Consiglio dei ministri (non in vigore)']

def u(a): a = math.radians(a); return math.cos(a), math.sin(a)

# ---------------- strada: maschera percorribile e distanza dai cordoli ----------------
def costruisci_maschera():
    xs = X0 + (np.arange(NX) + 0.5) * RES; ys = Y0 + (np.arange(NY) + 0.5) * RES
    X, Y = np.meshgrid(xs, ys); r = np.hypot(X, Y)
    m = r < RO
    for a in ARMS.values():
        ux, uy = u(a); d = X * ux + Y * uy; lat = -X * uy + Y * ux
        m |= (d > 0) & (np.abs(lat) < HW)
    # raccordi tra bracci e anello (chiusura morfologica con raggio 6 m, fatta con le distanze)
    rr = 6.0
    fuori = ndimage.distance_transform_edt(~m) * RES
    dil = fuori < rr
    dentro = ndimage.distance_transform_edt(dil) * RES
    m = dentro >= rr
    m &= ~(r < RI)
    for a in ARMS.values():                    # isole spartitraffico a triangolo
        ux, uy = u(a); d = X * ux + Y * uy; lat = -X * uy + Y * ux
        base, hb = RO + 1.0, 0.9
        k = np.clip((APEX - d) / (APEX - base), 0, 1)
        m &= ~((d > base) & (d < APEX) & (np.abs(lat) < hb * k))
    sd = ndimage.distance_transform_edt(m) * RES - ndimage.distance_transform_edt(~m) * RES
    return m, sd

def campiona(sd, px, py):
    """distanza (m) dal cordolo piu' vicino nei punti dati (bilineare); positiva = sulla strada"""
    fx = (np.asarray(px) - X0) / RES - 0.5; fy = (np.asarray(py) - Y0) / RES - 0.5
    return ndimage.map_coordinates(sd, [fy, fx], order=1, mode='nearest')

# ---------------- percorsi ----------------
def bezier(p0, p1, p2, p3, n=120):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3

def riferimento(da, a, giri=0, d_start=70.0, d_end=70.0):
    """polilinea della corsia: braccio 'da' -> anello antiorario -> braccio 'a' (stesso braccio = inversione)"""
    al, be = ARMS[da], ARMS[a]
    ux, uy = u(al); ox, oy = u(al + 90)
    fi_in, fi_out = al + 32, be - 32
    while fi_out <= fi_in + 5: fi_out += 360
    fi_out += 360 * giri
    A = np.array([ux * (RO + 9) + ox * LANE, uy * (RO + 9) + oy * LANE])
    S0 = np.array([ux * d_start + ox * LANE, uy * d_start + oy * LANE])
    E = np.array([RC * math.cos(math.radians(fi_in)), RC * math.sin(math.radians(fi_in))]); te = np.array(u(fi_in + 90))
    pts = [np.linspace(S0, A, 200)]
    pts.append(bezier(A, A + np.array([-ux, -uy]) * 5.0, E - te * 5.0, E)[1:])
    ang = np.linspace(fi_in, fi_out, max(20, int((fi_out - fi_in) * 2)))[1:]
    pts.append(np.stack([RC * np.cos(np.radians(ang)), RC * np.sin(np.radians(ang))], 1))
    bx, by = u(be); qx, qy = u(be - 90)
    X = np.array([RC * math.cos(math.radians(fi_out)), RC * math.sin(math.radians(fi_out))]); tx = np.array(u(fi_out + 90))
    B = np.array([bx * (RO + 9) + qx * LANE, by * (RO + 9) + qy * LANE]); F = np.array([bx * d_end + qx * LANE, by * d_end + qy * LANE])
    pts.append(bezier(X, X + tx * 5.0, B - np.array([bx, by]) * 5.0, B)[1:])
    pts.append(np.linspace(B, F, 200)[1:])
    return np.concatenate(pts), (fi_in, fi_out)

def anello(fi0, fi1):
    """solo anello, per auto gia' dentro: da angolo fi0 a fi1 (antiorario), poi esce sul braccio piu' vicino dopo fi1"""
    ang = np.linspace(fi0, fi1, int((fi1 - fi0) * 2) + 2)
    return np.stack([RC * np.cos(np.radians(ang)), RC * np.sin(np.radians(ang))], 1)

def insegui(ref, ld=4.5, ds=0.05):
    """modello a bicicletta (asse posteriore) che segue la polilinea con pure pursuit; sterzo limitato a DMAX"""
    seg = np.diff(ref, axis=0); cum = np.concatenate([[0], np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))])
    x, y = ref[0]; th = math.atan2(*(ref[min(len(ref) - 1, 5)] - ref[0])[::-1])
    out, i0, s = [], 0, 0.0
    while True:
        dd = np.hypot(ref[i0:i0 + 400, 0] - x, ref[i0:i0 + 400, 1] - y); i0 += int(np.argmin(dd))
        if cum[i0] >= cum[-1] - 0.5: break
        j = int(np.searchsorted(cum, cum[i0] + ld)); j = min(j, len(ref) - 1)
        tx, ty = ref[j]; al = math.atan2(ty - y, tx - x) - th; al = math.atan2(math.sin(al), math.cos(al))
        de = max(-DMAX, min(DMAX, math.atan2(2 * L_PASSO * math.sin(al), ld)))
        out.append((x, y, th, de, s))
        x += ds * math.cos(th); y += ds * math.sin(th); th += ds * math.tan(de) / L_PASSO; s += ds
    return np.array(out)

def profilo_v(traj, vmax=8.0, alat=2.2, acc=1.8, dec=2.5):
    """velocita' ammessa per ogni punto: limite in curva (sterzo -> curvatura) + accelerazione/decelerazione"""
    k = np.abs(np.tan(traj[:, 3])) / L_PASSO
    v = np.minimum(vmax, np.sqrt(alat / np.maximum(k, 1e-4)))
    ds = 0.05
    for i in range(1, len(v)): v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * acc * ds))
    for i in range(len(v) - 2, -1, -1): v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * dec * ds))
    return v

class Auto:
    def __init__(self, nome, col, ref, s0=0.0, v0=None, t_partenza=0.0, vmax=8.0, freccia=None):
        self.nome, self.col = nome, col
        self.traj = insegui(ref); self.vlim = profilo_v(self.traj, vmax)
        self.s = s0; self.v = self.vlim[self.idx()] if v0 is None else v0
        self.t_partenza, self.stop, self.attesa = t_partenza, None, None
        self.freccia = freccia or []           # lista di (s_da, s_a, 'dx'|'sx')
        self.fermo_da = None
    def idx(self): return min(len(self.traj) - 1, int(self.s / 0.05))
    def posa(self): x, y, th, de, _ = self.traj[self.idx()]; return x, y, th, de
    def passo(self, t, dt, mondo):
        if t < self.t_partenza: return
        i = self.idx(); vt = self.vlim[i]
        if self.stop is not None and self.s < self.stop and not self.attesa(t, mondo):
            vt = min(vt, math.sqrt(max(0.0, 2 * 2.5 * (self.stop - self.s) - 0.01)))
        a = 1.8 if vt > self.v else -3.0
        self.v = max(0.0, min(vt, self.v + a * dt)) if vt > self.v else max(vt, self.v + a * dt)
        prima = self.s
        self.s = min(self.s + self.v * dt, (len(self.traj) - 1) * 0.05)
        if self.stop is not None and prima <= self.stop < self.s and not self.attesa(t, mondo): self.s, self.v = self.stop, 0.0
    def lampeggia(self):
        return next((lato for a, b, lato in self.freccia if a <= self.s <= b), None)

def s_angolo(auto, fi, da=0.0):
    """prima ascissa curvilinea, dopo 'da', in cui il centro auto passa l'angolo fi (gradi) sull'anello"""
    tr = auto.traj; cx = tr[:, 0] + C_OFF * np.cos(tr[:, 2]); cy = tr[:, 1] + C_OFF * np.sin(tr[:, 2])
    r = np.hypot(cx, cy); ang = np.degrees(np.unwrap(np.arctan2(cy, cx)))
    ok = np.where((tr[:, 4] >= da) & (r < RO + 1) & (np.abs(((ang - fi + 180) % 360) - 180) < 2.5))[0]
    return float(tr[ok[0], 4]) if len(ok) else None

def s_distanza(auto, d, braccio):
    """ascissa in cui il muso entra a distanza d dal centro lungo il braccio (per le linee di arresto)"""
    tr = auto.traj; fx = tr[:, 0] + (LUN - LP.SBALZO_P) * np.cos(tr[:, 2]); fy = tr[:, 1] + (LUN - LP.SBALZO_P) * np.sin(tr[:, 2])
    ux, uy = u(ARMS[braccio]); dd = fx * ux + fy * uy
    ok = np.where(dd <= d)[0]; return float(tr[ok[0], 4])

# ---------------- controlli ----------------
def poligono(x, y, th, extra=0.0): return LP.angoli(x, y, th, extra)

def perimetro(x, y, th, n=8):
    p = poligono(x, y, th); out = []
    for i in range(4):
        a, b = np.array(p[i]), np.array(p[(i + 1) % 4])
        for k in range(n): out.append(a + (b - a) * k / n)
    return np.array(out)

def controlla_scena(sc, sd):
    errori, min_c, min_a = [], 99.0, 99.0
    for f, stati in enumerate(sc['stati']):
        for (x, y, th, de, _, _) in stati.values():
            pp = perimetro(x, y, th); c = float(np.min(campiona(sd, pp[:, 0], pp[:, 1]))); min_c = min(min_c, c)
            if c < MARGINE: errori.append((f, 'cordolo', round(c, 2)))
            cx, cy = x + C_OFF * math.cos(th), y + C_OFF * math.sin(th)
            for a in ARMS.values():             # mezzeria: sui bracci oltre l'isola spartitraffico, tutta l'auto da un lato
                ux, uy = u(a); d = cx * ux + cy * uy; lat_c = -cx * uy + cy * ux
                if d > APEX - 1 and abs(lat_c) < HW + 1:
                    lats = [-px * uy + py * ux for px, py in poligono(x, y, th)]
                    if min(lats) * max(lats) < 0 or min(abs(v) for v in lats) < 0.1: errori.append((f, 'mezzeria', a))
        nomi = list(stati)
        for i in range(len(nomi)):
            for j in range(i + 1, len(nomi)):
                a, b = stati[nomi[i]], stati[nomi[j]]
                pa, pb = poligono(a[0], a[1], a[2], MARGINE / 2), poligono(b[0], b[1], b[2], MARGINE / 2)
                dist = math.dist((a[0], a[1]), (b[0], b[1])); min_a = min(min_a, dist)
                if dist < 8 and LP.sat(pa, pb): errori.append((f, 'urto', nomi[i], nomi[j]))
    return errori, min_c

# ---------------- scene ----------------
TESTI, SCENE = [], []
def scena(testo, crea, card=None, sfondo='precedenza', extra=None, dopo=1.2):
    TESTI.append(testo); SCENE.append(dict(crea=crea, card=card, sfondo=sfondo, extra=extra or {}, dopo=dopo))

ROSSA, BLU_A, BIANCA, GRIGIA, VERDE_A = ROSSO, (64, 120, 196), (238, 238, 232), (120, 124, 132), (60, 150, 90)

def anello_da(fi0, giri_extra=0.0, uscita='E'):
    """auto che parte gia' nell'anello all'angolo fi0 ed esce sul braccio indicato"""
    be = ARMS[uscita]; fi_out = be - 32
    while fi_out <= fi0 + 5: fi_out += 360
    fi_out += 360 * giri_extra
    ring = anello(fi0, fi_out)
    bx, by = u(be); qx, qy = u(be - 90)
    X = ring[-1]; tx = np.array(u(fi_out + 90))
    B = np.array([bx * (RO + 9) + qx * LANE, by * (RO + 9) + qy * LANE]); F = np.array([bx * 70 + qx * LANE, by * 70 + qy * LANE])
    return np.concatenate([ring, bezier(X, X + tx * 5.0, B - np.array([bx, by]) * 5.0, B)[1:], np.linspace(B, F, 200)[1:]])

def c_hook(T):          # rossa arriva da ovest e si ferma alla linea, la blu gira
    r = Auto('rossa', ROSSA, riferimento('O', 'E')[0], s0=26.0)
    b = Auto('blu', BLU_A, anello_da(30, uscita='S'), v0=5.0)
    r.stop = s_distanza(r, RO + 0.8, 'O'); r.attesa = lambda t, m: t > T + 99
    return [r, b]

def s_uscita_anello(auto):
    """ascissa in cui il centro auto lascia l'anello (ultima volta che e' a meno di RO dal centro)"""
    tr = auto.traj; cx = tr[:, 0] + C_OFF * np.cos(tr[:, 2]); cy = tr[:, 1] + C_OFF * np.sin(tr[:, 2])
    dentro = np.where(np.hypot(cx, cy) < RO - 1.0)[0]; return float(tr[dentro[-1], 4])

def c_precedenza(T):    # con DARE PRECEDENZA: la rossa aspetta che la blu passi, poi entra e va dritta
    r = Auto('rossa', ROSSA, riferimento('O', 'E')[0], s0=22.0)
    b = Auto('blu', BLU_A, anello_da(60, uscita='S'), v0=5.0)
    sb = s_angolo(b, 245)
    r.stop = s_distanza(r, RO + 0.8, 'O'); r.attesa = lambda t, m: m['blu'].s > sb
    su = s_uscita_anello(r); r.freccia = [(su - 10.0, su + 9.0, 'dx')]
    return [r, b]

def c_destra(T):        # SENZA segnale: precedenza a destra -> chi e' nell'anello cede a chi entra
    r = Auto('rossa', ROSSA, riferimento('O', 'E')[0], s0=22.0)
    b = Auto('blu', BLU_A, anello_da(70, uscita='S'), v0=5.0)
    soglia = s_angolo(r, 255)
    b.stop = s_angolo(b, 148); b.attesa = lambda t, m: m['rossa'].s > soglia
    su = s_uscita_anello(r); r.freccia = [(su - 10.0, su + 9.0, 'dx')]
    return [r, b]

def c_uscita(dest, giri=0):
    def crea(T):
        r = Auto('rossa', ROSSA, riferimento('O', dest, giri)[0], s0=24.0)
        su = s_uscita_anello(r); r.freccia = [(su - 10.0, su + 9.0, 'dx')]
        r.traccia = True
        return [r]
    return crea

def c_traffico(T):      # due auto che entrano con il dare precedenza, senza urti
    r = Auto('rossa', ROSSA, riferimento('O', 'N')[0], s0=20.0)
    b = Auto('blu', BLU_A, anello_da(100, uscita='E'), v0=5.0)
    g = Auto('bianca', BIANCA, riferimento('S', 'O')[0], s0=40.0)
    sb, sb2 = s_angolo(b, 250), s_uscita_anello(b)
    r.stop = s_distanza(r, RO + 0.8, 'O'); r.attesa = lambda t, m: m['blu'].s > sb
    g.stop = s_distanza(g, RO + 0.8, 'S'); g.attesa = lambda t, m: m['blu'].s > sb2 and m['rossa'].s > s_angolo(m['rossa'], 340)
    for a in (r, g, b): su = s_uscita_anello(a); a.freccia = [(su - 10.0, su + 9.0, 'dx')]
    return [r, b, g]

def c_vuota(T): return []

# copione (frasi brevi, numeri scritti come si pronunciano). Prima frase = gancio, niente saluti.
scena("Arrivi alla rotatoria. Dentro c'è già un'auto. Chi passa per primo, tu o lei? Se hai risposto: sempre chi è dentro, all'esame sbagli. "
      "In questo video vediamo la rotatoria dall'alto: chi ha la precedenza, come si esce, che freccia usare e gli errori da evitare.",
      c_hook, None, 'precedenza', {'titolo': ('ROTATORIA', 'chi passa per primo?')})
scena("Partiamo dal cartello. Cerchio blu con tre frecce che girano: è il segnale ROTATORIA. "
      "Ti dice che stai per entrare in un incrocio dove la circolazione è regolata a rotatoria. Si gira in senso antiorario, con l'isola centrale alla tua sinistra.",
      c_hook, ('1', 'Il segnale ROTATORIA', 'incrocio con circolazione rotatoria'), 'precedenza', {'segnale': 'rotatoria'})
scena("Attenzione però: il segnale rotatoria, da solo, non ti obbliga a dare la precedenza a destra e a sinistra. "
      "Chi deve fermarsi lo decide un altro cartello. E qui ci sono due casi.",
      c_hook, ('1', 'Da solo non dà ordini di precedenza', 'serve un altro segnale'), 'precedenza', {'segnale': 'rotatoria', 'x': True})
scena("Primo caso. All'ingresso c'è il triangolo rovesciato, DARE PRECEDENZA, e a terra la striscia di triangoli bianchi. "
      "Allora chi entra deve dare la precedenza a chi sta già girando nell'anello, cioè a chi arriva da sinistra. "
      "Guarda la rossa: rallenta, si ferma sulla striscia di triangoli, lascia passare la blu, e solo dopo entra.",
      c_precedenza, ('2', 'Con DARE PRECEDENZA', 'passa prima chi è già nell\'anello'), 'precedenza', {'segnale': 'precedenza', 'linea': True})
scena("Se devi fermarti, fermati proprio sulla striscia di triangoli, non oltre. E prima di entrare rallenta e guarda bene cosa fanno gli altri: "
      "lo chiede anche il quiz ministeriale.",
      c_precedenza, ('2', 'Fermati sulla striscia', 'a triangoli bianchi'), 'precedenza', {'segnale': 'precedenza', 'linea': True})
scena("Secondo caso, quello che sorprende quasi tutti. All'ingresso non c'è nessun dare precedenza, c'è solo il segnale rotatoria. "
      "Allora vale la regola generale: precedenza a destra.",
      c_destra, ('3', 'SENZA dare precedenza', 'vale la precedenza a destra'), 'destra', {'segnale': 'rotatoria'})
scena("E per chi sta girando nell'anello, chi entra arriva proprio da destra. Quindi, in questo caso, è la blu che è già dentro "
      "a dover dare la precedenza alla rossa che entra. Guarda: la blu rallenta, la rossa entra.",
      c_destra, ('3', 'Chi è dentro cede a chi entra', 'perché arriva da destra'), 'destra', {'segnale': 'rotatoria', 'freccia_destra': True})
scena("Ecco la trappola del quiz. Vero o falso: per entrare in rotatoria bisogna dare sempre la precedenza a chi è già dentro. "
      "Falso. Sempre, no: solo se c'è il segnale dare precedenza. E anche questa: in rotatoria bisogna dare la precedenza a chi viene da sinistra. "
      "Falso anche questa, se il segnale non c'è.",
      c_traffico, ('!', 'La trappola del quiz', '«sempre a chi è dentro» = FALSO'), 'precedenza', {'trappola': True})
scena("Riassumiamo in due righe. Triangolo all'ingresso: passa chi è nell'anello. Nessun triangolo: precedenza a destra, quindi passa chi entra. "
      "Prima di entrare, guarda sempre quale cartello c'è.",
      c_traffico, ('=', 'In due righe', 'guarda sempre il cartello all\'ingresso'), 'precedenza', {'riassunto': True})
scena("Una nota sulle notizie. Il nuovo Codice della Strada è stato approvato dal Consiglio dei ministri il tredici ottobre duemilaventisei, "
      "ma oggi non è ancora in vigore. All'esame e sulla strada valgono le regole che hai appena visto.",
      c_traffico, ('i', 'Nuovo Codice della Strada', 'approvato in CdM, non ancora in vigore'), 'precedenza', {})
scena("Adesso le uscite. Uscire dalla rotatoria è una svolta a destra, e il quiz è chiaro: gli indicatori di direzione si usano ogni volta che si svolta, "
      "e vanno azionati in anticipo. Quindi, prima di uscire, freccia a destra.",
      c_uscita('S'), ('4', 'Per uscire: freccia a destra', 'in anticipo, prima dell\'uscita'), 'precedenza', {'uscita': 'S'})
scena("Prima uscita: è come girare a destra. Entri, metti subito la freccia a destra ed esci.",
      c_uscita('S'), ('4', '1ª uscita', '= girare a destra'), 'precedenza', {'uscita': 'S'})
scena("Seconda uscita: è come andare dritto. Entri, giri fino alla seconda strada, e appena hai passato la prima uscita metti la freccia a destra.",
      c_uscita('E'), ('4', '2ª uscita', '= andare dritto'), 'precedenza', {'uscita': 'E'})
scena("Terza uscita: è come girare a sinistra. Con il segnale rotatoria non tagli mai a sinistra: giri intorno all'isola centrale, "
      "come chiede il quiz, e la freccia a destra arriva solo quando stai per uscire.",
      c_uscita('N'), ('4', '3ª uscita', '= girare a sinistra'), 'precedenza', {'uscita': 'N'})
scena("Quarta uscita: fai il giro completo e torni indietro, sulla strada da cui sei arrivato. Anche qui: freccia a destra prima di uscire.",
      c_uscita('O'), ('4', '4ª uscita', '= tornare indietro'), 'precedenza', {'uscita': 'O'})
scena("Errore numero uno: hai mancato l'uscita. Non fare retromarcia nell'anello: il quiz dice chiaramente che non si può. "
      "Fai un altro giro con calma, ed esci al giro dopo.",
      c_uscita('S', giri=1), ('5', 'Uscita mancata?', 'niente retromarcia: fai un altro giro'), 'precedenza', {'retro': True})
scena("Errore numero due: entrare senza guardare il cartello. Con il dare precedenza ti fermi e aspetti. Senza, la precedenza è a destra. "
      "Errore numero tre: uscire senza freccia. Chi aspetta all'ingresso non sa che stai uscendo, e resta fermo per niente.",
      c_traffico, ('5', 'Gli altri due errori', 'cartello ignorato, uscita senza freccia'), 'precedenza', {})
scena("Ora tocca a te. Dodici domande vere dei quiz ministeriali sulla rotatoria e sulle svolte. Rispondi prima che scada il tempo.",
      c_vuota, None, 'precedenza', {'verso_quiz': True}, dopo=0.6)

# ---------------- simulazione ----------------
def simula(scn, T, maschera_sd):
    auto = scn['crea'](T)
    mondo = {a.nome: a for a in auto}
    stati, n = [], int(T * FPS)
    for f in range(n):
        t = f / FPS
        stati.append({a.nome: (*a.posa(), a.lampeggia(), getattr(a, 'traccia', False)) for a in auto
                      if t >= a.t_partenza and a.s < (len(a.traj) - 2) * 0.05})
        for a in auto: a.passo(t, 1 / FPS, mondo)
    return {'auto': auto, 'stati': stati}

# ---------------- disegno ----------------
def w2s(x, y): return (W / 2 + x * PPM, H / 2 - y * PPM)

def sfondo(sd, variante):
    xs = (np.arange(W) - W / 2) / PPM; ys = (H / 2 - np.arange(H)) / PPM
    X, Y = np.meshgrid(xs, ys); v = campiona(sd, X.ravel(), Y.ravel()).reshape(H, W)
    rng = np.random.default_rng(3)
    erba = np.array([92, 146, 76], np.float32) + rng.normal(0, 6, (H, W, 1)).astype(np.float32)
    erba += (ndimage.gaussian_filter(rng.normal(0, 1, (H // 8, W // 8)), 3).repeat(8, 0).repeat(8, 1)[:H, :W, None] * 30).astype(np.float32)
    asf = np.array([62, 65, 70], np.float32) + rng.normal(0, 6, (H, W, 1)).astype(np.float32)
    cord = np.array([214, 210, 202], np.float32)
    k_as = np.clip((v + 0.02) / 0.05, 0, 1)[..., None]
    k_co = np.clip((v + 0.40) / 0.05, 0, 1)[..., None] * (1 - k_as)
    img = erba * (1 - k_as - k_co) + asf * k_as + cord * k_co
    linea = ((v > 0.25) & (v < 0.40))[..., None]                       # striscia bianca di bordo lungo tutti i cordoli
    img = np.where(linea, np.array([236, 236, 230], np.float32), img)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
    # mezzeria tratteggiata sui bracci (oltre la punta dell'isola spartitraffico)
    for a in ARMS.values():
        ux, uy = u(a); dd = APEX + 0.5
        while dd < 70:
            p0, p1 = w2s(ux * dd, uy * dd), w2s(ux * (dd + 3), uy * (dd + 3))
            d.line([p0, p1], fill=(240, 240, 235), width=5); dd += 7.5
    if variante == 'precedenza':        # linea di arresto a triangoli (dare precedenza) su ogni ingresso
        for a in ARMS.values():
            ux, uy = u(a); ox, oy = u(a + 90); dd = RO + 1.2
            lat = 1.1
            while lat < HW - 0.4:
                c = np.array([ux * dd + ox * lat, uy * dd + oy * lat])
                pts = [c + np.array([ox, oy]) * -0.33 + np.array([ux, uy]) * 0.4, c + np.array([ox, oy]) * 0.33 + np.array([ux, uy]) * 0.4, c - np.array([ux, uy]) * 0.45]
                d.polygon([w2s(*p) for p in pts], fill=(240, 240, 235)); lat += 0.9
    # isola centrale: aiuola con cespugli
    cx, cy = w2s(0, 0)
    for rr, col in ((RI * 0.62, (70, 128, 64)), (RI * 0.45, (88, 150, 80)), (RI * 0.22, (120, 180, 96))):
        d.ellipse([cx - rr * PPM, cy - rr * PPM, cx + rr * PPM, cy + rr * PPM], fill=col)
    # alberi sul prato (ombra + chioma)
    ombra = Image.new('RGBA', (W, H), (0, 0, 0, 0)); do = ImageDraw.Draw(ombra)
    alberi = [(-30, 12), (-22, 17), (26, 15), (33, 9), (-33, -12), (24, -16), (34, -10), (-20, -17)]
    for x, y in alberi:
        px, py = w2s(x, y); do.ellipse([px - 55 + 16, py - 55 + 20, px + 55 + 16, py + 55 + 20], fill=(0, 0, 0, 90))
    ombra = ombra.filter(ImageFilter.GaussianBlur(10)); im.alpha_composite(ombra); d = ImageDraw.Draw(im)
    for x, y in alberi:
        px, py = w2s(x, y)
        for r, col in ((55, (46, 112, 58)), (42, (62, 138, 70)), (27, (86, 166, 88)), (12, (120, 192, 110))):
            o = (55 - r) * 0.3; d.ellipse([px - r - o, py - r - o, px + r - o, py + r - o], fill=col)
    # cartelli (in piedi, accanto all'ingresso ovest, a destra di chi arriva)
    palo_x, palo_y = w2s(-RO - 11.0, -HW - 2.4)
    segni = ['precedenza', 'rotatoria'] if variante == 'precedenza' else ['rotatoria']
    d.rectangle([palo_x - 4, palo_y - 30, palo_x + 4, palo_y + 60], fill=(150, 154, 160))
    y = palo_y - 40 - 60 * (len(segni) - 1)
    for s in segni:
        sp = SG.segnale(s, 64); im.alpha_composite(sp, (int(palo_x - sp.width / 2), int(y - sp.height / 2))); y += 64
    return im

def sprite(col, de, freccia, cache):
    k = (col, round(math.degrees(de) / 3) * 3, freccia)
    if k not in cache: cache[k] = LP.auto_sprite(col, math.radians(k[1]), freccia=freccia)
    return cache[k]

def incolla(base, spr, x, y, th):
    cx, cy = x + C_OFF * math.cos(th), y + C_OFF * math.sin(th)
    r = spr.rotate(math.degrees(th), expand=True, resample=Image.BICUBIC); px, py = w2s(cx, cy)
    a = np.array(r.split()[3]); om = Image.fromarray((a * 0.55).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))
    nero = Image.new('RGBA', r.size, (0, 0, 0, 255)); nero.putalpha(om)
    base.alpha_composite(nero, (int(px - r.width / 2 + 5), int(py - r.height / 2 + 7)))
    base.alpha_composite(r, (int(px - r.width / 2), int(py - r.height / 2)))

def card(d, t, c):
    n, tit, sub = c; k = ease(t / 0.45); x0 = 40 - (1 - k) * 800
    tw = max(d.textlength(tit, font=F_MED), d.textlength(sub, font=F_SM)) + 210
    d.rounded_rectangle([x0, 36, x0 + tw, 200], 26, fill=(255, 255, 255, 238))
    d.rounded_rectangle([x0 + 22, 58, x0 + 142, 178], 22, fill=BLU)
    d.text((x0 + 82, 118), n, font=font(90, 900), fill=GIALLO, anchor='mm')
    d.text((x0 + 170, 70), tit, font=F_MED, fill=SCURO); d.text((x0 + 170, 140), sub, font=F_SM, fill=(70, 78, 92))

def pannello_segnale(frm, tipo, t, x_rosso=False):
    k = ease(t / 0.5)
    if k <= 0: return
    sp = SG.segnale(tipo, 230); d = ImageDraw.Draw(frm, 'RGBA'); x0, y0 = W - 330, 60
    x0 -= 40; d.rounded_rectangle([x0, y0, x0 + 330, y0 + 330], 30, fill=(14, 24, 44, int(200 * k)))
    tmp = sp.copy(); tmp.putalpha(Image.fromarray((np.array(sp.split()[3]) * k).astype(np.uint8)))
    frm.alpha_composite(tmp, (int(x0 + 165 - sp.width / 2), int(y0 + 150 - sp.height / 2)))
    d = ImageDraw.Draw(frm, 'RGBA')
    d.text((x0 + 165, y0 + 300), SG.ELENCO[tipo].upper(), font=F_XS, fill=(255, 255, 255, int(255 * k)), anchor='mm')
    if x_rosso and t > 3.0:
        kk = ease((t - 3.0) / 0.4); d.text((x0 + 165, y0 + 150), '≠', font=font(10 + int(150 * kk), 900), fill=(228, 52, 62, int(255 * kk)), anchor='mm')

def main(out, senza_voce, tempi=None, solo_controlli=False, crf=20, fotogrammi=None):
    m, sd = costruisci_maschera()
    if senza_voce or solo_controlli: voci = [(None, len(t.split()) / 2.55) for t in TESTI]
    else:
        from voce import tts_molti; voci = tts_molti(TESTI)
    durate = [v[1] + 0.5 + sc['dopo'] for v, sc in zip(voci, SCENE)]
    for i, sc in enumerate(SCENE):             # le scene delle uscite durano almeno finche' l'auto e' uscita dall'inquadratura
        if sc['extra'].get('uscita') or sc['extra'].get('retro'):
            prova = simula(sc, 60, sd)
            fuori = next((f for f, st in enumerate(prova['stati']) if f > 60 and all(abs(v[0]) > 40 or abs(v[1]) > 24 for v in st.values())), None)
            if fuori: durate[i] = max(durate[i], fuori / FPS + 0.6)
    sims, errori = [], []
    for i, (sc, T) in enumerate(zip(SCENE, durate)):
        s = simula(sc, T, sd); er, mc = controlla_scena(s, sd); sims.append(s)
        print(f'scena {i:2d}: {T:5.1f} s, auto {len(s["auto"])}, cordolo min {mc:.2f} m, problemi {len(er)} {er[:3]}')
        errori += [(i,) + e for e in er]
    fine = sum(durate); print('durata animazione', round(fine, 1), 's =', round(fine / 60, 2), 'min')
    if errori: raise SystemExit(f'ANIMAZIONE NON VALIDA: {len(errori)} problemi, primo {errori[0]}')
    if solo_controlli: return fine
    t0s = np.concatenate([[0], np.cumsum(durate)])
    if tempi:
        caps = [(0, 'Chi passa per primo?')]; viste = set()
        for i, sc in enumerate(SCENE):
            c = sc['card']
            if c and c[0] not in viste and i > 0:
                viste.add(c[0]); caps.append((round(t0s[i], 1), {'1': 'Il segnale ROTATORIA', '2': 'Con DARE PRECEDENZA', '3': 'Senza dare precedenza: precedenza a destra',
                                                              '!': 'La trappola del quiz', '=': 'Riassunto', 'i': 'Nuovo Codice della Strada', '4': 'Le uscite e la freccia',
                                                              '5': 'Gli errori da evitare'}[c[0]]))
        json.dump({'durata': round(fine, 1), 'capitoli': [{'t': t, 'titolo': n} for t, n in caps]}, open(tempi, 'w'), ensure_ascii=False, indent=1)
    # audio
    MIX, MIXN = out + '.mix.wav', out + '.mixn.wav'
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    for i, (wav, _) in enumerate(voci):
        if i: metti(t0s[i] - 0.2, whoosh(), 0.35)
        if wav: metti(t0s[i] + 0.4, leggi_wav(wav))
    a = np.clip(a, -1, 1)
    with wave.open(MIX, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', MIXN], check=True)
    basi = {v: sfondo(sd, v) for v in ('precedenza', 'destra')}
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', MIXN, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache = {}
    for i, (sc, s) in enumerate(zip(SCENE, sims)):
        T = durate[i]; scia = {}
        for f in range(int(T * FPS)):
            tt = f / FPS; frm = basi[sc['sfondo']].copy(); d = ImageDraw.Draw(frm, 'RGBA'); ex = sc['extra']
            stati = s['stati'][min(f, len(s['stati']) - 1)]
            for nome, (x, y, th, de, fr, tr) in stati.items():           # scia del percorso
                if tr:
                    c = (x + C_OFF * math.cos(th), y + C_OFF * math.sin(th)); L = scia.setdefault(nome, [])
                    if not L or math.dist(L[-1], c) > 0.6: L.append(c)
                    for px, py in L:
                        q = w2s(px, py); d.ellipse([q[0] - 4, q[1] - 4, q[0] + 4, q[1] + 4], fill=(255, 198, 41, 190))
            if ex.get('freccia_destra'):                                  # da dove arriva chi entra, visto dalla blu
                b = stati.get('blu')
                if b and tt > 1.5:                                         # freccia verso la DESTRA della blu (direzione th - 90°)
                    cxw, cyw = b[0] + C_OFF * math.cos(b[2]), b[1] + C_OFF * math.sin(b[2]); ra = b[2] - math.pi / 2
                    p0 = w2s(cxw + 1.4 * math.cos(ra), cyw + 1.4 * math.sin(ra)); p1 = w2s(cxw + 5.0 * math.cos(ra), cyw + 5.0 * math.sin(ra))
                    d.line([p0, p1], fill=(0, 0, 0), width=14); d.line([p0, p1], fill=GIALLO, width=8)
                    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
                    d.polygon([(p1[0] + 22 * math.cos(ang), p1[1] + 22 * math.sin(ang)), (p1[0] + 18 * math.cos(ang + 2.2), p1[1] + 18 * math.sin(ang + 2.2)),
                               (p1[0] + 18 * math.cos(ang - 2.2), p1[1] + 18 * math.sin(ang - 2.2))], fill=GIALLO)
                    pl = w2s(cxw + 6.6 * math.cos(ra), cyw + 6.6 * math.sin(ra))
                    d.text(pl, 'LA SUA DESTRA', font=F_XS, fill=GIALLO, anchor='mm', stroke_width=5, stroke_fill=(0, 0, 0))
            for nome, (x, y, th, de, fr, tr) in stati.items():
                blink = fr if (fr and (tt * 1.333) % 1 < 0.5) else False
                col = next(a.col for a in s['auto'] if a.nome == nome)
                incolla(frm, sprite(col, de, blink, cache), x, y, th)
            d = ImageDraw.Draw(frm, 'RGBA')
            if sc['card']: card(d, tt, sc['card'])
            if ex.get('segnale'): pannello_segnale(frm, ex['segnale'], tt, ex.get('x')); d = ImageDraw.Draw(frm, 'RGBA')
            if ex.get('linea') and tt > 2:
                k = 0.5 + 0.5 * math.sin(tt * 6); px, py = w2s(-RO - 1.2, -LANE)
                d.ellipse([px - 70, py - 70, px + 70, py + 70], outline=(255, 198, 41, int(120 + 120 * k)), width=7)
            if ex.get('uscita') and tt > 1:
                ux, uy = u(ARMS[ex['uscita']]); px, py = w2s(ux * 18.0, uy * 18.0)
                nomi_u = {'S': '1ª', 'E': '2ª', 'N': '3ª', 'O': '4ª'}
                d.rounded_rectangle([px - 70, py - 34, px + 70, py + 34], 18, fill=(29, 154, 78, 235))
                d.text((px, py), nomi_u[ex['uscita']], font=F_MED, fill=BIANCO, anchor='mm')
            if ex.get('retro') and 2 < tt < 9:
                k = ease((tt - 2) / 0.4); d.rounded_rectangle([W / 2 - 330, 880, W / 2 + 330, 980], 26, fill=(228, 52, 62, int(235 * k)))
                d.text((W / 2, 930), 'RETROMARCIA NELL\'ANELLO: NO', font=F_SM, fill=(255, 255, 255, int(255 * k)), anchor='mm')
            if ex.get('trappola') or ex.get('riassunto'):
                k = ease((tt - 0.8) / 0.5); y0 = 760
                righe = ([('«Sempre a chi è dentro»', 'FALSO', (228, 52, 62)), ('«Sempre a chi viene da sinistra»', 'FALSO', (228, 52, 62))] if ex.get('trappola') else
                         [('Triangolo all\'ingresso', 'passa chi è dentro', (29, 154, 78)), ('Nessun triangolo', 'precedenza a destra', (11, 95, 176))])
                d.rounded_rectangle([W / 2 - 600, y0, W / 2 + 600, y0 + 250], 30, fill=(255, 255, 255, int(240 * k)))
                for j, (a1, a2, col) in enumerate(righe):
                    yy = y0 + 70 + j * 110
                    d.text((W / 2 - 560, yy), a1, font=F_SM, fill=SCURO + (int(255 * k),), anchor='lm')
                    tw = d.textlength(a2, font=F_SM)
                    d.rounded_rectangle([W / 2 + 560 - tw - 40, yy - 36, W / 2 + 560, yy + 36], 18, fill=col + (int(255 * k),))
                    d.text((W / 2 + 540 - tw / 2 - 0, yy), a2, font=F_SM, fill=(255, 255, 255, int(255 * k)), anchor='mm')
            if ex.get('titolo'):
                t1, t2 = ex['titolo']; k = ease(tt / 0.5) * (1 - ease((tt - 6.0) / 0.5))
                if k > 0:
                    yy = 380 + (1 - k) * 60
                    d.rounded_rectangle([W / 2 - 480, yy - 20, W / 2 + 480, yy + 150], 30, fill=(255, 198, 41, int(245 * k)))
                    d.text((W / 2, yy + 65), t1, font=font(110, 900), fill=SCURO + (int(255 * k),), anchor='mm')
                    d.text((W / 2, yy + 230), t2.upper(), font=font(64, 900), fill=(255, 255, 255, int(255 * k)), anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0, int(200 * k)))
            if ex.get('verso_quiz'):
                k = ease(tt / 0.5); ov = Image.new('RGBA', (W, H), (8, 20, 40, int(170 * k))); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
                d.rounded_rectangle([W / 2 - 520, 400, W / 2 + 520, 560], 34, fill=(255, 198, 41, int(255 * k)))
                d.text((W / 2, 480), 'ORA IL QUIZ', font=font(100, 900), fill=SCURO + (int(255 * k),), anchor='mm')
                d.text((W / 2, 640), '12 domande ministeriali', font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm')
            LP.logo(d)
            if fotogrammi and f == int(T * FPS * 0.6): frm.convert('RGB').save(os.path.join(fotogrammi, f'rot_{i:02d}.jpg'), quality=85)
            ff.stdin.write(frm.convert('RGB').tobytes())
    ff.stdin.close(); ff.wait()
    for x in (MIX, MIXN):
        if os.path.exists(x): os.remove(x)
    print('ok', out); return fine

if __name__ == '__main__':
    arg = sys.argv
    opt = lambda k, dflt=None: arg[arg.index(k) + 1] if k in arg else dflt
    main(arg[1], '--senza-voce' in arg, opt('--tempi'), '--solo-controlli' in arg, int(opt('--crf', 20)), opt('--fotogrammi'))
