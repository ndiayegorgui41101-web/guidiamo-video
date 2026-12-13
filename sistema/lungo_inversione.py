"""Guidiamo - "Inversione di marcia" (16:9, 1920x1080, 30 fps), vista dall'alto, finto 3D. Parte animata del lungo; il quiz finale
si fa con lungo_quiz_cartelli.py e si unisce con unisci_video.py.
Uso: python3 lungo_inversione.py out.mp4 [--senza-voce] [--tempi tempi.json] [--crf 23] [--solo-controlli] [--figure dir]
Stessi sprite e HUD di lungo_parcheggio_s / lungo_uscita_stretto. Le mosse vengono da manovre_inversione.py (modello a bicicletta):
ogni manovra passa il controllo (cordoli a piu' di 15 cm, finale tutto dentro la corsia opposta, traffico a piu' di 15 cm e nella sua corsia)
prima del rendering. Freccia a sinistra per tutta la manovra (quiz ministeriale svolte-cambi-direzioni/3)."""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_parcheggi_tutti as T
import manovre_inversione as M

W, H, FPS, SR = 1920, 1080, 30, 44100
L, LA, C = P.LUN, P.LAR, P.C_OFF
GIALLO, BIANCO, SCURO, BLU, ROSSO = P.GIALLO, P.BIANCO, P.SCURO, P.BLU, P.ROSSO
F_BIG, F_MED, F_SM, F_XS = P.F_BIG, P.F_MED, P.F_SM, P.F_XS
LARGH = {'I3': 7.5, 'I5': 6.5}
CAM = {'I3': (-1.5, 7.5 / 2 + 7.7), 'I5': (-1.5, 6.5 / 2 + 7.7)}

# ---------------------------------------------------------------- sfondo: strada a doppio senso tra due marciapiedi
def sfondo_strada(largh, continua=False):
    rng = np.random.default_rng(11)
    img = np.zeros((H, W, 3), np.float32); img[:] = np.array([58, 61, 66], np.float32)
    img += rng.normal(0, 7, (H, W, 1)).astype(np.float32)
    wy = P.Y_TOP - np.arange(H)[:, None] / P.PPM
    marc = np.array([196, 190, 178], np.float32)
    for lo, hi in ((-20, 0.0), (largh, 99)):
        msk = ((wy >= lo) & (wy < hi)).repeat(W, 1); img[msk] = marc + rng.normal(0, 5, (msk.sum(), 1))
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for lo, hi in ((-20, 0.0), (largh, 99)):
        y0, y1 = max(0, P.w2s(0, hi)[1]), min(H, P.w2s(0, lo)[1])
        for x in range(0, W, 84): d.line([x, y0, x, y1], fill=(176, 170, 158), width=2)
        y = y0
        while y < y1: d.line([0, y, W, y], fill=(176, 170, 158), width=2); y += 84
    ys = P.w2s(0, 0.0)[1]; d.rectangle([0, ys, W, ys + 16], fill=(222, 218, 210)); d.rectangle([0, ys - 8, W, ys], fill=(40, 42, 46))
    ys = P.w2s(0, largh)[1]; d.rectangle([0, ys - 16, W, ys], fill=(222, 218, 210)); d.rectangle([0, ys, W, ys + 8], fill=(40, 42, 46))
    ym = P.w2s(0, largh / 2)[1]
    if continua: d.rectangle([0, ym - 6, W, ym + 6], fill=(240, 240, 235))
    else:
        for x in range(-40, W, 210): d.rectangle([x, ym - 6, x + 125, ym + 6], fill=(240, 240, 235))
    alberi = Image.new('RGBA', (W, H), (0, 0, 0, 0)); da = ImageDraw.Draw(alberi)
    ya = P.w2s(0, largh + 2.2)[1]
    for x in range(120, W, 420): da.ellipse([x - 95 + 26, ya - 95 + 30, x + 95 + 26, ya + 95 + 30], fill=(0, 0, 0, 90))
    alberi = alberi.filter(ImageFilter.GaussianBlur(14)); im.paste(alberi, (0, 0), alberi); d = ImageDraw.Draw(im)
    for x in range(120, W, 420):
        for r, col in ((95, (46, 112, 58)), (75, (62, 138, 70)), (48, (86, 166, 88)), (22, (120, 192, 110))):
            o = (95 - r) * 0.3; d.ellipse([x - r - o, ya - r - o, x + r - o, ya + r - o], fill=col)
    return im.convert('RGBA')

