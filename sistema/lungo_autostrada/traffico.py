"""Traffico 3D dell'autostrada: calcola in Python pose, frenate, frecce e telecamera di ogni scena, e controlla
corsie e collisioni prima del render. La pagina (scena.html) disegna soltanto.
Coordinate: s = avanti (m), x = a destra (m). Corsie 3,75 m: SX -3.75, CE 0, DX 3.75, emergenza/accelerazione 7.5."""
import math
SX, CE, DX, EM = -3.75, 0.0, 3.75, 7.5
K = 0.0065                 # curvatura delle rampe: x = EM + K*d^2
DT, PASSO = 0.04, 0.2      # integrazione / campioni scritti
LUNG = {'camion': 14.0}    # lunghezze (auto 4.6)
def tipo(n): return 'camion' if n.startswith('camion') else 'auto'
def smooth(u): u = max(0, min(1, u)); return u*u*(3-2*u)

class Scena:
    def __init__(s, nome, t0, t1, **kw):
        s.nome, s.t0, s.t1, s.att, s.kw = nome, t0, t1, {}, kw
    def attore(s, nome, x, v, at, lat=(), blink=(), rampa=None, giu=False):
        """v: numero o [(t,v),...] lineare a tratti; at=(t,s) punto d'ancoraggio; lat=[(t0,durata,x)]; rampa=('in',0)|('out',L)"""
        kv = [(s.t0, v)] if isinstance(v, (int, float)) else sorted(v)
        def vel(t):
            if t <= kv[0][0]: return kv[0][1]
            for (a, va), (b, vb) in zip(kv, kv[1:]):
                if t <= b: return va + (vb-va)*(t-a)/(b-a)
            return kv[-1][1]
        n = int((s.t1-s.t0)/DT)+8; tt = [s.t0+i*DT for i in range(n)]; ss = [0.0]
        for i in range(1, n): ss.append(ss[-1] + (vel(tt[i-1])+vel(tt[i]))/2*DT)
        def interp(t):
            u = (t-s.t0)/DT; i = max(0, min(n-2, int(u))); return ss[i]+(ss[i+1]-ss[i])*(u-i)
        d = at[1]-interp(at[0]) if s.t0 <= at[0] <= tt[-1] else at[1]-vel(s.t0)*(at[0]-s.t0)
        ss = [q+d for q in ss]; xs = []
        for t, q in zip(tt, ss):
            xx = x
            for a, dur, x1 in lat: xx = xx + (x1-xx)*smooth((t-a)/dur) if t > a else xx
            if rampa: k, L = rampa; xx += K*min(0, q-L)**2 if k == 'in' else K*max(0, q-L)**2
            xs.append(xx)
        yaw = []
        for i in range(n):
            j, k = max(0, i-3), min(n-1, i+3); ds = ss[k]-ss[j]
            yaw.append(math.atan2(xs[k]-xs[j], ds) if ds > .25 else (math.atan2(xs[j]-xs[k], -ds) if ds < -.25 else (yaw[-1] if yaw else 0)))
        a = [(vel(t+.1)-vel(t-.1))/.2 for t in tt]
        fren = [max(0, min(1, -q/4)) if vel(t) > 0.05 or q < -.3 else (.6 if giu else .8) for q, t in zip(a, tt)]
        s.att[nome] = dict(t=tt, s=ss, x=xs, yaw=yaw, br=fren, v=[vel(t) for t in tt], blink=[list(b) for b in blink])
        return s.att[nome]
    def flusso(s, nomi, x, v, gap, off, foco):
        """colonna di veicoli a velocita' costante che gira intorno al veicolo 'foco' (ricompare lontano, nella foschia)"""
        P = gap*len(nomi); f = s.att[foco]
        for i, n in enumerate(nomi):
            ss = []
            for t, q in zip(f['t'], f['s']): ss.append(q + ((i*gap+off+v*(t-s.t0)-(q-f['s'][0])+P*.4) % P) - P*.4)
            m = len(ss); s.att[n] = dict(t=f['t'], s=ss, x=[x]*m, yaw=[0 if v > 0 else math.pi]*m, br=[0]*m, v=[v]*m, blink=[])
    def controlla(s):
        out = []; nomi = list(s.att); L = lambda n: LUNG.get(tipo(n), 4.6); W = lambda n: 2.5 if tipo(n) == 'camion' else 2.0
        mind = 1e9
        for i in range(0, len(s.att[nomi[0]]['t']), 2):
            for a in range(len(nomi)):
                for b in range(a+1, len(nomi)):
                    A, B = s.att[nomi[a]], s.att[nomi[b]]
                    dx, ds = abs(A['x'][i]-B['x'][i]), abs(A['s'][i]-B['s'][i])
                    gx, gs = dx-(W(nomi[a])+W(nomi[b]))/2, ds-(L(nomi[a])+L(nomi[b]))/2
                    if gx < .4: mind = min(mind, gs)
                    if gx < .15 and gs < 1.5: out.append((round(A['t'][i], 1), nomi[a], nomi[b], round(gx, 2), round(gs, 2)))
        for n in nomi:
            A = s.att[n]
            for i in range(0, len(A['t']), 5):
                x = A['x'][i]
                if abs(A['yaw'][i]) < .006 and min(abs(x-c) for c in (SX, CE, DX, EM, -14.4-3.75, -14.4, -14.4+3.75)) > .12:
                    out.append((round(A['t'][i], 1), n, 'fuori corsia', round(x, 2))); break
        return out, mind
    def json(s, cam):
        k = int(round(PASSO/DT)); act = {}
        for n, A in s.att.items():
            act[n] = dict(p=[[round(A['x'][i], 3), round(A['s'][i], 3), round(A['yaw'][i], 4), round(A['br'][i], 2)] for i in range(0, len(A['t']), k)], b=A['blink'])
        return dict(nome=s.nome, t0=round(s.t0, 3), t1=round(s.t1, 3), dt=PASSO, act=act, cam=cam, **s.kw)

