"""Guidiamo - "Uscire da un parcheggio stretto" (16:9, 1920x1080, 30 fps), vista dall'alto, finto 3D.
Uso: python3 lungo_uscita_stretto.py out.mp4 [--senza-voce] [--tempi tempi.json] [--crf 23] [--solo-controlli] [--figure dir]
Stessi sprite, sfondi e HUD di lungo_parcheggi_tutti.py. Ogni manovra segue il modello a bicicletta e passa il controllo
(margine 15 cm dalle auto, cordolo a piu' di 15 cm, mai oltre la mezzeria, sotto l'altra fila del pettine) prima del rendering.
--figure dir salva i fotogrammi usati come figure nel quiz finale (figura tipo "immagine" di lungo_quiz_cartelli)."""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_parcheggi_tutti as T
import manovre_uscita as U

W, H, FPS, SR = 1920, 1080, 30, 44100
L, LA, C = P.LUN, P.LAR, P.C_OFF
GIALLO, BIANCO, SCURO, BLU, ROSSO = P.GIALLO, P.BIANCO, P.SCURO, P.BLU, P.ROSSO
F_BIG, F_MED, F_SM, F_XS = P.F_BIG, P.F_MED, P.F_SM, P.F_XS

# ---------------------------------------------------------------- geometrie + controlli
def controllo_s(g, stat):
    """S: margine 15 cm dalle auto (T.controlla) + cordolo > 15 cm + mai oltre la mezzeria"""
    ok, msg = T.controlla(g, stat)
    if not ok: return ok, msg
    for segs in g.values():
        for pts, _, _ in segs:
            for x, y, th, _ in pts:
                a = P.angoli(x, y, th)
                if min(q[1] for q in a) <= 0.15: return False, 'cordolo sotto 15 cm'
                if max(q[1] for q in a) >= U.MEZZERIA: return False, 'oltre la mezzeria'
    return True, 'ok'

def geometrie():
    mS, statS = U.uscita_s_stretta(0.7); gS = U.segs_s(mS)
    mS2, statS2 = U.uscita_s_stretta(0.6); gS2full = U.segs_s(mS2)
    n2 = sorted(gS2full)                                    # raggruppa: 1 indietro dritto, 2 avanti/indietro ripetuti, 3 esci
    p0 = gS2full[n2[0]][0][0][0]
    gS2 = {1: [T.f(p0, 0, 0, True, 10)], 2: gS2full[n2[0]], 3: [s for p in n2[1:-2] for s in gS2full[p]], 4: gS2full[n2[-2]] + gS2full[n2[-1]]}
    giri2 = (sum(1 for t, *_ in mS2 if t == 'avanti_sx'), sum(1 for t, *_ in mS2 if t == 'indietro_dx'))
    assert [t for t, *_ in mS] == ['indietro_dritto', 'avanti_sx', 'indietro_dx', 'esci'], 'il copione dice tre mosse'
    gP, statP, d1P = U.uscita_pettine_retro(0.12)
    g45, stat45 = T.manovra_spina(); gEF = T.manovra_uscita_spina(g45, stat45)
    gR, statR = T.manovra_pettine_retro(); gEP = T.manovra_uscita_pettine(gR, statR)
    for nome, g, st, fn in (('ESS', gS, statS, controllo_s), ('ESS2', gS2, statS2, controllo_s)):
        ok, msg = fn(g, st); print('controllo', nome, msg)
        if not ok: raise SystemExit(f'MANOVRA {nome} NON VALIDA: {msg}')
    for nome, g, st, kw in (('EPR', gP, statP, {'bordo_alto': 11.4, 'bordo_basso': 0.1}), ('EF45', gEF, stat45, {'bordo_alto': 11.4}),
                            ('EP', gEP, statR, {'bordo_alto': 11.4})):
        ok, msg = T.controlla(g, st, **kw); print('controllo', nome, msg)
        if not ok: raise SystemExit(f'MANOVRA {nome} NON VALIDA: {msg}')
    eS = U.errore_s_subito(statS); eP = U.errore_pettine_retro(statP)
    # traffico: un'auto passa mentre aspettiamo; deve restare a piu' di 15 cm e dentro la sua corsia
    p_esci2 = gS2[1][0][0][0]                                # aspetta da parcheggiata
    yT = P.Y_LANE + 0.1                                     # auto che passa al centro della sua corsia
    TRAF = {'ESS2': [{'x0': -20.0, 'x1': 24.0, 'y': yT, 'col': (40, 90, 170)}],
            'EPR': [{'x0': -22.0, 'x1': 20.0, 'y': 8.25, 'col': (40, 90, 170)}],
            'EF45': [{'x0': -20.0, 'x1': 20.0, 'y': 8.25, 'col': (40, 90, 170)}]}
    if yT + LA / 2 >= U.MEZZERIA - 0.03: raise SystemExit('traffico S oltre la mezzeria')
    for k, posa in (('ESS2', p_esci2), ('EPR', gP[1][0][0][0]), ('EF45', gEF[1][0][0][0])):
        if not T.traffico_ok(posa, TRAF[k]): raise SystemExit(f'traffico {k}: troppo vicino')
    print('controllo traffico ok; giri S molto stretto:', giri2, '; pettine dritto', d1P, 'm')
    GEO = {'ESS': (gS, statS), 'ESS2': (gS2, statS2), 'EPR': (gP, statP), 'EF45': (gEF, stat45), 'EP': (gEP, statR)}
    ERR = {'ESS': eS, 'EPR': eP}
    return GEO, ERR, TRAF, giri2, mS

