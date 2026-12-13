"""Guidiamo - risolutore dell'INVERSIONE DI MARCIA su strada a doppio senso (vista dall'alto, guida a destra).
Strada: cordolo basso y=0, cordolo alto y=LARGH, mezzeria tratteggiata a LARGH/2. Si parte nella corsia di destra (in basso) verso +x
e si finisce nella corsia opposta (in alto) verso -x. Modello a bicicletta di lungo_parcheggio_s (asse posteriore, R = 4 m).
Ogni mossa si ferma a STOP m dal cordolo (controllo: mai sotto 15 cm). Freccia a sinistra per tutta la manovra (quiz ministeriale)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P

R, DM, LA = P.R, P.DELTA_MAX, P.LAR
STOP, MARGINE = 0.25, 0.15

def m(pts, st, retro): return ([(*q, st) for q in pts], 'm', retro)
def f(pt, s0, s1, retro, n=40): return ([(*pt[:3], s0 + (s1 - s0) * i / n) for i in range(n + 1)], 'f', retro)

def ymin(p): return min(q[1] for q in P.angoli(*p[:3]))
def ymax(p): return max(q[1] for q in P.angoli(*p[:3]))

def avanza(p, k, verso, largh, stop=STOP, th_max=None, passo=0.02, lmax=30.0):
    """muove (verso +1 avanti, -1 indietro) con curvatura k finche' un angolo arriva a 'stop' da un cordolo (o th raggiunge th_max)"""
    pts = [p]; s = 0.0
    while s < lmax:
        q = P.integra(*pts[-1], verso * passo, k, 1)[-1]
        if ymin(q) < stop or ymax(q) > largh - stop: break
        if th_max is not None and q[2] >= th_max:
            q = P.integra(*pts[-1], verso * passo * (th_max - pts[-1][2]) / (q[2] - pts[-1][2]), k, 1)[-1]; pts.append(q); break
        pts.append(q); s += passo
    return pts

def inversione(largh, y0=None, x0=0.0, max_mosse=9):
    """ritorna (mosse, finale): mosse = [(tipo, punti)], tipo in avanti_sx / indietro_dx / avanti_dritto"""
    y0 = y0 if y0 is not None else 0.40 + LA / 2
    p = (x0, y0, 0.0); mosse = []
    for i in range(max_mosse):
        # prova: avanti tutto a sinistra fino al senso opposto (th = pi)
        pts = avanza(p, 1 / R, +1, largh, STOP, th_max=math.pi)
        if abs(pts[-1][2] - math.pi) < 1e-6:
            mosse.append(('avanti_sx', pts)); p = pts[-1]; break
        if len(pts) < 5: raise SystemExit('inversione: nessun avanzamento')
        mosse.append(('avanti_sx', pts)); p = pts[-1]
        pts = avanza(p, -1 / R, -1, largh, STOP)                     # indietro tutto a destra (th cresce)
        for j in range(1, len(pts)):                                  # basta tornare indietro finche' la prossima andata in avanti chiude la curva
            if j % 5 == 0 or j == len(pts) - 1:
                pr = avanza(pts[j], 1 / R, +1, largh, STOP, th_max=math.pi)
                if abs(pr[-1][2] - math.pi) < 1e-6 and min(ymin(q) for q in pr) > STOP:
                    pts = pts[:j + 1 + 15]; break                     # ~30 cm in piu' di margine
        if pts[-1][2] >= math.pi: raise SystemExit('inversione: girato in retro')
        mosse.append(('indietro_dx', pts)); p = pts[-1]
    else: raise SystemExit('inversione: troppe mosse')
    # raddrizza e porta l'auto al centro della nuova corsia (S morbida: un po' a destra e poi a sinistra, raggio 10 m)
    dy = largh * 0.75 - p[1]; Rs = 10.0
    if dy > 0.05:
        a = math.acos(1 - dy / (2 * Rs)); d = 1.2
        q1 = P.integra(*p, d, 0, 30)
        q2 = P.integra(*q1[-1], a * Rs, -1 / Rs, 80); q3 = P.integra(*q2[-1], a * Rs, 1 / Rs, 80)
        q4 = P.integra(*q3[-1], 3.0, 0, 60); fin = q1 + q2[1:] + q3[1:] + q4[1:]
    else: fin = P.integra(*p, 6.0, 0, 120)
    mosse.append(('avanti_dritto', fin))
    return mosse

def corsia_finale_ok(mosse, largh):
    p = mosse[-1][1][-1]; mezz = largh / 2
    return ymin(p) >= mezz + 0.05 and ymax(p) <= largh - MARGINE, round(ymin(p), 2), round(ymax(p), 2)

def controlla(mosse, largh):
    for t, pts in mosse:
        for q in pts:
            if ymin(q) <= MARGINE: return False, f'{t}: cordolo basso sotto 15 cm'
            if ymax(q) >= largh - MARGINE: return False, f'{t}: cordolo alto sotto 15 cm'
    ok, a, b = corsia_finale_ok(mosse, largh)
    if not ok: return False, f'finale non dentro la corsia opposta ({a}..{b})'
    return True, 'ok'

def errore_u(largh, y0=None):
    """errore: inversione a U in una volta sola su strada stretta. Troncata al primo punto sotto i 15 cm dal cordolo alto.
    Ritorna (punti, punto di contatto = angolo anteriore sinistro)"""
    y0 = y0 if y0 is not None else 0.40 + LA / 2
    pts = avanza((0.0, y0, 0.0), 1 / R, +1, largh, MARGINE + 0.01)
    x, y, th = pts[-1]; a = P.angoli(x, y, th)
    return pts, max(a, key=lambda q: q[1])

def segs(mosse):
    """passi per il video: dict n -> [(punti(x,y,th,st), 'm'|'f', retro)]"""
    g = {}; st = 0.0; n = 0
    for t, pts in mosse:
        n += 1; retro = t == 'indietro_dx'
        st1 = DM if t == 'avanti_sx' else -DM if t == 'indietro_dx' else 0.0
        g[n] = [f(pts[0], st, st1, retro), m(pts, st1, retro)]; st = st1
    return g

if __name__ == '__main__':
    for L in (8.5, 8.0, 7.5, 7.0, 6.5):
        mv = inversione(L); print(L, [t for t, _ in mv], controlla(mv, L), corsia_finale_ok(mv, L))
        for t, pts in mv: print('   ', t, round(sum(math.dist(a[:2], b[:2]) for a, b in zip(pts, pts[1:])), 2), 'm, th', round(math.degrees(pts[-1][2]), 1))
    e, c = errore_u(7.0); print('errore U 7 m: contatto', [round(v, 2) for v in c], 'th', round(math.degrees(e[-1][2]), 1))
    # larghezza minima per farla in una volta
    for L in (9, 10, 11, 12):
        print('U in una volta su', L, 'm:', [t for t, _ in inversione(float(L))])