# ---------------------------------------------------------------- geometrie + controlli
def geometrie():
    GEO, MOSSE = {}, {}
    for tp, largh in LARGH.items():
        mv = M.inversione(largh); ok, msg = M.controlla(mv, largh); print('controllo', tp, largh, 'm:', [t for t, _ in mv], msg)
        if not ok: raise SystemExit(f'MANOVRA {tp} NON VALIDA: {msg}')
        g0 = M.segs(mv); p0 = mv[0][1][0]
        if tp == 'I3':
            assert [t for t, _ in mv] == ['avanti_sx', 'indietro_dx', 'avanti_sx', 'avanti_dritto'], 'il copione dice tre manovre'
            g = {1: [M.f(p0, 0, 0, False, 10)], 2: g0[1], 3: g0[2], 4: g0[3], 5: g0[4]}
        else:
            n = sorted(g0)                                    # 1 avanti, 2 indietro, 3 (avanti+indietro ripetuti), 4 ultima avanti, 5 raddrizza
            g = {1: g0[n[0]], 2: g0[n[1]], 3: [s for p in n[2:-2] for s in g0[p]], 4: g0[n[-2]], 5: g0[n[-1]]}
        GEO[tp] = g; MOSSE[tp] = mv
    e_pts, e_pt = M.errore_u(LARGH['I3'])
    if M.ymax(e_pts[-1]) >= LARGH['I3'] or M.ymin(e_pts[-1]) <= 0: raise SystemExit('errore U: sovrapposto al cordolo')
    ERR = {'I3': ([M.f(e_pts[0], 0, M.DM, False), M.m(e_pts, M.DM, False)], e_pt)}
    # traffico: un'auto arriva di fronte nella corsia opposta (verso -x) mentre aspettiamo; centro corsia, a piu' di 15 cm
    yT = LARGH['I3'] * 0.75
    TRAF = {'I3': [{'x0': 16.0, 'x1': -20.0, 'y': yT, 'th': math.pi, 'col': (40, 90, 170)}]}
    if yT - LA / 2 <= LARGH['I3'] / 2 + 0.05 or yT + LA / 2 >= LARGH['I3'] - 0.15: raise SystemExit('traffico fuori dalla sua corsia')
    p_att = GEO['I3'][1][0][0][0]
    noi = P.angoli(*p_att[:3], 0.15)
    for i in range(101):
        xx = 16.0 - 36.0 * i / 100
        if P.sat(noi, P.angoli(*T.centro2asse(xx, yT, math.pi), 0)): raise SystemExit('traffico troppo vicino')
    giri = (sum(1 for t, _ in MOSSE['I5'] if t == 'avanti_sx'), sum(1 for t, _ in MOSSE['I5'] if t == 'indietro_dx'))
    print('controllo traffico ok; strada stretta:', giri, 'avanti/indietro')
    return GEO, ERR, TRAF, giri