# ---------------------------------------------------------------- copione
NUM = ['zero', 'una', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto']
INTRO = ("Sei chiuso in un parcheggio stretto. L'auto davanti e quella dietro sono a pochi centimetri. Come esci senza toccare niente? "
         "Te lo faccio vedere dall'alto, mossa per mossa: dal parcheggio a S, dal pettine e dalla spina di pesce. E alla fine c'è un quiz con le domande vere dell'esame.")

def sezioni(giri2):
    return [
 {'nome': 'S STRETTO: TRE MOSSE', 'tipo': 'ESS', 'titolo': "Primo caso: il parcheggio a S. Hai settanta centimetri davanti e settanta dietro. Non bastano per uscire in una volta sola. Ma bastano, se fai tre mosse.",
  'passi': [(1, "Uno. Freccia a sinistra. Poi retromarcia, ruote dritte, e indietro piano fino a una ventina di centimetri dall'auto dietro. Più spazio hai davanti, meglio è.", ('1', 'Indietro dritto, piano', "fino a ~20 cm dall'auto dietro")),
            (2, "Due. Prima marcia, volante tutto a sinistra, e avanti piano. Il muso si sposta verso la strada. Fermati prima di toccare l'auto davanti.", ('2', 'Avanti, volante tutto a sinistra', "fermati prima dell'auto davanti")),
            (3, "Tre. Retromarcia e volante tutto a destra. Il posteriore va verso il marciapiede, e l'auto si gira ancora un po'. Fermati prima del marciapiede.", ('3', 'Indietro, volante tutto a destra', 'fermati prima del marciapiede')),
            (4, "Ora controlla di nuovo specchietto e angolo cieco. Se non arriva nessuno, volante tutto a sinistra e avanti. Questa volta il muso passa.", ('4', 'Volante tutto a sinistra, avanti', 'questa volta il muso passa')),
            (5, "Quando hai superato l'auto davanti, gira il volante a destra e raddrizza. Sei nella tua corsia.", ('5', 'Controsterza e raddrizza', 'sei nella tua corsia'))],
  'specchi': {'passo': 4, 'frac': 0.0, 'coni': ['sx'], 'cieco': True,
              'card': ('ANGOLO CIECO', 'lo specchietto non vede tutto: girati'),
              'testo': "Prima di uscire guarda lo specchietto sinistro. Ma non basta. Accanto alla tua auto, un po' dietro, c'è l'angolo cieco: lì un'auto o una bici possono sparire dallo specchietto. Girati a guardare."},
  'errori': "L'errore più comune è girare tutto a sinistra subito, senza prima andare indietro. Guarda: lo spazio non basta, e il muso va a toccare l'auto davanti. Prima indietro, poi giri.",
  'errore_anim': True, 'freccia': 'sx'},
 {'nome': 'ANCORA PIÙ STRETTO', 'tipo': 'ESS2', 'titolo': "E se lo spazio è ancora più stretto? Il trucco è lo stesso. Lo ripeti, finché il muso passa.",
  'passi': [(1, "Prima di muoverti: freccia a sinistra, specchietto e angolo cieco. Arriva un'auto: aspetta. Chi si immette nel traffico deve dare la precedenza a chi sta già passando.", ('1', 'Freccia, guarda, aspetta', 'precedenza a chi sta passando')),
            (2, "Poi indietro dritto, piano, fino a una ventina di centimetri dall'auto dietro. Come prima.", ('2', 'Indietro dritto', "fino a ~20 cm dall'auto dietro")),
            (3, f"Adesso avanti con il volante tutto a sinistra, e indietro con il volante tutto a destra. Ogni volta l'auto si gira un po' di più, e il muso guadagna qualche centimetro verso la strada. Qui servono {NUM[giri2[0]]} andate avanti e {NUM[giri2[1]]} indietro, prima di uscire. Con calma: è normale.",
             ('3', 'Avanti a sinistra, indietro a destra', 'ripeti: ogni volta ti giri di più')),
            (4, "Quando il muso può passare, guarda di nuovo indietro. Poi volante tutto a sinistra, avanti, e raddrizza nella tua corsia.", ('4', 'Tutto a sinistra, poi raddrizza', 'il muso passa: sei fuori'))],
  'errori': "Rivediamola tutta di seguito. Sono tante mosse, ma ognuna è piccola, lenta e sicura.",
  'etichetta': 'RIPASSO VELOCE', 'traffico_passo1': True, 'freccia': 'sx', 'min_passo': {3: 16.0}},
 {'nome': 'PETTINE: USCIRE IN RETROMARCIA', 'tipo': 'EPR', 'titolo': "Secondo caso: sei entrato a pettine in avanti, e le auto accanto sono vicine. Ora devi uscire in retromarcia. È la manovra in cui vedi meno, quindi si va piano.",
  'passi': [(1, "Uno. Freccia, retromarcia, e guarda dietro e negli specchietti. Sta passando un'auto: aspetta. In retromarcia devi dare la precedenza a tutti, da destra e da sinistra, e anche ai pedoni.", ('1', 'Freccia, guarda, aspetta', 'precedenza a tutti, anche ai pedoni')),
            (2, "Due. Indietro dritto, piano, finché le tue ruote anteriori hanno superato il paraurti delle auto accanto.", ('2', 'Indietro dritto', 'ruote anteriori oltre le auto accanto')),
            (3, "Tre. Volante tutto a destra, e ancora indietro. Il posteriore va verso il senso di marcia. Fermati prima di arrivare all'altra fila.", ('3', 'Indietro, volante tutto a destra', "fermati prima dell'altra fila")),
            (4, "Quattro. Prima marcia, volante tutto a sinistra, e avanti: l'auto si mette nel senso di marcia. Raddrizza e riparti.", ('4', 'Avanti, volante tutto a sinistra', 'poi raddrizza e riparti'))],
  'specchi': {'passo': 3, 'frac': 0.3, 'coni': ['dx', 'sx'], 'cieco': False,
              'card': ('GUARDA DIETRO E NEGLI SPECCHIETTI', "a passo d'uomo"),
              'testo': "In retromarcia girati a guardare dietro, e controlla tutti e due gli specchietti. Uscendo dal pettine vedi poco chi arriva: vai a passo d'uomo. I sensori aiutano, ma non sostituiscono gli specchietti."},
  'errori': "Ecco l'errore: girare il volante troppo presto, quando il muso è ancora tra le due auto. Il muso va di lato, e tocca l'auto accanto. Prima esci dritto, poi giri.",
  'errore_anim': True, 'traffico_passo1': True},
 {'nome': 'SPINA DI PESCE', 'tipo': 'EF45', 'titolo': "Terzo caso: la spina di pesce, i posti inclinati. Qui esci sempre in retromarcia, e chi passa nella corsia ha la precedenza.",
  'passi': [(1, "Uno. Freccia, retromarcia, e prima di muoverti guarda bene dietro. Sta passando un'auto: aspetta che sia passata.", ('1', 'Freccia, guarda dietro, aspetta', 'chi passa ha la precedenza')),
            (2, "Due. Indietro piano e dritto finché il muso è uscito dal posto. Poi volante a destra, senza arrivare a fine corsa, e continua indietro finché l'auto è nel senso di marcia.", ('2', 'Indietro dritto, poi volante a destra', 'finché sei nel senso di marcia')),
            (3, "Tre. Ruote dritte, prima marcia, e riparti nella tua corsia.", ('3', 'Ruote dritte e riparti', 'nella tua corsia'))],
  'errori': "Ripassiamo: freccia, guarda dietro, aspetta chi passa, indietro dritto, volante a destra, e riparti.",
  'etichetta': 'RIPASSO VELOCE', 'traffico_passo1': True},
 {'nome': 'IL PIÙ COMODO: IN AVANTI', 'tipo': 'EP', 'titolo': "Quarto caso, il più comodo: sei entrato a pettine in retromarcia. Allora esci in avanti, e vedi tutto.",
  'passi': [(1, "Avanza piano e dritto, finché il muso arriva nella corsia e vedi bene chi arriva.", ('1', 'Avanti piano e dritto', 'vedi bene chi arriva')),
            (2, "Poi gira nel senso di marcia della corsia, dando la precedenza a chi sta già passando.", ('2', 'Gira nel senso di marcia', 'precedenza a chi passa')),
            (3, "Raddrizza e riparti. Semplice, perché hai la strada davanti agli occhi.", ('3', 'Raddrizza e riparti', 'visuale libera'))],
  'specchi': {'passo': 1, 'frac': 1.0, 'coni': ['guarda_sx'], 'cieco': False,
              'card': ('GUARDA PRIMA A SINISTRA', 'da lì arrivano le auto in questa corsia'),
              'testo': "Quando il muso entra nella corsia, guarda prima dal lato da cui arrivano le auto, qui a sinistra, e poi dall'altro. Se arriva qualcuno, fermati: ha la precedenza."},
  'errori': "Ecco perché conviene entrare in retromarcia: quando poi esci, hai la strada davanti agli occhi. Fai la fatica all'arrivo, non alla partenza.",
  'etichetta': 'RIPASSO VELOCE'},
]

FINALE = ("Ricapitoliamo. Parcheggio a S stretto: prima indietro, poi avanti tutto a sinistra e indietro tutto a destra, finché il muso passa. "
          "Pettine in retromarcia: esci dritto finché le ruote anteriori sono fuori, poi giri. Spina di pesce: indietro dritto, poi volante a destra. "
          "E sempre: freccia, specchietti, angolo cieco, e precedenza a chi passa. Adesso vediamo se te lo ricordi: arriva il quiz.")
RIEPILOGO = [('S STRETTO', 'indietro · avanti a sinistra · indietro a destra'), ('PETTINE IN RETRO', 'dritto finché le ruote sono fuori, poi giri'),
             ('SPINA DI PESCE', 'indietro dritto · volante a destra'), ('IN AVANTI', 'il più comodo: entra in retromarcia'),
             ('SEMPRE', 'freccia · specchietti · angolo cieco · precedenza')]

# ---------------------------------------------------------------- montaggio
def main(out, senza_voce):
    GEO, ERR, TRAF, giri2, mS = geometrie()
    SEZ = sezioni(giri2)
    clips = [('intro', None, None, INTRO)]
    for i, s in enumerate(SEZ):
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
        sz = SEZ[c[1]] if c[1] is not None else {}
        if c[0] == 'errori': lun = max(lun, 8.0 if sz.get('errore_anim') or sz.get('traffico_errori') else 7.0)
        if c[0] == 'passo' and sz.get('traffico_passo1') and c[2] == 1: lun = max(lun, 8.0)
        if c[0] == 'passo' and c[2] in sz.get('min_passo', {}): lun = max(lun, sz['min_passo'][c[2]])
        if c[0] == 'intro': lun = max(lun, 9.0)
        if c[0] == 'finale': lun = max(lun, 1.0 + len(RIEPILOGO) * 2.6 + 2.0)
        tl.append({'tipo': c[0], 'sez': c[1], 'passo': c[2], 't0': t, 't1': t + lun, 'wav': wav}); t += lun
    fine = t + 1.5
    print('durata', round(fine, 1), 's =', round(fine / 60, 2), 'min')
    if TEMPI:
        cap = [{'t': 0, 'titolo': 'Cosa vedrai'}] + [{'t': round(c['t0'], 1), 'titolo': SEZ[c['sez']]['nome'].capitalize().replace(' s ', ' S ').replace('S stretto', 'S stretto')} for c in tl if c['tipo'] == 'titolo'] + \
              [{'t': round(c['t0'], 1), 'titolo': 'Ripasso'} for c in tl if c['tipo'] == 'finale']
        for c in cap: c['titolo'] = c['titolo'].replace('Pettine: uscire in retromarcia', 'Pettine: uscire in retromarcia').replace('S stretto: tre mosse', 'Parcheggio a S stretto: tre mosse')
        json.dump({'durata': round(fine, 1), 'capitoli': cap}, open(TEMPI, 'w'), ensure_ascii=False, indent=1)
    if SOLO: return

    CAM = {'ESS': (1.8, 12.1), 'ESS2': (1.8, 12.1), 'EPR': (1.5, 13.0), 'EF45': (0.0, 13.0), 'EP': (3.5, 13.0)}
    def fai_sfondo(tp, statici):
        P.X_MID, P.Y_TOP = CAM[tp]
        if tp in ('ESS', 'ESS2'):
            base = P.sfondo().convert('RGBA')
            for x, y, th, col in statici: P.incolla_auto(base, P.auto_sprite(col), *T.centro2asse(x, y, th))
        else:
            base = T.sfondo_parcheggio(45 if tp == 'EF45' else 90); T.auto_ferme(base, statici)
        return (base, P.X_MID, P.Y_TOP)
    sfondi = {s['tipo']: fai_sfondo(s['tipo'], GEO[s['tipo']][1]) for s in SEZ}
    intro_bg = sfondi['ESS']; intro_segs = [s for p in sorted(GEO['ESS'][0]) for s in GEO['ESS'][0][p]]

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
        sez = SEZ[c['sez']]; tp = sez['tipo']; g = GEO[tp][0]; passi = sorted(g)
        if c['tipo'] == 'titolo': return g[passi[0]][0][0][0], False
        if c['tipo'] == 'specchi':
            sp = sez['specchi']; return posa_segs(g[sp['passo']], sp['frac'] * 100.0, 100.0)
        if c['tipo'] == 'errori':
            u = tt - c['t0'] - 0.3; dur = c['t1'] - c['t0'] - 2.2
            if tp in ERR: return posa_segs(ERR[tp][0], max(0, u), dur)
            if sez.get('traffico_errori'): return g[passi[-1]][0][0][0], False       # fermo prima dell'ultima mossa: aspetta
            tutti = [s for p in passi for s in g[p]]; return posa_segs(tutti, max(0, u), dur + 1.2)
        p = c['passo']; m0 = c['t0'] + (0.2 if p > 1 else -0.2); m1 = c['t1'] - (0.5 if p > 1 else 1.2)
        if sez.get('traffico_passo1') and p == 1: return g[1][0][0][0], True
        return posa_segs(g[p], max(0, tt - m0), m1 - m0)

    def traffico(c):
        sez = SEZ[c['sez']]
        if c['tipo'] == 'errori' and sez.get('traffico_errori'): return TRAF[sez['tipo']], c['t0'] + 0.8, c['t1'] - 1.0
        if c['tipo'] == 'passo' and c['passo'] == 1 and sez.get('traffico_passo1'): return TRAF[sez['tipo']], c['t0'] + 0.5, c['t1'] - 0.8
        return None

    # figure per il quiz finale (stessa grafica del video)
    if FIGURE:
        os.makedirs(FIGURE, exist_ok=True); centri = {}
        for nome, tp, posa, ster, retro, fr in (('esce_s', 'ESS', GEO['ESS'][0][4][-1][0][len(GEO['ESS'][0][4][-1][0]) // 2], 1, False, 'sx'),
                                              ('retro_pettine', 'EPR', GEO['EPR'][0][3][-1][0][-1], -1, True, True)):
            base, P.X_MID, P.Y_TOP = sfondi[tp]; im = base.copy()
            x, y, th, st = posa
            P.incolla_auto(im, P.auto_sprite(ROSSO, st, retro, freccia=fr), x, y, th)
            im.convert('RGB').save(os.path.join(FIGURE, nome + '.png'))
            centri[nome] = [round(v) for v in P.w2s(x + C * math.cos(th), y + C * math.sin(th))]
        json.dump(centri, open(os.path.join(FIGURE, 'centri.json'), 'w'))
        print('figure quiz in', FIGURE, centri)

    # audio
    MIX, MIXN = out + '.mix.wav', out + '.mixn.wav'
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    for c in tl:
        if c['wav']: metti(c['t0'] + (0.5 if c['tipo'] == 'titolo' else 0.15), P.leggi_wav(c['wav']))
        if c['tipo'] in ('titolo', 'finale', 'errori', 'specchi'): metti(c['t0'] - 0.2, P.whoosh(), 0.5)
        if c['tipo'] == 'passo' and c['passo'] > 1: metti(c['t0'] - 0.1, P.whoosh(), 0.3)
        if c['tipo'] == 'passo':
            for tt in np.arange(c['t0'] + 0.5, c['t1'], 0.75): metti(tt, P.click(), 0.35)
        if c['tipo'] == 'errori': metti(c['t0'] - 0.5, P.ding(), 0.6)
        if c['tipo'] == 'errori' and SEZ[c['sez']]['tipo'] in ERR: metti(c['t1'] - 2.0, P.tono(220, 0.35, 0.25, 4), 0.8)
    a = np.clip(a, -1, 1)
    with wave.open(MIX, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', MIXN], check=True)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', MIXN, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(CRF), '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-ar', '44100', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache, scia, scia_sez = {}, [], None
    F_TIT = P.font(84, 900)                                  # il titolo dell'intro deve stare nel riquadro giallo (1560 px)
    while ImageDraw.Draw(Image.new('RGB', (1, 1))).textlength('USCIRE DA UN PARCHEGGIO STRETTO', font=F_TIT) > 1460: F_TIT = P.font(F_TIT.size - 4, 900)
    def sprite(ster, retro, blink, lato=True, col=ROSSO):
        key = (col, round(math.degrees(ster)), retro, blink and lato)
        if key not in cache: cache[key] = P.auto_sprite(col, ster, retro, freccia=lato if blink else False)
        return cache[key]
    for fr in range(int(fine * FPS)):
        tt = fr / FPS
        c = next((c for c in tl if c['t0'] <= tt < c['t1']), tl[-1] if tt >= tl[-1]['t0'] else tl[0])
        if c['tipo'] in ('intro', 'finale'):
            base, P.X_MID, P.Y_TOP = intro_bg; frm = base.copy()
            if c['tipo'] == 'intro':      # hook visivo: l'uscita in tre mosse scorre dietro al titolo
                (x, y, th, ster), retro = posa_segs(intro_segs, max(0, tt - 0.3), c['t1'] - c['t0'] - 1.0)
                P.incolla_auto(frm, sprite(ster, retro, (tt * 1.333) % 1 < 0.5, 'sx'), x, y, th)
            ov = Image.new('RGBA', (W, H), (8, 20, 40, 110 if c['tipo'] == 'intro' else 150)); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            k = P.ease((tt - c['t0']) / 0.5)
            if c['tipo'] == 'intro':
                d.rounded_rectangle([W / 2 - 780, 70, W / 2 + 780, 230], 34, fill=GIALLO + (int(255 * k),))
                d.text((W / 2, 150), 'USCIRE DA UN PARCHEGGIO STRETTO', font=F_TIT, fill=SCURO + (int(255 * k),), anchor='mm')
                d.text((W / 2, 290), "visto dall'alto, mossa per mossa", font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm', stroke_width=3, stroke_fill=(0, 0, 0, int(200 * k)))
                for j, n in enumerate(['A S', 'PETTINE', 'SPINA DI PESCE', 'QUIZ']):
                    kk = P.ease((tt - c['t0'] - 1.0 - j * 0.5) / 0.4); x = W / 2 + (j - 1.5) * 430
                    d.rounded_rectangle([x - 200, 930, x + 200, 1010], 20, fill=(11, 95, 176, int(240 * kk)))
                    d.text((x, 970), n, font=F_XS, fill=(255, 255, 255, int(255 * kk)), anchor='mm')
            else:
                d.text((W / 2, 120), 'RIPASSO', font=F_BIG, fill=GIALLO + (int(255 * k),), anchor='mm')
                for j, (n, s) in enumerate(RIEPILOGO):
                    kk = P.ease((tt - c['t0'] - 1.0 - j * 2.6) / 0.4); y = 220 + j * 150
                    d.rounded_rectangle([200, y, W - 200, y + 128], 24, fill=(255, 255, 255, int(235 * kk)))
                    d.text((250, y + 14), n, font=F_MED, fill=BLU + (int(255 * kk),)); d.text((250, y + 98), s, font=F_SM, fill=SCURO + (int(255 * kk),), anchor='lm')
            P.logo(d); ff.stdin.write(frm.convert('RGB').tobytes()); continue
        sez = SEZ[c['sez']]; tp = sez['tipo']
        base, P.X_MID, P.Y_TOP = sfondi[tp]
        if scia_sez != (c['sez'], c['tipo'] == 'errori'): scia, scia_sez = [], (c['sez'], c['tipo'] == 'errori')
        (x, y, th, ster), retro = stato(c, tt)
        frm = base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        errore = c['tipo'] == 'errori' and tp in ERR
        if c['tipo'] in ('passo', 'errori'):
            cxy = (x + C * math.cos(th), y + C * math.sin(th))
            if not scia or math.dist(scia[-1], cxy) > 0.12: scia.append(cxy)
            for sx, sy in scia:
                px, py = P.w2s(sx, sy); d.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(255, 90, 90, 190) if errore else (255, 198, 41, 170))
        tr = traffico(c)
        if tr:
            cars, ta, tb = tr
            for car in cars:
                u = min(1.0, max(0.0, (tt - ta) / (tb - ta)))
                P.incolla_auto(frm, sprite(0.0, False, False, col=car['col']), car['x0'] + (car['x1'] - car['x0']) * u, car['y'], 0.0)
        blink = c['tipo'] in ('passo', 'specchi') and (tt * 1.333) % 1 < 0.5
        DMs = max(abs(s[0][-1][3]) for segs in GEO[tp][0].values() for s in segs) or 1
        P.incolla_auto(frm, sprite(ster, retro, blink, sez.get('freccia', True)), x, y, th); d = ImageDraw.Draw(frm, 'RGBA')
        if c['tipo'] == 'titolo':
            k = P.ease((tt - c['t0']) / 0.5) * (1 - P.ease((tt - c['t1'] + 0.6) / 0.6))
            T.titolo_sezione(d, k, c['sez'] + 1, sez['nome'], len(SEZ))
        elif c['tipo'] == 'passo':
            card = next(cd for p, _, cd in sez['passi'] if p == c['passo'])
            P.card_passo(d, tt - c['t0'], card)
            r = ster / DMs; parziale = tp == 'EF45'
            P.volante(d, W - 140, 140, r * math.pi * 1.5, ('A DESTRA' if parziale else 'TUTTO A DESTRA') if r < -0.9 else 'A DESTRA' if r < -0.2 else
                      ('A SINISTRA' if parziale else 'TUTTO A SINISTRA') if r > 0.9 else 'A SINISTRA' if r > 0.2 else 'DRITTO')
            P.marcia(d, retro)
        elif c['tipo'] == 'specchi':
            sp = sez['specchi']; k = P.ease((tt - c['t0'] - 0.3) / 0.6)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
            for lato in sp['coni']: T.disegna_cono(do, (x, y, th), lato, k)
            if sp.get('cieco'): T.disegna_cieco(do, (x, y, th), P.ease((tt - c['t0'] - 2.5) / 0.6), tt)
            frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            T.card_specchio(d, tt - c['t0'], *sp['card'])
        else:
            T.etichetta_errore(d, P.ease((tt - c['t0']) / 0.4), sez.get('etichetta', 'ERRORI DA EVITARE' if errore else 'ATTENZIONE'),
                               (11, 95, 176) if sez.get('etichetta') else (214, 64, 69))
            if errore and tt > c['t1'] - 2.0: T.disegna_x(d, ERR[tp][1], P.ease((tt - c['t1'] + 2.0) / 0.3), tt)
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

TEMPI, CRF, SOLO, FIGURE = None, 23, False, None
if __name__ == '__main__':
    a = sys.argv
    TEMPI = a[a.index('--tempi') + 1] if '--tempi' in a else None
    FIGURE = a[a.index('--figure') + 1] if '--figure' in a else None
    if '--crf' in a: CRF = int(a[a.index('--crf') + 1])
    SOLO = '--solo-controlli' in a
    main(a[1], '--senza-voce' in a)