def scene(T, fine):
    """T: tempi delle battute con nome (ev). Ritorna l'elenco delle scene."""
    S = []
    def add(sc, **cam):
        c = dict(foco='rossa', az=.25, h=9, d=17, avanti=12, rot=.004, sali=0, fov=46, xs=None); c.update(cam)
        err, m = sc.controlla(); print(f"{sc.nome:10s} {sc.t0:6.1f}-{sc.t1:6.1f} distanza minima in corsia {m:5.1f} m", 'ERRORI '+str(err[:4]) if err else 'ok')
        sc.err = err; S.append(sc.json(c)); return sc
    OPP = ['op1', 'op2', 'op3']
    def opp(sc, f='rossa'): sc.flusso(OPP, -14.4+0, -31, 95, 40, f)
    def crociera(nome, a, b, var):
        """viaggio normale: rossa a destra, camion lontano davanti, traffico che sorpassa a sinistra"""
        sc = Scena(nome, a, b)
        sc.attore('rossa', DX, 29, (a, 0))
        sc.attore('camion1', DX, 29, (a, 62+4*var))
        sc.flusso(['bianca', 'gialla', 'verde'], CE, 32.5+.4*var, 88, -30+9*var, 'rossa')
        sc.flusso(['grigia', 'blu'], SX, 36, 130, 25+17*var, 'rossa'); opp(sc)
        cams = [dict(az=.35, h=8, d=17), dict(az=-.45, h=10, d=19), dict(az=.6, h=13, d=20), dict(az=-.25, h=6.5, d=15), dict(az=2.7, h=8, d=17, avanti=-6)]
        add(sc, **cams[var % 5])
    # 1a. hook: rossa a 50 km/h, si ferma in fondo alla corsia di accelerazione
    a, b = 0, T['entra']-.15; L = 200; tf = T['hook_ferma']+2.4
    sc = Scena('hook', a, b, entra=[0, L])
    sc.attore('rossa', EM, [(a, 13.9), (tf-3.4, 13.9), (tf, 0), (b+1, 0)], (tf, L-7), blink=[(0, b, -1)], rampa=('in', 0))
    sc.flusso(['camion1', 'bianca', 'gialla', 'camion2', 'verde'], DX, 28, 62, 20, 'rossa')
    sc.flusso(['blu', 'grigia'], CE, 35, 150, -40, 'rossa'); opp(sc)
    add(sc, az=-.55, h=8.5, d=17, avanti=10, rot=.012)
    # 1b. entrata giusta
    a, b = T['entra']-.15, T['q1']-.1; tl = T['entra_freccia']; tm = T['entra_ok']-1.2
    sc = Scena('entra', a, b)
    r = sc.attore('rossa', EM, [(a, 15), (tl+.5, 16), (tm, 30), (b+1, 30)], (tl-.2, 0), lat=[(tm, 3.6, DX)], blink=[(tl+.6, tm+3.4, -1)], rampa=('in', 0))
    i = lambda t: int((t-a)/DT)
    L = r['s'][i(tm+3.6)]+30; sc.kw['entra'] = [0, round(L, 1)]
    sm = r['s'][i(tm+1.8)]
    sc.attore('bianca', DX, 30, (tm+1.8, sm-27)); sc.attore('verde', DX, 30, (tm+1.8, sm+27)); sc.attore('camion1', DX, 30, (tm+1.8, sm+190))
    sc.flusso(['blu', 'gialla'], CE, 34, 150, -60, 'rossa'); opp(sc)
    add(sc, az=-.5, h=10, d=19, avanti=13, rot=.01)
    crociera('q1', T['q1']-.1, T['corsie']-.15, 0)
    # 2. corsie
    a, b = T['corsie']-.15, T['sorpasso']-.1; td = T['corsie_destra']+1.6; tn = T['corsie_no']-2.2
    sc = Scena('corsie', a, b)
    sc.attore('blu', CE, 28, (a, 0), lat=[(td, 3.6, DX)], blink=[(td-1.6, td+3.2, 1)])
    sc.attore('bianca', CE, [(a, 28), (tn-1.5, 28), (tn+1, 34), (b+1, 34)], (tn, -32), lat=[(tn, 3.0, SX)], blink=[(tn-1.4, tn+2.8, -1)])
    sc.flusso(OPP, -14.4, -31, 95, 40, 'blu')
    add(sc, foco='blu', az=.5, h=11, d=19, avanti=9, rot=-.012)
    a, b = T['sorpasso']-.1, T['q2']-.1; ts = a+1.3; vr, vc = 33, 23
    tr = min(ts+8.2, b-2.2); sc = Scena('sorpasso', a, b)
    sc.attore('camion1', DX, vc, (a, 0))
    # la rossa supera: a meta' sorpasso e' affiancata al camion
    tmez = (ts+3+tr)/2
    sc.attore('rossa', DX, vr, (tmez, vc*(tmez-a)), lat=[(ts, 2.6, CE), (tr, 3.0, DX)], blink=[(ts-1.1, ts+2.4, -1), (tr-1.0, tr+2.8, 1)])
    sc.attore('grigia', SX, 37, (a, -60)); opp(sc)
    add(sc, az=-.42, h=10, d=21, avanti=14, rot=.006)
    crociera('q2', T['q2']-.1, T['esci']-.15, 1)
    # 3. uscire
    a, b = T['esci']-.15, T['esci2']-.1; tc = T['esci_taglia']+3.2; L = 170
    sc = Scena('esci', a, b, esce=[0, L])
    sc.attore('gialla', CE, [(a, 30), (tc+2.0, 30), (tc+6, 15), (b+1, 14)], (tc+2.4, L-4), lat=[(tc, 2.5, EM)], blink=[(tc+.3, tc+3, 1)], rampa=('out', L))
    g = sc.att['gialla']; j = int((tc+.9-a)/DT)
    sc.attore('camion1', DX, [(a, 25), (tc+.5, 25), (tc+2.6, 17), (b+1, 20)], (tc+.9, g['s'][j]-17))
    sc.attore('bianca', CE, [(a, 25), (b, 25)], (a, sc.att['camion1']['s'][0]-26)); sc.flusso(OPP, -14.4, -31, 95, 40, 'camion1')
    add(sc, foco='camion1', az=-.5, h=12, d=21, avanti=16, rot=.008)
    a, b = T['esci2']-.1, T['q3']-.1; t1 = a+1.9; t2 = a+6.6; L = 250; tk = T['esci2_ok']-.2
    sc = Scena('esci2', a, b, esce=[0, L])
    sc.attore('rossa', CE, [(a, 29), (max(tk, t2+2.6), 29), (max(tk, t2+2.6)+5, 14), (b+1, 13)], (t2+.5, 0), lat=[(t1, 2.8, DX), (t2, 2.6, EM)],
              blink=[(t1-1.2, t1+2.6, 1), (t2-1.3, t2+2.6, 1)], rampa=('out', L))
    r = sc.att['rossa']; s2 = r['s'][int((t2-a)/DT)]
    sc.attore('camion1', DX, 28, (t2, s2-48)); sc.attore('bianca', CE, 32, (t2, s2-70)); sc.attore('verde', DX, 29, (t2, s2+55)); opp(sc)
    add(sc, az=-.45, h=11, d=20, avanti=13, rot=.008)
    crociera('q3', T['q3']-.1, T['persa']-.15, 2)
    # 4. uscita persa
    a, b = T['persa']-.15, T['persa_ok']-.1; L = 120; tf = T['persa_retro']+1.3; tr = tf+.9
    sc = Scena('persa', a, b, esce=[0, L])
    sc.attore('rossa', DX, [(a, 26), (a+.6, 26), (tf, 0), (tr, 0), (tr+1.2, -3.6), (b+1, -3.6)], (tf, L+88), lat=[(tf-3.4, 2.6, EM)], blink=[(tf-3.6, tf, 1)])
    sc.flusso(['bianca', 'camion1', 'verde'], DX, 28, 105, -75, 'rossa'); sc.flusso(['blu', 'grigia'], CE, 34, 150, 20, 'rossa'); opp(sc)
    add(sc, az=2.75, h=9, d=19, avanti=-9, rot=.012)
    a, b = T['persa_ok']-.1, T['q4']-.1
    sc = Scena('persa_ok', a, b, esce=[0, L])
    sc.attore('rossa', DX, 29, (a+2.6, L)); sc.attore('verde', DX, 29, (a+2.6, L+60))
    sc.flusso(['bianca', 'gialla'], CE, 33, 130, -45, 'rossa'); opp(sc)
    add(sc, az=-.4, h=12, d=20, avanti=14)
    crociera('q4', T['q4']-.1, T['coda']-.15, 3)
    # 5. coda ferma
    CODA = dict(camion1=(DX, 24), bianca=(DX, 11), op1=(DX, 37), verde=(DX, 0), camion2=(DX, 52), blu=(CE, 5), op2=(CE, 14), grigia=(CE, 24), op3=(CE, 33), q1=(CE, 43), q2=(CE, 53),
                rossa=(SX, 0), q3=(SX, 9), q4=(SX, 19), q5=(SX, 28), q6=(SX, 38), q7=(SX, 48), q8=(DX, -10), q9=(CE, -5), q10=(SX, -9))
    a, b = T['coda']-.15, T['q5']-.1; tg = T['coda_furbo']
    sc = Scena('coda', a, b)
    for n, (x, q) in CODA.items(): sc.attore(n, x, 0, (a, q), giu=True)
    sc.attore('gialla', EM, 7.5, (tg+1.2, -8))
    add(sc, foco='bianca', az=-.42, h=9.5, d=22, avanti=9, rot=.008, xs=3.5)
    a, b = T['q5']-.1, T['prova']-.15
    sc = Scena('q5', a, b, cart500=9)
    for n, (x, q) in CODA.items():
        q = {'camion1': 33, 'op1': 46, 'camion2': 61, 'verde': 13}.get(n, q)
        if n != 'bianca': sc.attore(n, x, 0, (a, q), giu=True)
    te = b-6.2      # con la risposta: la bianca, dopo il cartello, passa sull'emergenza per uscire
    sc.attore('bianca', DX, [(a, 0), (te, 0), (te+2.2, 4), (b+1, 5)], (a, 1), lat=[(te+.3, 2.6, EM)], blink=[(te-1.6, te+3, 1)], giu=True)
    add(sc, foco='verde', az=-.3, h=8, d=20, avanti=34, rot=.004, xs=4)
    # prova: 5 domande, 5 inquadrature
    P = T['prova_q']+[T['ripasso']]; P[0] = T['prova']
    for i in range(5): crociera(f'prova{i+1}', P[i]-.15, P[i+1]-.15, [4, 2, 0, 3, 1][i])
    # ripasso: viaggio e uscita giusta
    a, b = T['ripasso']-.15, fine; t2 = b-10.5; L = 210
    sc = Scena('ripasso', a, b, esce=[0, L])
    sc.attore('rossa', DX, [(a, 29), (t2+2.8, 29), (t2+7.6, 14), (b+1, 13)], (t2+.5, 0), lat=[(t2, 2.8, EM)], blink=[(t2-1.6, t2+2.8, 1)], rampa=('out', L))
    s0 = sc.att['rossa']['s'][0]
    sc.attore('camion1', DX, 29, (a, s0+70)); sc.flusso(['bianca', 'gialla', 'verde'], CE, 33, 88, -20, 'rossa'); opp(sc)
    add(sc, az=-.4, h=11, d=20, avanti=13, rot=.003)
    return S
