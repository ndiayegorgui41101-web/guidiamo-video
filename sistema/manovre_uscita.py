"""Guidiamo - geometrie delle uscite da parcheggi STRETTI (modello a bicicletta + controllo collisioni).
Usato da lungo_uscita_stretto.py. Ogni funzione cerca la traiettoria e la controlla (margine 15 cm dalle auto,
cordolo a piu' di 15 cm, mai oltre la mezzeria). Se non trova una traiettoria valida si ferma (SystemExit).
Prova: python3 manovre_uscita.py"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_parcheggi_tutti as T

L, LA, C, R = P.LUN, P.LAR, P.C_OFF, P.R
DM = P.DELTA_MAX
m, f, centro2asse = T.m, T.f, T.centro2asse
MEZZERIA = 5.8          # linea di mezzeria della strada del parcheggio a S (sfondo di lungo_parcheggio_s)
STOP = 0.22             # in manovra ci si ferma a 22 cm dall'auto vicina (controllo: mai sotto 15)
CURB = 0.17             # e a 17 cm dal cordolo (regola: piu' di 15)
Y_S = 1.35              # centro delle auto parcheggiate a S: 45 cm dal marciapiede

def ost_di(statici): return [P.angoli(*centro2asse(x, y, th), 0) for x, y, th, _ in statici]

def libera(pose, ost, margine=0.15, curb=None, tetto=None):
    x, y, th = pose[:3]
    pol = P.angoli(x, y, th, margine)
    if any(P.sat(pol, o) for o in ost): return False
    ang = P.angoli(x, y, th)
    if curb is not None and min(q[1] for q in ang) < curb + CURB: return False
    if tetto is not None and max(q[1] for q in ang) > tetto - 0.05: return False
    return True

def avanza(pose, ds_max, k, ost, curb=None, tetto=None, passo=0.02):
    """muove la posa di ds (segno = verso) con curvatura k finche' resta libera con margine STOP; ritorna i punti"""
    pts = [tuple(pose[:3])]; s = 0.0; seg = 1 if ds_max > 0 else -1
    while abs(s) < abs(ds_max):
        q = P.integra(*pts[-1], seg * passo, k, 1)[-1]
        if not libera(q, ost, STOP, curb, tetto): break
        pts.append(q); s += seg * passo
    return pts

def uscita_s_stretta(gap=0.7):
    """auto parcheggiata a S tra due auto con `gap` metri davanti e dietro. Cerca la sequenza di manovre:
    0) indietro dritto fino a ~22 cm dall'auto dietro; poi a turno avanti con il volante tutto a sinistra e
    indietro con il volante tutto a destra, finche' l'auto puo' uscire: avanti tutto a sinistra, controsterzo, corsia."""
    y0 = Y_S
    xF, xB = L + gap, -(L + gap)
    stat = [(xF, y0, 0.0, T.COLORI[0]), (xB, y0, 0.0, T.COLORI[4])]
    ost = ost_di(stat)
    pose = centro2asse(0.0, y0, 0.0)
    mosse = []                                             # (tipo, punti, sterzo, retro)
    p0 = avanza(pose, -2.0, 0, ost, curb=0.0)
    mosse.append(('indietro_dritto', p0, 0.0, True)); pose = p0[-1]
    for giro in range(8):
        usc = prova_uscita(pose, ost)
        if usc: mosse.append(('esci', usc, None, False)); break
        a = avanza(pose, 6.0, 1 / R, ost, curb=0.0, tetto=MEZZERIA)
        if len(a) < 5: raise SystemExit('uscita S stretta: bloccata in avanti')
        mosse.append(('avanti_sx', a, DM, False)); pose = a[-1]
        usc = prova_uscita(pose, ost)
        if usc: mosse.append(('esci', usc, None, False)); break
        b = avanza(pose, -6.0, -1 / R, ost, curb=0.0, tetto=MEZZERIA)
        if len(b) < 5: raise SystemExit('uscita S stretta: bloccata in retromarcia')
        mosse.append(('indietro_dx', b, -DM, True)); pose = b[-1]
    else: raise SystemExit('uscita S stretta: troppe manovre')
    return mosse, stat

def prova_uscita(pose, ost):
    """dalla posa: avanti tutto a sinistra fino a un angolo a, poi tutto a destra fino a tornare dritti.
    Valida se nessun urto (margine 15 cm), mai oltre la mezzeria e se finisce nella corsia (y vicino a Y_LANE)."""
    x, y, th = pose[:3]
    for a_deg in range(20, 61, 2):
        a = math.radians(a_deg)
        if a <= th + 0.02: continue
        a1 = P.integra(x, y, th, (a - th) * R, 1 / R, 80)
        a2 = P.integra(*a1[-1], a * R, -1 / R, 80)
        yl = a2[-1][1]
        if not (P.Y_LANE - 0.35 < yl < P.Y_LANE + 0.55): continue
        if all(libera(q, ost, 0.15, 0.0, MEZZERIA) for q in a1 + a2):
            p3 = P.integra(*a2[-1], 4.0, 0, 30)
            return [a1, a2, p3]
    return None