# ---------------------------------------------------------------- copione
NUM = ['zero', 'una', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto']
INTRO = ("Devi tornare indietro. Giri tutto a sinistra e... il muso finisce sul marciapiede. "
         "Ecco come si fa l'inversione di marcia senza toccare niente: in tre manovre, e anche quando la strada è stretta. "
         "Poi le regole del quiz: dove è vietata, e a chi dai la precedenza.")

def sezioni(giri):
    return [
 {'nome': 'IN TRE MANOVRE', 'tipo': 'I3', 'titolo': "Prima la regola d'oro. Per l'inversione di marcia non serve una strada larghissima. Se non basta una volta sola, si fa in più manovre, avanti e indietro. Qui ne bastano tre.",
  'passi': [(1, "Uno. Accosta a destra e fermati. Accendi la freccia a sinistra, e tienila accesa per tutta la manovra. Poi guarda: arriva un'auto di fronte. Aspetta. Chi fa l'inversione dà la precedenza a tutti.", ('1', 'Freccia a sinistra, guarda, aspetta', 'precedenza a tutti i veicoli')),
            (2, "Due. Strada libera. Prima marcia, volante tutto a sinistra, e avanti piano. Fermati prima del marciapiede di fronte.", ('2', 'Avanti, volante tutto a sinistra', 'fermati prima del marciapiede')),
            (3, "Tre. Retromarcia, volante tutto a destra, e indietro piano. Il muso si gira ancora verso sinistra. Ti fermi quando hai lo spazio per uscire.", ('3', 'Indietro, volante tutto a destra', "finché hai spazio per girare")),
            (4, "Quattro. Prima marcia, volante tutto a sinistra, e avanti. Questa volta l'auto si mette nel senso opposto.", ('4', 'Avanti, volante tutto a sinistra', 'ora sei nel senso opposto')),
            (5, "Cinque. Raddrizza le ruote e porta l'auto al centro della tua nuova corsia. Spegni la freccia. Fatto.", ('5', 'Raddrizza e spegni la freccia', 'sei nella tua nuova corsia'))],
  'specchi': {'passo': 3, 'frac': 0.0, 'coni': ['dx', 'sx'], 'cieco': False,
              'card': ('GUARDA DIETRO, NON SOLO NEGLI SPECCHI', 'girati: dietro può esserci un pedone'),
              'testo': "Prima della retromarcia, fermo, guarda negli specchietti. Ma girati anche a guardare dietro: sul marciapiede può passare un pedone, e gli specchi non vedono tutto. In retromarcia la precedenza è di tutti."},
  'errori': "L'errore più comune è voler fare tutto in una volta sola. Guarda: su questa strada lo spazio non basta, e il muso arriva sul marciapiede di fronte. Fermati prima e fai retromarcia.",
  'errore_anim': True},
 {'nome': 'SE LA STRADA È STRETTA', 'tipo': 'I5', 'titolo': "E se la strada è più stretta? Il metodo non cambia. Avanti tutto a sinistra, indietro tutto a destra, e lo ripeti finché l'auto è girata.",
  'passi': [(1, "Freccia a sinistra, controlla che non arrivi nessuno da tutte e due le parti. Poi avanti con il volante tutto a sinistra, fino quasi al marciapiede di fronte.", ('1', 'Avanti, tutto a sinistra', 'fino quasi al marciapiede')),
            (2, "Retromarcia, volante tutto a destra, indietro piano. Guarda dietro.", ('2', 'Indietro, tutto a destra', 'guarda dietro')),
            (3, f"Qui lo spazio è poco, quindi ripeti: ancora avanti a sinistra, e ancora indietro a destra. In tutto, su questa strada servono {NUM[giri[0]]} andate avanti e {NUM[giri[1]]} indietro. Non è un errore: è normale.", ('3', 'Ripeti: avanti e indietro', 'ogni volta ti giri di più')),
            (4, "Quando il muso ha spazio, avanti con il volante tutto a sinistra: l'auto si mette nel senso opposto.", ('4', 'Avanti, tutto a sinistra', "l'auto è girata")),
            (5, "Raddrizza, centra l'auto nella corsia, e spegni la freccia.", ('5', 'Raddrizza e riparti', 'nella tua corsia'))],
  'errori': "Rivediamola tutta di seguito. Tante mosse, ma ognuna piccola, lenta e sicura. E la freccia sempre accesa.",
  'etichetta': 'RIPASSO VELOCE', 'min_passo': {3: 9.0}},
]

FINALE = ("Ricapitoliamo. Freccia a sinistra per tutta la manovra. Precedenza a tutti. Avanti tutto a sinistra, indietro tutto a destra, "
          "e ripeti se serve. Prima della retromarcia, girati a guardare dietro. Ma attenzione: in certi posti l'inversione è vietata. Lo vediamo adesso, con le domande vere del quiz.")
RIEPILOGO = [('FRECCIA', 'a sinistra, per tutta la manovra'), ('PRECEDENZA', 'a tutti i veicoli'),
             ('AVANTI', 'volante tutto a sinistra'), ('INDIETRO', 'volante tutto a destra · guarda dietro'),
             ('STRADA STRETTA', 'ripeti avanti e indietro')]

# ---------------------------------------------------------------- montaggio
def main(out, senza_voce):
    GEO, ERR, TRAF, giri = geometrie()
    SEZ = sezioni(giri)
    clips = [('intro', None, None, INTRO)]
    for i, s in enumerate(SEZ):
        clips.append(('titolo', i, None, s['titolo']))
        for p, testo, card in s['passi']:
            clips.append(('passo', i, p, testo))
            if s.get('specchi') and s['specchi']['passo'] == p + 1: clips.append(('specchi', i, None, s['specchi']['testo']))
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
        if c[0] == 'errori': lun = max(lun, 8.0 if sz.get('errore_anim') else 9.0)
        if c[0] == 'passo' and sz['tipo'] == 'I3' and c[2] == 1: lun = max(lun, 9.0)
        if c[0] == 'passo' and c[2] in sz.get('min_passo', {}): lun = max(lun, sz['min_passo'][c[2]])
        if c[0] == 'intro': lun = max(lun, 10.0)
        if c[0] == 'finale': lun = max(lun, 1.0 + len(RIEPILOGO) * 2.6 + 2.0)
        tl.append({'tipo': c[0], 'sez': c[1], 'passo': c[2], 't0': t, 't1': t + lun, 'wav': wav}); t += lun
    fine = t + 1.5
    print('durata', round(fine, 1), 's =', round(fine / 60, 2), 'min')
    if TEMPI:
        cap = [{'t': 0, 'titolo': "L'errore da non fare"}] + [{'t': round(c['t0'], 1), 'titolo': SEZ[c['sez']]['nome'].capitalize()} for c in tl if c['tipo'] == 'titolo'] + \
              [{'t': round(c['t0'], 1), 'titolo': 'Ripasso'} for c in tl if c['tipo'] == 'finale']
        cap[1]['titolo'] = 'Inversione in tre manovre'
        json.dump({'durata': round(fine, 1), 'capitoli': cap}, open(TEMPI, 'w'), ensure_ascii=False, indent=1)
    if SOLO: return

    def fai_sfondo(tp, continua=False):
        P.X_MID, P.Y_TOP = CAM[tp]; return (sfondo_strada(LARGH[tp], continua), P.X_MID, P.Y_TOP)
    sfondi = {s['tipo']: fai_sfondo(s['tipo']) for s in SEZ}
    intro_bg = sfondi['I3']

    T_F = 0.8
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
        sez = SEZ[c['sez']]; tp = sez['tipo']; g = GEO[tp]; passi = sorted(g)
        if c['tipo'] == 'titolo': return g[passi[0]][0][0][0], False
        if c['tipo'] == 'specchi':
            sp = sez['specchi']; return posa_segs(g[sp['passo']], sp['frac'] * 100.0, 100.0)
        if c['tipo'] == 'errori':
            u = tt - c['t0'] - 0.3; dur = c['t1'] - c['t0'] - 2.2
            if tp in ERR: return posa_segs(ERR[tp][0], max(0, u), dur)
            tutti = [s for p in passi for s in g[p]]; return posa_segs(tutti, max(0, u), dur + 1.2)
        p = c['passo']; m0 = c['t0'] + 0.2; m1 = c['t1'] - 0.5
        if tp == 'I3' and p == 1: return g[1][0][0][0], False
        return posa_segs(g[p], max(0, tt - m0), m1 - m0)

    def traffico(c):
        sez = SEZ[c['sez']]
        if c['tipo'] == 'passo' and c['passo'] == 1 and sez['tipo'] in TRAF: return TRAF[sez['tipo']], c['t0'] + 0.5, c['t1'] - 1.2
        return None

    # figure per il quiz finale (stessa grafica del video)
    if FIGURE:
        os.makedirs(FIGURE, exist_ok=True); centri = {}
        g = GEO['I3']; mid3 = g[3][-1][0][len(g[3][-1][0]) // 2]; mid2 = g[2][-1][0][len(g[2][-1][0]) // 2]
        for nome, continua, posa, retro, cars in (('inv_aspetta', False, g[1][0][0][0], False, [(5.0, TRAF['I3'][0]['y'])]),
                                                  ('inv_avanti', False, mid2, False, []), ('inv_retro', False, mid3, True, []),
                                                  ('inv_continua', True, mid2, False, [])):
            base, P.X_MID, P.Y_TOP = fai_sfondo('I3', continua); im = base.copy()
            for xc, yc in cars: P.incolla_auto(im, P.auto_sprite((40, 90, 170)), *T.centro2asse(xc, yc, math.pi))
            x, y, th, st = posa
            P.incolla_auto(im, P.auto_sprite(ROSSO, st, retro, freccia='sx'), x, y, th)
            cx, cy = P.w2s(x + C * math.cos(th), y + C * math.sin(th))
            if continua:
                d = ImageDraw.Draw(im, 'RGBA'); T.disegna_x(d, (x + C * math.cos(th), y + C * math.sin(th)), 1.0, 0.0)
            im.convert('RGB').save(os.path.join(FIGURE, nome + '.png'))
            centri[nome] = [round(cx), round(cy)]
        json.dump(centri, open(os.path.join(FIGURE, 'centri.json'), 'w'))
        print('figure quiz in', FIGURE, centri)
        P.X_MID, P.Y_TOP = CAM['I3']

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
        if c['tipo'] == 'intro': metti(c['t0'] + 3.2, P.tono(220, 0.35, 0.25, 4), 0.8)
    a = np.clip(a, -1, 1)
    with wave.open(MIX, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', MIXN], check=True)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', MIXN, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(CRF), '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-ar', '44100', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    cache, scia, scia_sez = {}, [], None
    F_TIT = P.font(84, 900)
    TIT = 'INVERSIONE DI MARCIA'
    while ImageDraw.Draw(Image.new('RGB', (1, 1))).textlength(TIT, font=F_TIT) > 1460: F_TIT = P.font(F_TIT.size - 4, 900)
    def sprite(ster, retro, blink, col=ROSSO):
        key = (col, round(math.degrees(ster)), retro, blink)
        if key not in cache: cache[key] = P.auto_sprite(col, ster, retro, freccia='sx' if blink else False)
        return cache[key]
    e_segs = ERR['I3'][0]
    for fr in range(int(fine * FPS)):
        tt = fr / FPS
        c = next((c for c in tl if c['t0'] <= tt < c['t1']), tl[-1] if tt >= tl[-1]['t0'] else tl[0])
        if c['tipo'] in ('intro', 'finale'):
            base, P.X_MID, P.Y_TOP = intro_bg; frm = base.copy()
            if c['tipo'] == 'intro':      # hook: l'errore (inversione in una volta sola) nei primi 3 secondi, poi il titolo
                (x, y, th, ster), retro = posa_segs(e_segs, max(0, tt - 0.2), 2.8)
                P.incolla_auto(frm, sprite(ster, retro, (tt * 1.333) % 1 < 0.5), x, y, th)
                d = ImageDraw.Draw(frm, 'RGBA')
                if tt > 2.9: T.disegna_x(d, ERR['I3'][1], P.ease((tt - 2.9) / 0.3), tt)
                if tt < 4.6:
                    k = P.ease((tt - 0.1) / 0.3)
                    d.rounded_rectangle([W / 2 - 330, 60, W / 2 + 330, 170], 30, fill=(214, 64, 69, int(240 * k)))
                    d.text((W / 2, 115), 'SBAGLIATO', font=P.font(80, 900), fill=(255, 255, 255, int(255 * k)), anchor='mm')
                else:                     # dopo l'errore: titolo e cosa vedrai
                    k = P.ease((tt - 4.6) / 0.5)
                    ov = Image.new('RGBA', (W, H), (8, 20, 40, int(120 * k))); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
                    d.rounded_rectangle([W / 2 - 780, 70, W / 2 + 780, 230], 34, fill=GIALLO + (int(255 * k),))
                    d.text((W / 2, 150), TIT, font=F_TIT, fill=SCURO + (int(255 * k),), anchor='mm')
                    d.text((W / 2, 290), "senza toccare niente, vista dall'alto", font=F_MED, fill=(255, 255, 255, int(255 * k)), anchor='mm', stroke_width=3, stroke_fill=(0, 0, 0, int(200 * k)))
                    for j, n in enumerate(['TRE MANOVRE', 'STRADA STRETTA', 'DOVE È VIETATA', 'QUIZ']):
                        kk = P.ease((tt - 5.4 - j * 0.5) / 0.4); xx = W / 2 + (j - 1.5) * 430
                        d.rounded_rectangle([xx - 200, 930, xx + 200, 1010], 20, fill=(11, 95, 176, int(240 * kk)))
                        d.text((xx, 970), n, font=F_XS, fill=(255, 255, 255, int(255 * kk)), anchor='mm')
                P.logo(d); ff.stdin.write(frm.convert('RGB').tobytes()); continue
            ov = Image.new('RGBA', (W, H), (8, 20, 40, 150)); frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            k = P.ease((tt - c['t0']) / 0.5)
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
                P.incolla_auto(frm, sprite(0.0, False, False, col=car['col']), *T.centro2asse(car['x0'] + (car['x1'] - car['x0']) * u, car['y'], car['th']))
        # freccia a sinistra accesa per tutta la manovra (si spegne solo a manovra finita, passo 5 dopo meta')
        fine_man = c['tipo'] == 'passo' and c['passo'] == 5 and tt > (c['t0'] + c['t1']) / 2
        blink = c['tipo'] in ('passo', 'specchi', 'errori', 'titolo') and not fine_man and (tt * 1.333) % 1 < 0.5
        DMs = M.DM
        P.incolla_auto(frm, sprite(ster, retro, blink), x, y, th); d = ImageDraw.Draw(frm, 'RGBA')
        if c['tipo'] == 'titolo':
            k = P.ease((tt - c['t0']) / 0.5) * (1 - P.ease((tt - c['t1'] + 0.6) / 0.6))
            T.titolo_sezione(d, k, c['sez'] + 1, sez['nome'], len(SEZ))
        elif c['tipo'] == 'passo':
            card = next(cd for p, _, cd in sez['passi'] if p == c['passo'])
            P.card_passo(d, tt - c['t0'], card)
            r = ster / DMs
            P.volante(d, W - 140, 140, r * math.pi * 1.5, 'TUTTO A DESTRA' if r < -0.9 else 'A DESTRA' if r < -0.2 else
                      'TUTTO A SINISTRA' if r > 0.9 else 'A SINISTRA' if r > 0.2 else 'DRITTO')
            P.marcia(d, retro)
        elif c['tipo'] == 'specchi':
            sp = sez['specchi']; k = P.ease((tt - c['t0'] - 0.3) / 0.6)
            ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
            for lato in sp['coni']: T.disegna_cono(do, (x, y, th), lato, k)
            frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
            T.card_specchio(d, tt - c['t0'], *sp['card'])
        else:
            T.etichetta_errore(d, P.ease((tt - c['t0']) / 0.4), sez.get('etichetta', 'ERRORE DA EVITARE' if errore else 'ATTENZIONE'),
                               (11, 95, 176) if sez.get('etichetta') else (214, 64, 69))
            if errore and tt > c['t1'] - 2.0: T.disegna_x(d, ERR[tp][1], P.ease((tt - c['t1'] + 2.0) / 0.3), tt)
        if c['tipo'] == 'passo' and tr:
            kk = P.ease((tt - c['t0'] - 2.0) / 0.4) * (1 - P.ease((tt - c['t1'] + 1.6) / 0.4))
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