def segs_s(mosse):
    """mosse -> passi nel formato di lungo_parcheggi_tutti: {n: [(punti con sterzo, 'm'/'f', retro), ...]}"""
    g, st = {}, 0.0; n = 1
    for tipo, pts, ster, retro in mosse:
        if tipo == 'esci':
            a1, a2, p3 = pts
            g[n] = [f(a1[0], st, DM, False), m(a1, DM, False)]
            g[n + 1] = [f(a2[0], DM, -DM, False), m(a2, -DM, False), f(a2[-1], -DM, 0, False), m(p3, 0.0, False)]
            n += 2
        else:
            g[n] = ([f(pts[0], st, ster, retro, 25)] if ster != st else []) + [m(pts, ster, retro)]
            st = ster; n += 1
    return g

def uscita_pettine_retro(stretto=0.12):
    """auto entrata in avanti nel pettine (muso verso il cordolo), vicini a (POSTO - stretto): esce in retromarcia.
    In una corsia larga 6,5 m non basta una sola retromarcia: indietro dritto d1, indietro con il volante tutto a destra
    fino a un angolo h, poi avanti con il volante tutto a sinistra fino al senso di marcia (+x), ruote dritte.
    Sceglie la soluzione con il d1 piu' corto che finisce vicino al centro della corsia (y 8.25), sotto l'altra fila."""
    P0 = T.POSTO - stretto
    stat = [(k * P0, 2.6, -math.pi / 2, T.COLORI[(k + 9) % 7]) for k in (-3, -2, -1, 1, 2, 3)]
    ost = ost_di(stat)
    pose = centro2asse(0.0, 2.6, -math.pi / 2)
    sol = []
    for d1 in [i * 0.1 for i in range(5, 45)]:
        for hdeg in range(-70, -5, 5):
            p1 = P.integra(*pose, -d1, 0, 60)
            arc = P.integra(*p1[-1], -(math.radians(hdeg) + math.pi / 2) * R, -1 / R, 120)
            a2 = P.integra(*arc[-1], -math.radians(hdeg) * R, 1 / R, 90)
            p3 = P.integra(*a2[-1], 4.0, 0, 40)
            if all(libera(q, ost, 0.15, 0.1, 11.4) for q in p1 + arc + a2 + p3):
                sol.append(((abs(a2[-1][1] - 8.25) > 0.4, round(d1, 1)), p1, arc, a2, p3, hdeg))
    if not sol: raise SystemExit('uscita pettine in retro: nessuna traiettoria senza urti')
    sol.sort(key=lambda r: r[0]); (_, d1), p1, arc, a2, p3, hdeg = sol[0]
    g = {1: [f(pose, 0, 0, True, 10)],                                   # attesa (passa un'auto)
         2: [m(p1, 0.0, True)],
         3: [f(p1[-1], 0, -DM, True), m(arc, -DM, True)],
         4: [f(arc[-1], -DM, DM, False), m(a2, DM, False), f(a2[-1], DM, 0, False), m(p3, 0.0, False)]}
    print('uscita pettine retro: dritto', d1, 'm, poi tutto a destra fino a', hdeg + 90, 'gradi di rotazione, fine y', round(a2[-1][1], 2))
    return g, stat, d1

def errore_pettine_retro(stat, d_presto=0.6):
    """errore: sterza tutto a destra quasi subito (dopo pochi cm): il muso va verso l'auto accanto"""
    pose = centro2asse(0.0, 2.6, -math.pi / 2)
    p1 = P.integra(*pose, -d_presto, 0, 30); arc = P.integra(*p1[-1], -(math.pi / 2) * R, -1 / R, 160)
    return T.tronca([m(p1, 0.0, True), f(p1[-1], 0, -DM, True), m(arc, -DM, True)], stat)

def errore_s_subito(stat):
    """errore: dal parcheggio stretto, volante tutto a sinistra e avanti senza prima indietreggiare"""
    pose = centro2asse(0.0, Y_S, 0.0)
    a = P.integra(*pose, 3.0, 1 / R, 120)
    return T.tronca([f(pose, 0, DM, False), m(a, DM, False)], stat)

if __name__ == '__main__':
    mosse, stat = uscita_s_stretta()
    for t, pts, *_ in mosse:
        if t == 'esci': print(' esci ok, fine y', round(pts[1][-1][1], 2))
        else: print(' ', t, round(sum(math.dist(a[:2], b[:2]) for a, b in zip(pts, pts[1:])), 2), 'm, angolo', round(math.degrees(pts[-1][2]), 1))
    g = segs_s(mosse); print('passi S:', sorted(g))
    ok, msg = T.controlla(g, stat); print('controlla S:', msg)
    gP, statP, d1 = uscita_pettine_retro(); print('controlla pettine:', T.controlla(gP, statP, bordo_alto=11.4)[1])
    e, pt = errore_pettine_retro(statP); print('errore pettine: contatto', [round(v, 2) for v in pt])
    e, pt = errore_s_subito(stat); print('errore S: contatto', [round(v, 2) for v in pt])
