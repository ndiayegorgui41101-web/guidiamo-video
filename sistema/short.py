"""Guidiamo - motore degli SHORTS (verticale 1080x1920, 30 fps), in Python puro.
Uso: python3 short.py copione.json out.mp4 [--senza-voce] [--fotogrammi cartella]
copione.json: {"formato": "manovra_uscita_s" | "quiz_cartello" | "frenata", "battute": [
   {"voce": "...", "pausa": 0, "extra": 0.35, "titolo": "TESTO GRANDE IN ALTO", "sotto": "riga piccola"}, ...], ...campi del formato}
- Riusa sprite, sfondi, modello a bicicletta e controllo collisioni di lungo_parcheggio_s / lungo_parcheggi_tutti, cartelli di segnali.py.
- Layout: logo in alto, titolo grande (y 150-520), scena (y 540-1460), sottotitoli sincronizzati (y ~1600). Nessun altro testo sotto l'80%.
- Voce: Chris (voce.tts_molti). Senza LUMENON_API_KEY (o con --senza-voce) i tempi sono stimati (parole / 2,55 s) e il video e' MUTO: non si pubblica.
- Audio a -14 LUFS (normalizza di lungo_quiz_cartelli), primo suono a 0,0 s (whoosh)."""
import json, math, os, re, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lungo_parcheggio_s as P
import lungo_parcheggi_tutti as T
import segnali as SG
from lungo_quiz_cartelli import normalizza, lufs

W, H, FPS, SR = 1080, 1920, 30, 44100
SY0, SH = 540, 920                                  # scena: y 540..1460
GIALLO, BIANCO, SCURO, BLU, ROSSO = P.GIALLO, P.BIANCO, P.SCURO, P.BLU, P.ROSSO
VERDE, ROSSO_UI, NAVY = (29, 154, 78), (214, 64, 69), (10, 22, 42)
font = P.font
F_SUB = font(64, 900)

# ------------------------------------------------------------------ testo che sta sempre nel riquadro
def a_capo(d, testo, f, larg):
    righe, riga = [], ''
    for p in testo.split():
        prova = (riga + ' ' + p).strip()
        if d.textlength(prova, font=f) <= larg or not riga: riga = prova
        else: righe.append(riga); riga = p
    if riga: righe.append(riga)
    return righe

def testo_box(d, testo, box, fmax, fmin=34, peso=900, col=BIANCO, stroke=0, sfill=(0, 0, 0), interl=1.12, max_righe=3, centro=True):
    """scrive testo dentro box (x0,y0,x1,y1) riducendo il font finche' entra. Ritorna il font usato. Errore se non entra."""
    x0, y0, x1, y1 = box; size = fmax
    while True:
        f = font(size, peso); righe = a_capo(d, testo, f, x1 - x0 - 2 * stroke)
        alt = len(righe) * size * interl
        if (len(righe) <= max_righe and alt <= y1 - y0 and all(d.textlength(r, font=f) <= x1 - x0 for r in righe)) or size <= fmin: break
        size -= 2
    if size <= fmin and (alt > y1 - y0 or len(righe) > max_righe): raise ValueError(f'testo troppo lungo per il riquadro: {testo!r}')
    y = (y0 + y1) / 2 - alt / 2 + size * interl / 2
    for r in righe:
        d.text(((x0 + x1) / 2 if centro else x0, y), r, font=f, fill=col, anchor='mm' if centro else 'lm', stroke_width=stroke, stroke_fill=sfill)
        y += size * interl
    return f

# ------------------------------------------------------------------ timeline, voce, sottotitoli
def tempi_battute(battute, senza_voce):
    testi = [b.get('voce', '') for b in battute]
    voci = None
    if not senza_voce and os.environ.get('LUMENON_API_KEY'):
        from voce import tts_molti
        voci = tts_molti(testi)
    if voci is None: voci = [(None, len(t.split()) / 2.55 if t.strip() else 0.0) for t in testi]
    t, out = 0.12, []
    for b, (wav, dur) in zip(battute, voci):
        lun = max(dur + b.get('extra', 0.35), b.get('pausa', 0), b.get('min', 0))
        out.append({'t0': t, 't1': t + lun, 'dur': dur, 'wav': wav}); t += lun
    return out, voci[0][0] is not None or not any(testi)

def pezzi_sottotitoli(testo, dur, t0):
    """divide la battuta in pezzi di 2-4 parole; tempo proporzionale ai caratteri (la voce di Chris ha ritmo regolare)"""
    parole = testo.split(); pezzi, cur = [], []
    for p in parole:
        cur.append(p)
        if len(cur) >= 4 or (len(cur) >= 2 and re.search(r'[.,:;?!]$', p)) or len(' '.join(cur)) > 20: pezzi.append(' '.join(cur)); cur = []
    if cur:
        if pezzi and len(cur) == 1: pezzi[-1] += ' ' + cur[0]
        else: pezzi.append(' '.join(cur))
    tot = sum(len(p) + 3 for p in pezzi) or 1; t, out = t0, []
    for p in pezzi:
        dt = dur * (len(p) + 3) / tot; out.append((t, t + dt, p)); t += dt
    return out

def disegna_sottotitolo(d, testo):
    f = F_SUB; size = 64
    while d.textlength(testo, font=f) > 980 and size > 44: size -= 2; f = font(size, 900)
    righe = a_capo(d, testo, f, 980)
    y = 1600 - (len(righe) - 1) * size * 0.6
    for r in righe:
        d.text((W / 2, y), r, font=f, fill=BIANCO, anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0)); y += size * 1.2

def logo(d):
    d.rounded_rectangle([W / 2 - 140, 56, W / 2 + 140, 112], 28, fill=BLU)
    d.text((W / 2, 84), 'GUIDIAMO', font=font(34, 800), fill=BIANCO, anchor='mm')

def titolo_alto(d, b, u):
    """titolo grande della battuta (box giallo) + riga sotto; entra con un piccolo slide"""
    if not b.get('titolo'): return
    k = P.ease(u / 0.3); dy = (1 - k) * 30; a = int(255 * k)
    box = [50, 150 + dy, W - 50, 400 + dy] if b.get('sotto') else [50, 170 + dy, W - 50, 500 + dy]
    d.rounded_rectangle(box, 34, fill=GIALLO + (a,))
    testo_box(d, b['titolo'], (box[0] + 36, box[1] + 18, box[2] - 36, box[3] - 18), 104, 44, 900, SCURO + (a,), max_righe=2)
    if b.get('sotto'):
        testo_box(d, b['sotto'], (60, 418 + dy, W - 60, 520 + dy), 54, 34, 800, (255, 255, 255, a), max_righe=2)

# ------------------------------------------------------------------ audio
def clacson(d=0.38):
    """colpo breve di clacson: due toni (circa 415 e 523 Hz) saturati, attacco 10 ms, coda 40 ms"""
    t = np.arange(int(SR * d)) / SR
    s = np.tanh(2.2 * (np.sin(2 * np.pi * 415 * t) + 0.8 * np.sin(2 * np.pi * 523 * t)))
    env = np.minimum(1, np.minimum(t / 0.01, (d - t) / 0.04))
    return (0.32 * s * env).astype(np.float32)

def sirena(dur=3.2):
    """sirena bitonale lontana (due note alternate), volume basso con dissolvenza: resta sotto la voce"""
    t = np.arange(int(SR * dur)) / SR; f = np.where((t / .55).astype(int) % 2 == 0, 392.0, 660.0); ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) + .35 * np.sin(2 * ph) + .15 * np.sin(3 * ph); return (.10 * s * np.minimum(1, t / .08) * np.minimum(1, (dur - t) / .9)).astype(np.float32)

def mix_audio(tl, voci, extra_sfx, fine, out_wav):
    a = np.zeros(int(SR * (fine + 0.5)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    metti(0.0, P.whoosh(), 0.55)                                  # primo suono subito
    for i, (seg, (wav, _)) in enumerate(zip(tl, voci)):
        if wav: metti(seg['t0'], P.leggi_wav(wav))
        if i: metti(seg['t0'] - 0.2, P.whoosh(), 0.35)
    for t0, kind in extra_sfx:
        metti(t0, {'tick': P.tono(1500, 0.06, 0.35, 40), 'ding': P.ding(), 'click': P.click(), 'buzz': P.tono(180, 0.35, 0.3, 6), 'clacson': clacson(), 'sirena': sirena()}[kind], 0.7)
    a = np.clip(a, -1, 1)
    with wave.open(out_wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())

# ------------------------------------------------------------------ FORMATO: uscita dal parcheggio a S (vista dall'alto)
class UscitaS:
    """auto rossa parcheggiata a S; freccia sinistra, specchietto/angolo cieco, passa un'auto (precedenza), esce e raddrizza nella corsia."""
    MEZZERIA, CORDOLO = 5.8, 0.0
    def __init__(self, cp):
        P.W, P.H, P.PPM, P.Y_TOP = W, SH, 72.0, 11.05
        gS, statS, xA, xB = T.manovra_s()
        self.fin = gS[5][-1][0][-1]
        x, y, th, _ = self.fin
        cols = T.COLORI
        self.statici = statS + [(xA + T.L + 1.2, P.Y_PARK, 0.0, cols[4]), (xB - T.L - 1.2, P.Y_PARK, 0.0, cols[2])]
        self.segs3, self.segs4, info = self.cerca_uscita()
        P.X_MID = x + P.C_OFF + 3.85
        self.traffico = {'x0': P.X_MID - 12.5, 'x1': P.X_MID + 12.5, 'y': P.Y_LANE}
        self.verifica()
        print('uscita S ok:', info)
        base = P.sfondo().convert('RGBA'); T.auto_ferme(base, self.statici); self.base = base
        self.cache = {}

    def cerca_uscita(self):
        DM, R = P.DELTA_MAX, P.R; x, y, th, _ = self.fin; best = None
        for ind in (0.3, 0.5, 0.7, 0.9):
            for ang in range(36, 60):
                p0 = P.integra(x, y, th, -ind, 0, 30)
                a1 = P.integra(*p0[-1], math.radians(ang) * R, 1 / R, 90)
                a2 = P.integra(*a1[-1], math.radians(ang) * R, -1 / R, 90)
                p3 = P.integra(*a2[-1], 2.5, 0, 30)
                s3 = [T.m(p0, 0.0, True), T.f(p0[-1], 0, DM, False), T.m(a1, DM, False)]
                s4 = [T.f(a1[-1], DM, -DM, False), T.m(a2, -DM, False), T.f(a2[-1], -DM, 0, False), T.m(p3, 0.0, False)]
                ok, _ = T.controlla({3: s3, 4: s4}, self.statici, 0.15, bordo_alto=self.MEZZERIA - 0.15, bordo_basso=self.CORDOLO + 0.15)
                if not ok: continue
                err = abs(a2[-1][1] - P.Y_LANE)
                if best is None or (err, ind) < best[0]: best = ((err, ind), s3, s4, f'indietro {ind} m, sterzata {ang} gradi, errore dal centro corsia {err:.2f} m')
        if best is None: raise SystemExit('USCITA S: nessuna traiettoria senza urti e dentro la corsia')
        return best[1], best[2], best[3]

    def verifica(self):
        """controlli di sicurezza: margine 15 cm dalle auto, cordolo > 15 cm, mai oltre la mezzeria, traffico nella sua corsia e lontano 15 cm"""
        pts = [q for s in self.segs3 + self.segs4 for q in s[0]]
        assert min(min(c[1] for c in P.angoli(*q[:3])) for q in pts) > self.CORDOLO + 0.15
        assert max(max(c[1] for c in P.angoli(*q[:3])) for q in pts) < self.MEZZERIA - 0.15
        assert min(c[1] for c in P.angoli(*self.fin[:3])) > 0.15, 'auto parcheggiata troppo vicina al cordolo'
        tr = self.traffico
        assert 2.45 + P.LAR / 2 < tr['y'] < self.MEZZERIA - P.LAR / 2, 'auto in transito fuori dalla sua corsia'
        if not T.traffico_ok(self.fin, [tr]): raise SystemExit('traffico troppo vicino alla nostra auto')
        for x, y, th, _ in self.statici:
            if not T.traffico_ok(T.centro2asse(x, y, th), [tr]): raise SystemExit('traffico troppo vicino a un\'auto parcheggiata')

    def posa(self, segs, u, durata, T_F=0.6):
        nf = sum(1 for s in segs if s[1] == 'f'); tm = max(0.6, durata - nf * T_F)
        lun = [sum(math.dist(a[:2], b[:2]) for a, b in zip(s[0], s[0][1:])) for s in segs if s[1] == 'm']
        tot = sum(lun) or 1; i_m = 0
        for pts, k, retro in segs:
            d = T_F if k == 'f' else tm * lun[i_m] / tot
            if u < d:
                fr = u / d if k == 'f' else P.ease(u / d)
                return (*pts[int(fr * (len(pts) - 1))], retro)
            u -= d
            if k == 'm': i_m += 1
        pts, k, retro = segs[-1]; return (*pts[-1], False)

    def frame(self, tt, i, u, tl):
        x, y, th, st = self.fin; retro = False
        if i == 3: x, y, th, st, retro = self.posa(self.segs3, u - 0.3, tl[3]['t1'] - tl[3]['t0'] - 0.5)
        elif i == 4: x, y, th, st, retro = self.posa(self.segs4, u - 0.2, tl[4]['t1'] - tl[4]['t0'] - 0.2)
        elif i > 4: x, y, th, st, retro = self.posa(self.segs4, 999, 1)
        if i > 4: st = 0.0
        frm = self.base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        if i == 2:                                                  # specchietto + angolo cieco, auto che passa
            # livello trasparente: ImageDraw su un'immagine RGBA sostituisce i pixel (non li fonde), e in dissolvenza
            # cono e angolo cieco diventavano riquadri scuri (si vedeva il fondo blu). Ora si fondono davvero.
            ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
            k = P.ease(u / 0.4); T.disegna_cono(do, (x, y, th), 'sx', k); T.disegna_cieco(do, (x, y, th), k, tt)
            frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
        if i == 2:
            durp = tl[2]['t1'] - tl[2]['t0']; fr = min(1, max(0, (u - 0.6) / max(1.0, durp - 0.9)))
            xx = self.traffico['x0'] + (self.traffico['x1'] - self.traffico['x0']) * fr
            key = ('tr',)
            if key not in self.cache: self.cache[key] = P.auto_sprite(T.COLORI[5])
            P.incolla_auto(frm, self.cache[key], *T.centro2asse(xx, self.traffico['y'], 0.0))
            d = ImageDraw.Draw(frm, 'RGBA')
            if 0.05 < fr < 0.95:
                px, py = P.w2s(xx, self.traffico['y'] + 1.75)
                d.text((px, py), 'PRECEDENZA', font=font(44, 900), fill=GIALLO, anchor='mm', stroke_width=7, stroke_fill=(0, 0, 0))
        blink = 1 <= i <= 4 and (tt * 1.4) % 1 < 0.5
        key = (round(math.degrees(st)), retro, blink)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, st, retro, freno=False, freccia='sx' if blink else False)
        P.incolla_auto(frm, self.cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i >= 3:
            P.volante(d, W - 130, 130, st / P.DELTA_MAX * math.pi * 1.5, 'TUTTO A SINISTRA' if st > 0.2 else 'TUTTO A DESTRA' if st < -0.2 else 'DRITTO')
            d.rounded_rectangle([W - 330, 70, W - 250, 150], 18, fill=(18, 22, 30, 210))
            d.text((W - 290, 110), 'R' if retro else 'D', font=font(50, 800), fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')
        return frm, (i >= 1 and blink and int(tt * 1.4 * 2) != int((tt - 1 / FPS) * 1.4 * 2))

# ------------------------------------------------------------------ FORMATO: quiz cartello (cosa significa? + vero/falso)
class QuizCartello:
    def __init__(self, cp):
        self.cp = cp
        sp = SG.segnale(cp['segnale'], 420, cp.get('valore'))
        self.sp, self.pad = SG.con_ombra(sp)
        bg = np.zeros((SH, W, 3), np.float32); yy = np.linspace(0, 1, SH)[:, None, None]
        bg[:] = np.array([18, 52, 96]) * (1 - yy) + np.array([8, 22, 44]) * yy
        self.bg = Image.fromarray(bg.astype(np.uint8)).convert('RGBA')
        d = ImageDraw.Draw(self.bg, 'RGBA')
        for r in range(0, 900, 90): d.ellipse([W / 2 - r, 300 - r, W / 2 + r, 300 + r], outline=(255, 255, 255, 10), width=2)

    def frame(self, tt, i, u, tl):
        cp = self.cp; frm = self.bg.copy(); d = ImageDraw.Draw(frm, 'RGBA'); sfx = False
        fasi = cp['fasi']                       # indici: domanda, pausa1, risposta, vf_domanda, pausa2, vf_risposta
        # cartello: pop-in, poi piu' piccolo nella parte vero/falso
        if cp.get('confronto') and i >= fasi['vf_risposta']: return self.frame_confronto(i, u, tl)
        k = P.ease((tt - 0.05) / 0.35); scala = (0.6 + 0.4 * k) * (0.62 if i >= fasi['vf'] else 1.0)
        sp = self.sp.resize((max(1, int(self.sp.width * scala)), max(1, int(self.sp.height * scala))), Image.LANCZOS)
        cy = 280 if i < fasi['vf'] else 170
        frm.alpha_composite(sp, (int(W / 2 - sp.width / 2 + 6), int(cy - sp.height / 2 + 8)))
        d = ImageDraw.Draw(frm, 'RGBA')
        if i < fasi['vf']:
            rivela = i >= fasi['risposta']
            for j, opz in enumerate(cp['opzioni']):
                y0 = 540 + j * 120; kk = P.ease((tt - 0.3 - j * 0.12) / 0.3)
                giusta = j == cp['giusta']
                col = (VERDE if giusta else (70, 78, 92)) if rivela else (255, 255, 255)
                d.rounded_rectangle([90, y0, W - 90, y0 + 100], 26, fill=col + (int(240 * kk),))
                d.rounded_rectangle([110, y0 + 14, 182, y0 + 86], 18, fill=(BLU if not rivela else (255, 255, 255)) + (int(255 * kk),))
                d.text((146, y0 + 50), 'ABC'[j], font=font(50, 900), fill=(GIALLO if not rivela else SCURO) + (int(255 * kk),), anchor='mm')
                testo_box(d, opz, (205, y0 + 8, W - 110, y0 + 92), 52, 34, 800, ((BIANCO if rivela else SCURO) + (int(255 * kk),)), max_righe=1, centro=False)
        else:
            rivela = i >= fasi['vf_risposta']
            d.rounded_rectangle([70, 330, W - 70, 640], 30, fill=(255, 255, 255, 240))
            testo_box(d, cp['vf_testo'], (110, 350, W - 110, 620), 60, 36, 800, SCURO, max_righe=4)
            for j, (lab, val) in enumerate((('VERO', True), ('FALSO', False))):
                x0 = 90 + j * 470; on = rivela and val == cp['vf_giusta']
                col = (VERDE if val else ROSSO_UI) if on else ((90, 96, 108) if rivela else (255, 255, 255))
                d.rounded_rectangle([x0, 690, x0 + 430, 820], 30, fill=col + (240,))
                d.text((x0 + 215, 755), lab, font=font(70, 900), fill=BIANCO if (on or rivela) else SCURO, anchor='mm')
        # conto alla rovescia nelle pause
        if i in (fasi['pausa1'], fasi['pausa2']):
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cyy = (880, 280) if i == fasi['pausa1'] else (860, 170)
            d.ellipse([cx - 62, cyy - 62, cx + 62, cyy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cyy - 62, cx + 62, cyy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cyy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u * 1) != int((u - 1 / FPS) * 1) and u > 0.05
        return frm, sfx

    def frame_confronto(self, i, u, tl):
        """finale: i due cartelli che si confondono, affiancati, con il loro nome ufficiale (cp['confronto'])"""
        cf = self.cp['confronto']; frm = self.bg.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        if not hasattr(self, 'sp2'):
            self.sp2 = [SG.con_ombra(SG.segnale(t, 340, cf.get('valori', [None, None])[j]))[0] for j, t in enumerate(cf['segnali'])]
        for j, (sp, nome, nota) in enumerate(zip(self.sp2, cf['nomi'], cf['note'])):
            k = P.ease((u - 0.15 - j * 0.35) / 0.4); cx = 280 + j * 520
            if k <= 0: continue
            spk = sp.resize((max(1, int(sp.width * (0.7 + 0.3 * k))), max(1, int(sp.height * (0.7 + 0.3 * k)))), Image.LANCZOS)
            a = Image.new('RGBA', spk.size, (0, 0, 0, 0)); spk = Image.blend(a, spk, k)
            frm.alpha_composite(spk, (int(cx - spk.width / 2), int(300 - spk.height / 2)))
            d = ImageDraw.Draw(frm, 'RGBA')
            col = (VERDE if j == cf.get('evidenzia', -1) else (255, 255, 255))
            d.rounded_rectangle([cx - 240, 520, cx + 240, 640], 26, fill=col + (int(235 * k),))
            testo_box(d, nome, (cx - 220, 528, cx + 220, 632), 50, 30, 900, (SCURO if col == (255, 255, 255) else BIANCO) + (int(255 * k),), max_righe=2)
            testo_box(d, nota, (cx - 240, 660, cx + 240, 800), 44, 28, 800, (255, 255, 255, int(255 * k)), max_righe=3)
        d.line([W / 2, 140, W / 2, 800], fill=(255, 255, 255, 60), width=4)
        return frm, False

# ------------------------------------------------------------------ FORMATO: frenata 50 vs 100 (due corsie stesso senso, vista dall'alto)
class Frenata:
    A = 7.0                                            # decelerazione usata SOLO per l'animazione (a schermo nessun numero in metri)
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.X_MID = W, SH, 14.0, 0.0
        self.v = [50 / 3.6, 100 / 3.6]; self.xl = [1.75, -1.75]  # 50 nella corsia di destra, 100 in quella di sinistra (stesso senso)
        self.stop = [v * v / (2 * self.A) for v in self.v]
        P.Y_TOP = self.stop[1] + P.LUN + 2.5
        P.PPM = SH / (P.Y_TOP + 6.0)
        assert abs(self.stop[1] / self.stop[0] - 4) < 1e-9
        self.base = self.sfondo(); self.cache = {}

    def sfondo(self):
        rng = np.random.default_rng(3)
        img = np.zeros((SH, W, 3), np.float32) + np.array([82, 132, 70], np.float32) + rng.normal(0, 6, (SH, W, 1))
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
        xa, xb = P.w2s(-4.2, 0)[0], P.w2s(4.2, 0)[0]
        d.rectangle([xa, 0, xb, SH], fill=(62, 65, 70))
        for xm in (-3.5, 3.5): x = P.w2s(xm, 0)[0]; d.rectangle([x - 2, 0, x + 2, SH], fill=(235, 235, 230))
        x = P.w2s(0, 0)[0]
        for y in range(-30, SH, 70): d.rectangle([x - 2, y, x + 2, y + 40], fill=(235, 235, 230))
        for yy in range(int(-10), int(P.Y_TOP) + 5, 9):                  # alberi ai lati
            for xx in (-7.5, 7.5):
                cx, cy = P.w2s(xx, yy); d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=(46, 104, 52)); d.ellipse([cx - 15, cy - 18, cx + 10, cy + 6], fill=(70, 140, 72))
        return im

    def pos(self, j, tw):
        v = self.v[j]
        if tw < 0: return v * tw, False
        tb = v / self.A
        if tw >= tb: return self.stop[j], tw < tb + 0.4
        return v * tw - self.A * tw * tw / 2, True

    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']; frm = self.base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        t_frena = tl[f['via']]['t0'] + 1.4
        t_fine = tl[f['ferme']]['t0'] + self.cp.get('t_stop', 3.0)
        sp = (self.v[1] / self.A) / max(1.0, t_fine - t_frena)            # secondi reali per secondo a schermo (rallentatore)
        tw = (tt - t_frena) * sp
        if i < f['via']: tw = -99
        yl = P.w2s(0, 0)[1]
        for xx in range(int(P.w2s(-10.0, 0)[0]), int(P.w2s(3.5, 0)[0]), 30): d.line([xx, yl, xx + 16, yl], fill=GIALLO, width=6)
        d.text((P.w2s(-10.3, 0)[0], yl), 'FRENA', font=font(40, 900), fill=GIALLO, anchor='rm', stroke_width=6, stroke_fill=(0, 0, 0))
        for j in range(2):
            s, freno = self.pos(j, tw)
            y_front = s
            yc = y_front - P.LUN / 2; xr, yr = self.xl[j], yc - P.C_OFF
            if tw > 0:                                                    # scia della frenata: dal punto FRENA al muso
                col = [(120, 230, 140, 150), (255, 110, 110, 150)][j]
                xa_, _ = P.w2s(self.xl[j] - 0.9, 0); xb_, _ = P.w2s(self.xl[j] + 0.9, 0)
                d.rectangle([xa_, P.w2s(0, y_front)[1], xb_, P.w2s(0, 0)[1]], fill=col)
            key = (j, freno)
            if key not in self.cache: self.cache[key] = P.auto_sprite([(64, 120, 196), ROSSO][j], 0.0, False, freno=freno)
            if tw > -98: P.incolla_auto(frm, self.cache[key], xr, yr, math.pi / 2)
            d = ImageDraw.Draw(frm, 'RGBA')
            lab = ['50 km/h', '100 km/h'][j]
            if tw > -98:
                lato = 1 if j == 0 else -1                                # 50 a destra della strada, 100 a sinistra
                px, py = P.w2s(lato * 6.0, y_front - P.LUN / 2)
                if py < SH - 20: d.text((px, py), lab.split()[0], font=font(48, 900), fill=BIANCO, anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0))
            else:
                px, py = P.w2s((1 if j == 0 else -1) * 6.0, -3.2); d.text((px, py), lab.split()[0], font=font(44, 900), fill=BIANCO, anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0))
        if i >= f['ferme'] and tw >= self.v[0] / self.A:                  # parentesi 1x e 4x
            for j, (lab, col) in enumerate((('1×', (120, 230, 140)), ('4×', (255, 120, 120)))):
                if j == 1 and tw < self.v[1] / self.A: continue
                xs = P.w2s(9.5 if j == 0 else -9.5, 0)[0]; y0, y1 = P.w2s(0, 0)[1], P.w2s(0, self.stop[j])[1]
                d.line([xs, y0, xs, y1], fill=col, width=8)
                for yy in (y0, y1): d.line([xs - 18, yy, xs + 18, yy], fill=col, width=8)
                d.text((xs + (24 if j == 0 else -24), (y0 + y1) / 2), lab, font=font(76, 900), fill=col, anchor='lm' if j == 0 else 'rm', stroke_width=7, stroke_fill=(0, 0, 0))
        return frm, False

# ------------------------------------------------------------------ utilita' comune: posa lungo una lista di tratti (punti, tipo, retro)
def posa_segs(segs, u, durata, T_F=0.6):
    """posa (x, y, th, sterzo, retro) dopo u secondi su una lista di tratti che dura 'durata' s (fermate 'f' a durata fissa)"""
    if u <= 0: pts, k, retro = segs[0]; return (*pts[0], retro)
    nf = sum(1 for s in segs if s[1] == 'f'); tm = max(0.6, durata - nf * T_F)
    lun = [sum(math.dist(a[:2], b[:2]) for a, b in zip(s[0], s[0][1:])) for s in segs if s[1] == 'm']
    tot = sum(lun) or 1; i_m = 0
    for pts, k, retro in segs:
        d = T_F if k == 'f' else tm * lun[i_m] / tot
        if u < d:
            fr = u / d if k == 'f' else P.ease(u / d)
            q = fr * (len(pts) - 1); i = min(int(q), len(pts) - 2) if len(pts) > 1 else 0; b = pts[min(i + 1, len(pts) - 1)]      # interpolazione tra i punti (4/1/2027): nei tratti lenti niente scatti
            return (*(a_ + (b_ - a_) * (q - i) for a_, b_ in zip(pts[i], b)), retro)
        u -= d
        if k == 'm': i_m += 1
    pts, k, retro = segs[-1]; return (*pts[-1], retro)

# ------------------------------------------------------------------ FORMATO: pettine in retromarcia entrato storto + correzione in 3 mosse (vista dall'alto)
class CorrezionePettine:
    """riusa T.manovra_correzione (ricerca automatica + controllo: 15 cm dalle auto, mai oltre il fondo/la fila opposta).
    battute: 0 arrivo, 1 entra storto (si ferma, linea in rosso), 2 avanti tutto a sinistra, 3 indietro tutto a destra, 4 dritto in fondo, 5+ fermo."""
    def __init__(self, cp):
        self.cp = cp
        T.W, T.H = W, SH
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, 80.0, 0.75, 11.3
        _, self.statici = T.manovra_pettine_retro()
        g = T.manovra_correzione(self.statici)
        ok, msg = T.controlla(g, self.statici, 0.15, bordo_alto=11.4, bordo_basso=0.1)
        if not ok: raise SystemExit('CORREZIONE: ' + msg)
        s1 = g[1]
        self.fasi = {0: s1[:2], 1: s1[2:], 2: g[2], 3: g[3], 4: g[4]}
        fin1 = s1[-1][0][-1]
        dist = {lx: min(abs(c[0] - lx) for c in P.angoli(*fin1[:3])) for lx in (-1.25, 1.25)}
        self.linea = min(dist, key=dist.get)                         # la linea che si avvicina (si colora di rosso)
        self.d_avanti = sum(math.dist(a[:2], b[:2]) for a, b in zip(g[2][-1][0], g[2][-1][0][1:]))
        print(f'correzione ok: linea vicina x={self.linea} a {dist[self.linea]:.2f} m, avanti {self.d_avanti:.2f} m')
        base = T.sfondo_parcheggio(90); T.auto_ferme(base, self.statici); self.base = base; self.cache = {}

    def frame(self, tt, i, u, tl):
        dur = tl[min(i, len(tl) - 1)]['t1'] - tl[min(i, len(tl) - 1)]['t0']
        if i in self.fasi: x, y, th, st, retro = posa_segs(self.fasi[i], u - 0.2, dur - (0.9 if i == 1 else 0.6))
        else: x, y, th, st, retro = posa_segs(self.fasi[4], 999, 1); st = 0.0
        frm = self.base.copy()
        if i == 1 and u > dur * 0.55:                                 # la linea che si avvicina lampeggia in rosso
            ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
            a = int(200 * (0.5 + 0.5 * math.sin(tt * 9)))
            do.line([P.w2s(self.linea, 0), P.w2s(self.linea, 5)], fill=(255, 60, 60, a), width=16)
            frm.alpha_composite(ov)
        key = (round(math.degrees(st)), retro)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, st, retro)
        P.incolla_auto(frm, self.cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i == 1 and u > dur * 0.55:
            px, py = P.w2s(self.linea + (1.6 if self.linea > 0 else -1.6), 6.2)
            d.text((px, py), 'STORTO!', font=font(54, 900), fill=(255, 80, 80), anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        if 2 <= i <= 4:
            P.volante(d, W - 130, 130, st / P.DELTA_MAX * math.pi * 1.5, 'TUTTO A SINISTRA' if st > 0.2 else 'TUTTO A DESTRA' if st < -0.2 else 'DRITTO')
            d.rounded_rectangle([W - 330, 70, W - 250, 150], 18, fill=(18, 22, 30, 210))
            d.text((W - 290, 110), 'R' if retro else '1ª', font=font(46, 800), fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')
        return frm, False

# ------------------------------------------------------------------ FORMATO: pioggia in autostrada (limite 110, aquaplaning) - vista dall'alto
class Pioggia:
    """autostrada a 2 corsie + corsia d'emergenza, guida a destra: l'auto resta al centro della corsia di destra.
    cp['fasi']: limite (compare il cartello 110 e il tachimetro scende), gomma (una gomma che scivola sull'acqua),
    confronto (gomma nuova vs consumata), fine. Solo fatti dei quiz ministeriali (aquaplaning, limiti con pioggia)."""
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, 64.0, 0.0, SH / 64.0
        self.xc = 1.875                                           # centro della corsia di destra (corsie 0..3,75 m)
        assert 0 < self.xc - P.LAR / 2 and self.xc + P.LAR / 2 < 3.75, 'auto fuori dalla corsia di destra'
        rng = np.random.default_rng(7)
        self.gocce = rng.uniform([0, 0], [W + 200, SH], (240, 2)); self.vg = rng.uniform(1400, 2000, 240)
        self.base = self.sfondo(); self.cache = {}

    def sfondo(self):
        rng = np.random.default_rng(5)
        img = np.zeros((SH, W, 3), np.float32) + np.array([70, 112, 62], np.float32) + rng.normal(0, 6, (SH, W, 1))
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
        X = lambda xm: P.w2s(xm, 0)[0]
        d.rectangle([X(-4.6), 0, X(6.6), SH], fill=(58, 62, 68))           # asfalto bagnato: piu' scuro
        d.rectangle([X(-5.2), 0, X(-4.6), SH], fill=(170, 172, 176))       # guardrail spartitraffico
        for xm in (-3.75, 6.25): d.rectangle([X(xm) - 4, 0, X(xm) + 4, SH], fill=(235, 235, 230))   # linee continue di margine
        d.rectangle([X(3.75) - 4, 0, X(3.75) + 4, SH], fill=(235, 235, 230))                       # linea continua corsia d'emergenza
        return im

    def tachimetro(self, d, v, col):
        cx, cy = 140, 140
        d.ellipse([cx - 100, cy - 100, cx + 100, cy + 100], fill=(18, 22, 30, 225), outline=col, width=10)
        d.text((cx, cy - 10), str(v), font=font(78, 900), fill=col, anchor='mm')
        d.text((cx, cy + 52), 'km/h', font=font(30, 800), fill=BIANCO, anchor='mm')

    def gomma(self, d, box, nuova, titolo, col_tit, tt=0.0):
        """ruota vista di lato su asfalto bagnato (marcia verso destra). nuova: battistrada profondo, la ruota appoggia
        sull'asfalto e l'acqua resta ai lati. consumata: battistrada quasi liscio, la ruota sale sullo strato d'acqua."""
        x0, y0, x1, y1 = box; BLU_A, NERO = (70, 150, 230), (30, 30, 34)
        d.rounded_rectangle(box, 28, fill=(255, 255, 255, 236))
        testo_box(d, titolo, (x0 + 16, y0 + 10, x1 - 16, y0 + 80), 44, 28, 900, col_tit, max_righe=1)
        ya, acqua = y1 - 60, 24; cx = (x0 + x1) / 2
        r = min(125, (x1 - x0) / 2 - 50, (ya - y0 - 110) / 2)
        d.rectangle([x0 + 18, ya, x1 - 18, y1 - 20], fill=(70, 72, 78))              # asfalto
        cy = ya - r if nuova else ya - acqua - r
        if nuova:                                                                      # acqua ai lati, sotto la ruota asfalto
            d.rectangle([x0 + 18, ya - acqua, cx - r * 0.45, ya], fill=BLU_A); d.rectangle([cx + r * 0.45, ya - acqua, x1 - 18, ya], fill=BLU_A)
            for k in range(5):                                                         # spruzzi dietro la ruota
                a = math.radians(200 + k * 12); rr = r + 18 + 10 * ((tt * 3 + k) % 1)
                d.ellipse([cx + rr * math.cos(a) - 7, cy - rr * math.sin(a) * 0.4 + r * 0.55 - 7, cx + rr * math.cos(a) + 7, cy - rr * math.sin(a) * 0.4 + r * 0.55 + 7], fill=BLU_A)
        else:                                                                          # strato continuo + cuneo d'acqua davanti
            d.rectangle([x0 + 18, ya - acqua, x1 - 18, ya], fill=BLU_A)
            d.polygon([(cx + r * 0.15, ya - acqua), (cx + r * 1.05, ya - acqua), (cx + r * 0.55, ya - acqua - 26)], fill=BLU_A)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=NERO)
        prof = 22 if nuova else 5; n = 24; rot = tt * 2.0
        for k in range(n):                                                             # tacche del battistrada
            a = rot + 2 * math.pi * k / n; ca, sa = math.cos(a), math.sin(a)
            d.line([cx + (r - prof) * ca, cy + (r - prof) * sa, cx + r * ca, cy + r * sa], fill=(110, 112, 118), width=7)
        d.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], fill=(176, 180, 188))
        d.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16], fill=(120, 124, 132))
        return cy


    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']; frm = self.base.copy()
        ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
        X = lambda xm: P.w2s(xm, 0)[0]
        off = (tt * 22.0 * P.PPM * 0.35) % 160                            # tratteggio che scorre (l'auto avanza)
        for y in range(-160, SH + 160, 160):
            yy = y + off; do.rectangle([X(0) - 4, yy, X(0) + 4, yy + 90], fill=(235, 235, 230, 255))
        for k in range(0, SH, 46): do.line([X(-5.2), (k + off * 2) % SH, X(-4.6), (k + off * 2) % SH], fill=(120, 122, 126, 255), width=3)
        frm.alpha_composite(ov)
        # niente cartello a bordo strada: con la pioggia il limite di 110 vale anche senza segnale (salvo cartelli diversi)
        if 'auto' not in self.cache: self.cache['auto'] = P.auto_sprite(ROSSO)
        yc = P.Y_TOP - 330 / P.PPM
        P.incolla_auto(frm, self.cache['auto'], self.xc, yc - P.C_OFF, math.pi / 2)
        ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); do = ImageDraw.Draw(ov)   # pioggia su livello trasparente
        for (gx, gy), v in zip(self.gocce, self.vg):
            yy = (gy + tt * v) % (SH + 60) - 30; xx = (gx - tt * v * 0.18) % (W + 200) - 100
            do.line([xx, yy, xx + 9, yy - 48], fill=(220, 230, 255, 120), width=3)
        frm.alpha_composite(ov); d = ImageDraw.Draw(frm, 'RGBA')
        v = 130 if i < f['limite'] else (110 if u > 1.0 or i > f['limite'] else 130)
        self.tachimetro(d, v, (255, 90, 90) if v > 110 else (120, 230, 140))
        if i == f['gomma']:
            self.gomma(d, (240, 430, 840, 900), False, "SCIVOLA SULL'ACQUA", ROSSO_UI, tt)
        elif i == f['confronto']:
            k = P.ease(u / 0.4)
            self.gomma(d, (40, 430, 525, 900), True, 'GOMMA NUOVA', VERDE, tt)
            if k > 0.5: self.gomma(d, (555, 430, 1040, 900), False, 'GOMMA CONSUMATA', ROSSO_UI, tt)
        return frm, False

# ------------------------------------------------------------------ FORMATO: parcheggio a S, prima l'errore (ruota sul marciapiede) poi i 4 passi giusti
class ParcheggioSErrore:
    """riusa T.manovra_s (modello a bicicletta, controllo 15 cm) e T.errore_s (traiettoria sbagliata troncata appena la
    ruota posteriore destra arriva sul cordolo: mai mostrata oltre). battute: 0 errore (hook), 1 errore fermo + motivo,
    2..5 passi 1-4 giusti (gS[1], gS[2], gS[3], gS[4]), 6 centrati (gS[5]) e fine."""
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.Y_TOP = W, SH, 66.0, 11.7
        # con la mezzeria a 5,8 m (corsia 3,35 m) il muso, girando tutto a destra in retromarcia, la supera di ~21 cm (misurato 9/12):
        # qui la corsia di marcia e' 3,85 m (mezzeria a 6,3; corsia opposta 3,0 m) e il controllo vuole 15 cm di margine dalla mezzeria
        P.Y_MEZZERIA = 6.3
        self.g, self.statici, xA, xB = T.manovra_s()
        P.X_MID = (xA + T.L / 2 + xB - T.L / 2) / 2
        assert (xA + T.L / 2 - P.X_MID) * P.PPM < W / 2 - 10 and (P.X_MID - xB + T.L / 2) * P.PPM < W / 2 - 10, 'auto ferme fuori inquadratura'
        ok, msg = T.controlla({k: v for k, v in self.g.items()}, self.statici, 0.15, bordo_alto=P.Y_MEZZERIA - 0.15, bordo_basso=0.15)
        if not ok: raise SystemExit('PARCHEGGIO S: ' + msg)
        self.tipo_err = cp.get('errore', 'indietro')          # 'indietro' (ruota sul marciapiede), 'presto' (muso sull'auto davanti), 'vicino' (affiancato a 50 cm)
        if self.tipo_err == 'vicino': self.err, self.punto = errore_s_vicino(self.g, self.statici, cp.get('dy_vicino', 0.5))
        else: self.err, self.punto = (T.errore_s_presto if self.tipo_err == 'presto' else T.errore_s)(self.g, self.statici)
        self.y_auto = self.g[2][0][0][0][1]                    # asse dell'auto affiancata (giusto); l'auto ferma davanti e' a P.Y_PARK
        print(f'parcheggio S ok; errore: ruota sul cordolo in x={self.punto[0]:.2f}')
        base = P.sfondo().convert('RGBA'); T.auto_ferme(base, self.statici); self.base = base; self.cache = {}
        self.fasi = {2: self.g[1], 3: self.g[2], 4: self.g[3], 5: self.g[4], 6: self.g[5]}

    def frame(self, tt, i, u, tl):
        dur = tl[min(i, len(tl) - 1)]['t1'] - tl[min(i, len(tl) - 1)]['t0']
        errore = i <= 1
        if i == 0: x, y, th, st, retro = posa_segs(self.err, u - 0.4, dur - 0.5)
        elif i == 1: x, y, th, st, retro = posa_segs(self.err, 999, 1)
        elif i in self.fasi: x, y, th, st, retro = posa_segs(self.fasi[i], u - 0.2, dur - 0.5)
        else: x, y, th, st, retro = posa_segs(self.g[5], 999, 1); st = 0.0
        frm = self.base.copy()
        blink = (errore or 2 <= i <= 5) and (tt * 1.4) % 1 < 0.5
        key = (round(math.degrees(st)), retro, blink)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, st, retro, freccia=True if blink else False)
        P.incolla_auto(frm, self.cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i == 0 and u > dur - 0.6 or i == 1:
            k = P.ease(((u - (dur - 0.6)) if i == 0 else u + 0.6) / 0.3)
            T.disegna_x(d, self.punto, min(1, k), tt)
            px, py = P.w2s(self.punto[0], -1.0)
            d.text((px, py), 'AUTO DAVANTI!' if self.tipo_err == 'presto' else 'MARCIAPIEDE!', font=font(52, 900), fill=(255, 80, 80), anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        if not errore and i <= 6:
            P.volante(d, W - 130, 130, st / P.DELTA_MAX * math.pi * 1.5, 'TUTTO A SINISTRA' if st > 0.2 else 'TUTTO A DESTRA' if st < -0.2 else 'DRITTO')
            d.rounded_rectangle([W - 330, 70, W - 250, 150], 18, fill=(18, 22, 30, 210))
            d.text((W - 290, 110), 'R' if retro else '1ª', font=font(46, 800), fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')
        if self.tipo_err == 'vicino' and (i == 0 and u < 1.0 or i == 2 and u > dur - 1.6):     # distanza laterale: 50 cm sbagliato, 1 m giusto
            dy = self.cp.get('dy_vicino', 0.5) if i == 0 else 0.0
            ya, yb = P.Y_PARK + P.LAR / 2, self.y_auto - dy - P.LAR / 2
            xa = self.statici[0][0] - 0.6
            (sx, sa), (_, sb) = P.w2s(xa, ya), P.w2s(xa, yb)
            colm = (255, 80, 80) if i == 0 else (90, 230, 130)
            d.line([(sx, sa), (sx, sb)], fill=colm, width=8)
            for yy in (sa, sb): d.line([(sx - 22, yy), (sx + 22, yy)], fill=colm, width=8)
            gap = (yb - ya)
            d.text((sx - 40, (sa + sb) / 2), f'{gap * 100:.0f} cm' if gap < 0.95 else '1 m', font=font(54, 900), fill=colm, anchor='rm', stroke_width=7, stroke_fill=(0, 0, 0))
        if errore:
            d.rounded_rectangle([40, 40, 330, 120], 22, fill=(214, 64, 69, 235))
            d.text((185, 80), 'SBAGLIATO', font=font(44, 900), fill=BIANCO, anchor='mm')
        elif i <= 6:
            d.rounded_rectangle([40, 40, 290, 120], 22, fill=VERDE + (235,))
            d.text((165, 80), 'GIUSTO', font=font(46, 900), fill=BIANCO, anchor='mm')
        return frm, False

def errore_s_vicino(gS, statS, dy=0.5):
    """parcheggio a S: affiancato troppo vicino all'auto davanti (dy m piu' vicino del metro giusto), poi le STESSE mosse giuste:
    tutta la manovra si sposta verso il marciapiede e la ruota posteriore destra ci sale (tronca con margine 15 cm e cordolo)."""
    segs = [([(x, y - dy, th, st) for x, y, th, st in pts], k, r) for p in (2, 3, 4) for pts, k, r in gS[p]]
    return T.tronca(segs, statS, curb=0.0)

def errore_s_lontano(gS, statS, phi=30, dritto=2.2):
    """parcheggio a S, errore n.5: volante raddrizzato a phi gradi invece di 45: l'auto finisce parallela ma a circa 1 m dal marciapiede.
    Nessun urto (controllo 15 cm su tutta la traiettoria). Ritorna (segs, punto = meta' della fiancata destra alla fine)."""
    DM = P.DELTA_MAX; a = math.radians(phi); p1 = gS[2][0][0][-1]
    q2 = P.integra(*p1[:3], -a * P.R, -1 / P.R, 120); q3 = P.integra(*q2[-1], -dritto, 0, 80); q4 = P.integra(*q3[-1], -a * P.R, 1 / P.R, 120)
    segs = [gS[2][0], T.f(p1, 0, -DM, True), T.m(q2, -DM, True), T.f(q2[-1], -DM, 0, True), T.m(q3, 0.0, True), T.f(q3[-1], 0, DM, True), T.m(q4, DM, True), T.f(q4[-1], DM, 0, True)]
    ok, msg = T.controlla({1: segs}, statS, 0.15, bordo_basso=0.1)
    if not ok: raise SystemExit('ERRORE S LONTANO: ' + msg)
    x, y, _ = q4[-1]; return segs, (x + P.C_OFF, y - P.LAR / 2)

def errore_s_destra_presto(gS, statS, anticipo=2.1):
    """parcheggio a S, errore n.4: volante tutto a destra troppo presto (anticipo m prima del punto giusto), con la coda ancora di fianco
    all'auto davanti: il fianco posteriore destro arriva sul suo spigolo (tronca con margine 15 cm)."""
    pts, k, retro = gS[2][-1]; x, y, th, st = pts[0]; q = [(a + anticipo, b, c, d) for a, b, c, d in pts]
    dritto = P.integra(x + anticipo + 1.1, y, th, -1.1, 0, 80)
    return T.tronca([T.m(dritto, 0.0, True), T.f(dritto[-1], 0, st, True), (q, k, retro)], statS, curb=0.0)

# ------------------------------------------------------------------ FORMATO: dilemma SI/NO, pedone fermo a meta' delle strisce (vista dall'alto)
class DilemmaStrisce:
    """strada urbana a doppio senso (2 corsie da 3,0 m), guida a destra: la nostra auto (rossa) al centro della corsia di destra,
    sale verso l'alto e si ferma prima delle strisce; il pedone parte dal marciapiede di sinistra, si ferma sulla mezzeria
    (in mezzo alle strisce), poi riprende e finisce di attraversare; l'auto riparte solo quando il pedone e' sul marciapiede.
    Fonte: quiz ministeriali (vicinanza-pedonale: 'se il pedone si e' fermato in mezzo alle strisce ha rinunciato al suo diritto
    di passare' FALSO; 'il pedone potrebbe ... tornare indietro' VERO; attraversamento-pedoni: non dare precedenza = sottrazione punti VERO).
    cp['fasi']: domanda, pausa, verdetto, regola, fine."""
    CORSIA, XC = 3.0, 1.5
    Y_STR0, Y_STR1 = 16.0, 20.0                               # strisce (in metri lungo la strada)
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.X_MID = W, SH, 55.0, 0.0
        P.Y_TOP = self.Y_STR1 + 3.0
        assert 0 < self.XC - P.LAR / 2 and self.XC + P.LAR / 2 < self.CORSIA, 'auto fuori dalla corsia di destra'
        self.y_stop = self.Y_STR0 - 1.2                       # muso fermo 1,2 m prima delle strisce
        self.base = self.sfondo(); self.cache = {}

    def sfondo(self):
        rng = np.random.default_rng(11)
        img = np.zeros((SH, W, 3), np.float32) + np.array([58, 61, 66], np.float32) + rng.normal(0, 6, (SH, W, 1))
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
        X = lambda xm: P.w2s(xm, 0)[0]
        for a, b in ((-99, -self.CORSIA), (self.CORSIA, 99)):  # marciapiedi
            d.rectangle([max(0, X(a)), 0, min(W, X(b)), SH], fill=(196, 190, 178))
            for yy in range(0, SH, 84): d.line([max(0, X(a)), yy, min(W, X(b)), yy], fill=(176, 170, 158), width=2)
        for xm in (-self.CORSIA, self.CORSIA): d.rectangle([X(xm) - 7, 0, X(xm) + 7, SH], fill=(222, 218, 210))
        ya, yb = P.w2s(0, self.Y_STR1)[1], P.w2s(0, self.Y_STR0)[1]
        x = -self.CORSIA + 0.25                                # zebre: bande bianche da 50 cm, intervallo 50 cm
        while x + 0.5 <= self.CORSIA - 0.2: d.rectangle([X(x), ya, X(x + 0.5), yb], fill=(238, 238, 232)); x += 1.0
        xm = X(0)                                              # mezzeria tratteggiata, interrotta sulle strisce
        for y in range(-40, SH, 90):
            if ya - 10 < y + 45 and y < yb + 10: continue
            d.rectangle([xm - 3, y, xm + 3, y + 45], fill=(235, 235, 230))
        return im

    def tempi(self, tl):
        f = self.cp['fasi']
        t_arrivo = tl[f['domanda']]['t0'] + 2.6               # auto ferma
        t_mezzo = tl[f['domanda']]['t0'] + 3.0                # pedone in mezzo
        t_riparte = tl[f['verdetto']]['t0'] + 1.6             # pedone riprende
        t_fuori = t_riparte + (self.CORSIA + 0.9) / 1.2       # pedone sul marciapiede di destra
        t_auto = max(t_fuori + 0.4, tl[f['regola']]['t1'] - 1.6)
        return t_arrivo, t_mezzo, t_riparte, t_fuori, t_auto

    def pedone_x(self, tt, tl):
        _, t_mezzo, t_riparte, t_fuori, _ = self.tempi(tl)
        x0 = -self.CORSIA - 0.9
        if tt < t_mezzo: return x0 + (0 - x0) * P.ease(tt / t_mezzo), True
        if tt < t_riparte: return 0.0, False
        if tt < t_fuori: return (self.CORSIA + 0.9) * (tt - t_riparte) / (t_fuori - t_riparte), True
        return self.CORSIA + 0.9, False

    def muso_y(self, tt, tl):
        t_arrivo, _, _, _, t_auto = self.tempi(tl)
        y0 = self.y_stop - 9.0
        if tt < t_arrivo: return y0 + 9.0 * (1 - (1 - tt / t_arrivo) ** 2), tt > t_arrivo - 1.6
        if tt < t_auto: return self.y_stop, True
        s = tt - t_auto; return self.y_stop + 1.5 * s * s, False

    def verifica(self, tl, fine):
        """sicurezza: mentre il pedone e' sulla carreggiata il muso resta prima delle strisce"""
        for k in range(int(fine * FPS)):
            tt = k / FPS; px, _ = self.pedone_x(tt, tl); my, _ = self.muso_y(tt, tl)
            if -self.CORSIA - 0.3 < px < self.CORSIA + 0.3: assert my <= self.Y_STR0 - 0.5, f'auto sulle strisce con il pedone a t={tt:.2f}'

    def pedone(self, d, x, cammina, tt):
        px, py = P.w2s(x, (self.Y_STR0 + self.Y_STR1) / 2)
        passo = math.sin(tt * 9) * 14 if cammina else 0
        d.ellipse([px - 14 + passo, py - 34, px + 14 + passo, py - 6], fill=(40, 40, 46))       # piedi (vista dall'alto)
        d.ellipse([px - 14 - passo, py + 6, px + 14 - passo, py + 34], fill=(40, 40, 46))
        d.ellipse([px - 26, py - 40, px + 26, py + 40], fill=(40, 110, 200))                      # spalle
        d.ellipse([px - 19, py - 19, px + 19, py + 19], fill=(92, 62, 44))                        # testa

    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']
        if not hasattr(self, 'ok'): self.verifica(tl, tl[-1]['t1'] + 0.5); self.ok = True
        frm = self.base.copy()
        my, freno = self.muso_y(tt, tl)
        if 'auto' not in self.cache: self.cache['auto'] = P.auto_sprite(ROSSO); self.cache['freno'] = P.auto_sprite(ROSSO, freno=True)
        yc = my - P.LUN / 2
        P.incolla_auto(frm, self.cache['freno' if freno else 'auto'], self.XC, yc - P.C_OFF, math.pi / 2)
        d = ImageDraw.Draw(frm, 'RGBA')
        px, cammina = self.pedone_x(tt, tl); self.pedone(d, px, cammina, tt)
        if i in (f['domanda'], f['pausa']) and tt > self.tempi(tl)[1]:
            qx, qy = P.w2s(0, self.Y_STR1 + 1.4)
            d.text((qx, qy), '?', font=font(90, 900), fill=GIALLO, anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        rivela = i >= f['verdetto']
        if i <= f['verdetto']:                               # pulsanti SI / NO in basso nella scena
            for j, lab in enumerate(('SI', 'NO')):                # ai lati della strada: non coprono mai l'auto
                x0 = 40 + j * 710; on = rivela and lab == 'NO'
                col = (VERDE if on else (90, 96, 108)) if rivela else (255, 255, 255)
                d.rounded_rectangle([x0, SH - 210, x0 + 290, SH - 70], 30, fill=col + (235,))
                d.text((x0 + 145, SH - 140), lab, font=font(84, 900), fill=BIANCO if rivela else SCURO, anchor='mm')
        sfx = False
        if i == f['pausa']:
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cy = 900, 130
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cy - 62, cx + 62, cy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u) != int(u - 1 / FPS) and u > 0.05
        return frm, sfx

# ------------------------------------------------------------------ FORMATO: spina di pesce (entrata in avanti + uscita in retromarcia con precedenza)
class SpinaPesce:
    """riusa T.manovra_spina e T.manovra_uscita_spina (modello a bicicletta, controllo 15 cm, mai oltre la fila opposta);
    l'auto che passa durante l'attesa resta al centro della corsia (traffico_ok). Il volante mostra 'TUTTO' solo se lo sterzo
    e' davvero a fine corsa (qui la spina usa un raggio di 6,5 m: volante a destra, non tutto).
    battute: 0 arrivo, 1 freccia (fine arrivo), 2 volante a destra, 3 ruote dritte in fondo, 4 attesa (passa un'auto), 5 retro, 6 avanti."""
    def __init__(self, cp):
        self.cp = cp
        T.W, T.H = W, SH
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, 68.0, -1.5, 13.0
        self.g, self.statici = T.manovra_spina()
        ok, msg = T.controlla(self.g, self.statici, 0.15, bordo_alto=11.4)
        if not ok: raise SystemExit('SPINA: ' + msg)
        self.u = T.manovra_uscita_spina(self.g, self.statici)
        ok, msg = T.controlla(self.u, self.statici, 0.15, bordo_alto=11.4)
        if not ok: raise SystemExit('USCITA SPINA: ' + msg)
        self.parcheggiata = self.g[3][-1][0][-1]
        self.traffico = {'x0': P.X_MID - 11.0, 'x1': P.X_MID + 11.0, 'y': 8.25}
        if not T.traffico_ok(self.parcheggiata, [self.traffico]): raise SystemExit('traffico troppo vicino alla nostra auto')
        for x, y, th, _ in self.statici:
            if not T.traffico_ok(T.centro2asse(x, y, th), [self.traffico]): raise SystemExit('traffico troppo vicino a un\'auto parcheggiata')
        a1 = self.g[1][0][0]; self.split = int(len(a1) * 0.8)     # arrivo diviso in due battute
        self.fasi = {0: [(a1[:self.split], 'm', False)], 1: [(a1[self.split - 1:], 'm', False)], 2: self.g[2], 3: self.g[3], 5: self.u[2], 6: self.u[3]}
        base = T.sfondo_parcheggio(45); T.auto_ferme(base, self.statici); self.base = base; self.cache = {}

    def frame(self, tt, i, u, tl):
        dur = tl[min(i, len(tl) - 1)]['t1'] - tl[min(i, len(tl) - 1)]['t0']
        if i in self.fasi: x, y, th, st, retro = posa_segs(self.fasi[i], u - (0.0 if i in (0, 1) else 0.2), dur - (0.0 if i in (0, 1) else 0.5))
        elif i == 4: x, y, th, st, retro = (*self.parcheggiata, False)
        else: x, y, th, st, retro = posa_segs(self.fasi[6], 999, 1); st = 0.0
        frm = self.base.copy()
        if i == 4:                                                   # passa un'auto: precedenza
            fr = min(1, max(0, (u - 0.5) / max(1.0, dur - 1.0)))
            xx = self.traffico['x0'] + (self.traffico['x1'] - self.traffico['x0']) * fr
            if 'tr' not in self.cache: self.cache['tr'] = P.auto_sprite(T.COLORI[0])
            P.incolla_auto(frm, self.cache['tr'], *T.centro2asse(xx, self.traffico['y'], 0.0))
            d = ImageDraw.Draw(frm, 'RGBA')
            if 0.05 < fr < 0.95:
                px, py = P.w2s(xx, self.traffico['y'] + 1.7)
                d.text((px, py), 'PRECEDENZA', font=font(44, 900), fill=GIALLO, anchor='mm', stroke_width=7, stroke_fill=(0, 0, 0))
        blink = i in (1, 2) and (tt * 1.4) % 1 < 0.5
        key = (round(math.degrees(st)), retro, blink)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, st, retro, freccia=True if blink else False)
        P.incolla_auto(frm, self.cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i >= 1:
            k = st / P.DELTA_MAX
            lab = ('TUTTO A SINISTRA' if k > 0.9 else 'A SINISTRA') if k > 0.1 else ('TUTTO A DESTRA' if k < -0.9 else 'A DESTRA') if k < -0.1 else 'DRITTO'
            P.volante(d, W - 130, 130, k * math.pi * 1.5, lab)
            d.rounded_rectangle([W - 330, 70, W - 250, 150], 18, fill=(18, 22, 30, 210))
            d.text((W - 290, 110), 'R' if retro else '1ª', font=font(46, 800), fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')
        return frm, False

# ------------------------------------------------------------------ FORMATO: dilemma SI/NO, l'auto davanti si ferma per i pedoni: la superi? (vista dall'alto)
class DilemmaSorpassoStrisce(DilemmaStrisce):
    """stessa strada di DilemmaStrisce. Auto BLU davanti si ferma prima delle strisce, la nostra ROSSA si ferma dietro.
    Al verdetto: un pedone esce da davanti all'auto blu e attraversa; la traiettoria del sorpasso (solo tratteggiata, l'auto
    non la percorre mai) finisce sul pedone con la X. Le auto ripartono solo quando il pedone e' sul marciapiede.
    Fonte: quiz ministeriali (spazio-necessario-sorpasso: vietato il sorpasso di un veicolo arrestato o che abbia rallentato
    in corrispondenza di un passaggio pedonale per far attraversare i pedoni VERO; anche fuori dagli attraversamenti VERO)."""
    def __init__(self, cp):
        super().__init__(cp)
        P.PPM, P.Y_TOP = 45.0, self.Y_STR1 + 2.5
        self.y_stop_r = self.y_stop - P.LUN - 2.0                 # la rossa resta 2 m dietro la blu
        self.base = self.sfondo(); self.cache = {}

    def tempi(self, tl):
        f = self.cp['fasi']
        t_blu, t_rossa = 2.4, 3.2                                 # auto ferme
        t_ped = tl[f['verdetto']]['t0'] + 0.3                     # il pedone esce da davanti alla blu
        t_fuori = t_ped + (2 * self.CORSIA + 1.8) / 1.2
        t_auto = max(t_fuori + 0.4, tl[f['regola']]['t1'] - 1.4)
        return t_blu, t_rossa, t_ped, t_fuori, t_auto

    def pedone_x(self, tt, tl):
        _, _, t_ped, t_fuori, _ = self.tempi(tl)
        x0, x1 = self.CORSIA + 0.9, -self.CORSIA - 0.9
        if tt < t_ped: return None, False
        if tt < t_fuori: return x0 + (x1 - x0) * (tt - t_ped) / (t_fuori - t_ped), True
        return x1, False

    def musi(self, tt, tl):
        t_blu, t_rossa, _, _, t_auto = self.tempi(tl); out = []
        for y_stop, t_stop, t_via in ((self.y_stop, t_blu, t_auto), (self.y_stop_r, t_rossa, t_auto + 0.8)):
            y0 = y_stop - 12.0
            if tt < t_stop: out.append((y0 + 12.0 * (1 - (1 - tt / t_stop) ** 2), tt > t_stop - 1.6))
            elif tt < t_via: out.append((y_stop, True))
            else: s = tt - t_via; out.append((y_stop + 1.5 * s * s, False))
        return out

    def verifica(self, tl, fine):
        for k in range(int(fine * FPS)):
            tt = k / FPS; px, _ = self.pedone_x(tt, tl); (yb, _), (yr, _) = self.musi(tt, tl)
            assert yr <= yb - P.LUN - 1.0, f'rossa troppo vicina alla blu a t={tt:.2f}'
            if px is not None and -self.CORSIA - 0.3 < px < self.CORSIA + 0.3:
                assert yb <= self.Y_STR0 - 0.5 and yr <= self.Y_STR0 - 0.5, f'auto sulle strisce con il pedone a t={tt:.2f}'

    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']
        if not hasattr(self, 'ok'): self.verifica(tl, tl[-1]['t1'] + 0.5); self.ok = True
        frm = self.base.copy()
        for j, ((my, freno), col) in enumerate(zip(self.musi(tt, tl), ((64, 120, 196), ROSSO))):
            key = (j, freno)
            if key not in self.cache: self.cache[key] = P.auto_sprite(col, freno=freno)
            P.incolla_auto(frm, self.cache[key], self.XC, my - P.LUN / 2 - P.C_OFF, math.pi / 2)
        d = ImageDraw.Draw(frm, 'RGBA')
        px, cammina = self.pedone_x(tt, tl)
        if px is not None: self.pedone(d, px, cammina, tt)
        if i == f['verdetto'] and u > 0.8:                        # sorpasso SOLO disegnato: tratteggio rosso che finisce sul pedone
            k = min(1.0, (u - 0.8) / 0.8); ym = (self.Y_STR0 + self.Y_STR1) / 2
            pts = []
            for n in range(41):
                s_ = n / 40 * k; yy = self.y_stop_r + (ym - self.y_stop_r) * s_
                xx = self.XC + (-self.XC - self.XC) * min(1, s_ * 2.2)
                pts.append(P.w2s(xx, yy))
            for a, b in list(zip(pts, pts[1:]))[::2]: d.line([a, b], fill=(255, 70, 70, 230), width=10)
            if k >= 1: T.disegna_x(d, (-self.XC, ym), 1.0, tt)
        rivela = i >= f['verdetto']
        if i <= f['verdetto']:
            for j, lab in enumerate(('SI', 'NO')):
                x0 = 40 + j * 710; on = rivela and lab == 'NO'
                col = (VERDE if on else (90, 96, 108)) if rivela else (255, 255, 255)
                d.rounded_rectangle([x0, SH - 210, x0 + 290, SH - 70], 30, fill=col + (235,))
                d.text((x0 + 145, SH - 140), lab, font=font(84, 900), fill=BIANCO if rivela else SCURO, anchor='mm')
        sfx = False
        if i == f['pausa']:
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cy = 900, 130
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cy - 62, cx + 62, cy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u) != int(u - 1 / FPS) and u > 0.05
        return frm, sfx

# ------------------------------------------------------------------ FORMATO: dilemma SI/NO, divieto di sorpasso e moto davanti (extraurbana, vista dall'alto)
class DilemmaSorpassoMoto:
    """strada extraurbana a doppio senso (2 corsie da 3,5 m), guida a destra. La camera segue la nostra auto ROSSA, sempre al
    centro della corsia di destra; 8 m davanti una moto, sempre nella corsia di destra. All'inizio passa il cartello di divieto
    di sorpasso (fig. II.48, segnali.py) a destra della strada, poi resta in piccolo in alto a sinistra.
    Al verdetto il sorpasso e' SOLO disegnato (tratteggio verde, l'auto non lo percorre mai: niente auto sulla mezzeria);
    alla 'regola' la mezzeria diventa continua e il tratteggio diventa rosso con la X.
    Fonte: quiz ministeriali divieto-sorpasso (consente a un'autovettura di sorpassare un motociclo VERO; consente il sorpasso
    dei ciclomotori VERO; delle biciclette VERO; vieta di sorpassare autocarri VERO; auto che sorpassa autocarro FALSO;
    vietato sorpassare veicoli a motore diversi da motocicli e ciclomotori VERO) + striscia continua mai superabile.
    cp['fasi']: domanda, pausa, verdetto, regola, fine; cp['giusta'] = 'SI' o 'NO'."""
    CORSIA, XC, V = 3.5, 1.75, 11.0                       # corsie da 3,5 m; centro corsia di destra; velocita' di scorrimento m/s
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, 68.0, 0.0, SH / 68.0 + 0.2
        assert 0 < self.XC - P.LAR / 2 and self.XC + P.LAR / 2 < self.CORSIA, 'auto fuori dalla corsia di destra'
        self.muso = 4.2                                  # muso della nostra auto (m); la moto e' 6 m piu' avanti
        self.moto_y0 = self.muso + 6.0                   # coda della moto
        self.xm = self.XC + 0.35                         # la moto sta nella sua corsia, un po' verso destra
        assert self.xm + 0.45 < self.CORSIA and self.xm - 0.45 > 0, 'moto fuori dalla corsia'
        self.sp = SG.con_ombra(SG.segnale('divieto_sorpasso', 150))[0]
        self.sp_hud = SG.segnale('divieto_sorpasso', 130)
        self.base = self.sfondo(); self.cache = {}

    def sfondo(self):
        rng = np.random.default_rng(13)
        img = np.zeros((SH, W, 3), np.float32) + np.array([84, 128, 70], np.float32) + rng.normal(0, 7, (SH, W, 1))
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
        X = lambda xm: P.w2s(xm, 0)[0]
        d.rectangle([X(-self.CORSIA - 0.6), 0, X(self.CORSIA + 0.6), SH], fill=(62, 65, 70))       # asfalto + banchine
        for xm in (-self.CORSIA - 0.2, self.CORSIA + 0.2): d.rectangle([X(xm) - 6, 0, X(xm) + 6, SH], fill=(232, 232, 226))  # linee di margine
        return im

    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']; frm = self.base.copy(); X = lambda xm: P.w2s(xm, 0)[0]
        ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); do = ImageDraw.Draw(ov)
        continua = i >= f['regola']
        if continua: do.rectangle([X(0) - 6, 0, X(0) + 6, SH], fill=(240, 240, 234, 255))
        else:                                                             # mezzeria tratteggiata (4,5 m pieno, 7,5 m vuoto) che scorre
            off = (tt * self.V * P.PPM) % (12.0 * P.PPM)
            y = -12.0 * P.PPM + off
            while y < SH: do.rectangle([X(0) - 6, y, X(0) + 6, y + 4.5 * P.PPM], fill=(240, 240, 234, 255)); y += 12.0 * P.PPM
        frm.alpha_composite(ov)
        # cartello a destra della strada: scorre dall'alto e passa accanto all'auto nei primi ~2 s
        ys = P.Y_TOP + 1.5 - tt * self.V * 0.9
        if ys > -2:
            sx, sy = P.w2s(self.CORSIA + 1.9, ys)
            frm.alpha_composite(self.sp, (int(sx - self.sp.width / 2), int(sy - self.sp.height / 2)))
        else:
            frm.alpha_composite(self.sp_hud, (30, 30))
        # moto (vista dall'alto) e nostra auto
        self.moto(frm, tt)
        if 'auto' not in self.cache: self.cache['auto'] = P.auto_sprite(ROSSO)
        P.incolla_auto(frm, self.cache['auto'], self.XC, self.muso - P.LUN + P.SBALZO_P, math.pi / 2)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i in (f['domanda'], f['pausa']) and tt > 1.5:
            qx, qy = P.w2s(-self.XC, self.moto_y0 + 1.0)
            d.text((qx, qy), '?', font=font(90, 900), fill=GIALLO, anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        if i >= f['verdetto'] and not (i == f['verdetto'] and u < 0.8):      # sorpasso SOLO disegnato
            k = 1.0 if i > f['verdetto'] else min(1.0, (u - 0.8) / 1.0)
            col = (255, 70, 70, 235) if continua else (60, 220, 110, 235)
            y0, y1 = self.muso, self.moto_y0 + 2.1 + 1.2
            pts = []
            for n in range(61):
                s_ = n / 60 * k; yy = y0 + (y1 - y0) * s_
                lat = min(1.0, s_ / 0.3) if s_ < 0.7 else max(0.0, (1 - s_) / 0.3)
                pts.append(P.w2s(self.XC - 2 * self.XC * P.ease(lat), yy))
            for a, b in list(zip(pts, pts[1:]))[::2]: d.line([a, b], fill=col, width=12)
            if continua and k >= 1: T.disegna_x(d, (0.0, (y0 + y1) / 2), 1.0, tt)
        giusta = self.cp.get('giusta', 'SI'); rivela = i >= f['verdetto']
        if i <= f['verdetto']:
            for j, lab in enumerate(('SI', 'NO')):
                x0 = 40 + j * 710; on = rivela and lab == giusta
                col = (VERDE if on else (90, 96, 108)) if rivela else (255, 255, 255)
                d.rounded_rectangle([x0, SH - 210, x0 + 290, SH - 70], 30, fill=col + (235,))
                d.text((x0 + 145, SH - 140), lab, font=font(84, 900), fill=BIANCO if rivela else SCURO, anchor='mm')
        sfx = False
        if i == f['pausa']:
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cy = 900, 130
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cy - 62, cx + 62, cy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u) != int(u - 1 / FPS) and u > 0.05
        return frm, sfx

    def moto(self, frm, tt):
        """moto vista dall'alto, lunga 2,1 m, larga ~0,8 m al manubrio, che va verso l'alto"""
        ov = Image.new('RGBA', frm.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov); M = P.PPM
        dy = math.sin(tt * 1.3) * 0.03                                  # leggero movimento
        cx, yr = P.w2s(self.xm, self.moto_y0 + dy); yf = yr - 2.1 * M
        d.ellipse([cx - 0.35 * M + 6, yf + 8, cx + 0.35 * M + 6, yr + 8], fill=(0, 0, 0, 70))      # ombra
        d.rounded_rectangle([cx - 0.07 * M, yr - 0.62 * M, cx + 0.07 * M, yr], 6, fill=(25, 25, 28, 255))   # ruota dietro
        d.rounded_rectangle([cx - 0.06 * M, yf, cx + 0.06 * M, yf + 0.6 * M], 6, fill=(25, 25, 28, 255))    # ruota davanti
        d.rounded_rectangle([cx - 0.17 * M, yr - 1.6 * M, cx + 0.17 * M, yr - 0.45 * M], 10, fill=(240, 160, 30, 255))  # carena / serbatoio
        d.rounded_rectangle([cx - 0.40 * M, yf + 0.52 * M, cx + 0.40 * M, yf + 0.60 * M], 4, fill=(60, 60, 64, 255))   # manubrio
        d.ellipse([cx - 0.26 * M, yr - 1.25 * M, cx + 0.26 * M, yr - 0.75 * M], fill=(30, 50, 90, 255))       # spalle del motociclista
        d.ellipse([cx - 0.14 * M, yr - 1.42 * M, cx + 0.14 * M, yr - 1.14 * M], fill=(235, 235, 240, 255))   # casco
        d.rectangle([cx - 0.09 * M, yr - 0.08 * M, cx + 0.09 * M, yr - 0.02 * M], fill=(230, 40, 40, 255))   # fanale dietro
        frm.alpha_composite(ov)

# ------------------------------------------------------------------ FORMATO: pettine in AVANTI, prima l'errore (posto accanto occupato) poi i 3 passi giusti
class PettineAvantiErrore:
    """riusa T.manovra_pettine_avanti (modello a bicicletta, raggio 4,6 m, posto a destra di quello scelto LIBERO) e
    T.errore_f90 (stessa traiettoria con il posto accanto occupato: si ferma al margine di 15 cm, l'angolo anteriore sull'auto vicina).
    Regola di Khadim (29/11): in avanti l'auto taglia la curva, serve un posto libero accanto o partire molto larghi.
    battute: 0 errore (hook), 1 errore fermo + motivo, 2 passo 1 (larghi + freccia), 3 passo 2 (volante a destra), 4 passo 3 (dritto in fondo), 5 fine."""
    def __init__(self, cp):
        self.cp = cp
        T.W, T.H = W, SH
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, 64.0, 0.6, 13.6
        self.g, self.statici = T.manovra_pettine_avanti()
        ok, msg = T.controlla(self.g, self.statici, 0.15, bordo_alto=11.4, bordo_basso=0.1)
        if not ok: raise SystemExit('PETTINE AVANTI: ' + msg)
        self.err, self.stat_err = T.errore_f90(self.g, self.statici)
        self.err, self.punto = self.err
        p0, k0, r0 = self.err[0]; self.err[0] = ([q for q in p0 if q[0] > -8.5], k0, r0)   # l'errore entra subito in scena
        print(f'pettine avanti ok; errore: contatto in x={self.punto[0]:.2f} y={self.punto[1]:.2f}')
        a1 = [q for q in self.g[1][0][0] if q[0] > -8.5]; sp = int(len(a1) * 0.7)          # l'arrivo parte gia' in scena
        self.fasi = {2: [(a1[:sp], 'm', False)], 3: [(a1[sp - 1:], 'm', False)] + self.g[2], 4: self.g[3]}
        self.fine = self.g[3][-1][0][-1]
        b1 = T.sfondo_parcheggio(90); T.auto_ferme(b1, self.statici); self.base = b1
        b2 = T.sfondo_parcheggio(90); T.auto_ferme(b2, self.stat_err); self.base_err = b2
        self.cache = {}

    def frame(self, tt, i, u, tl):
        dur = tl[min(i, len(tl) - 1)]['t1'] - tl[min(i, len(tl) - 1)]['t0']
        errore = i <= 1
        if i == 0: x, y, th, st, retro = posa_segs(self.err, u - 0.3, dur - 0.5)
        elif i == 1: x, y, th, st, retro = posa_segs(self.err, 999, 1)
        elif i in self.fasi: x, y, th, st, retro = posa_segs(self.fasi[i], u - (0.0 if i == 2 else 0.2), dur - (0.0 if i == 2 else 0.5))
        else: x, y, th, st, retro = (*self.fine[:3], 0.0, False)
        frm = (self.base_err if errore else self.base).copy()
        d = ImageDraw.Draw(frm, 'RGBA')
        if not errore and i <= 4:                                   # il posto accanto e' LIBERO
            px, py = P.w2s(T.POSTO, 2.6)
            d.text((px, py), 'LIBERO', font=font(40, 900), fill=(120, 230, 140), anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0))
        blink = i in (2, 3) and (tt * 1.4) % 1 < 0.5 or errore and (tt * 1.4) % 1 < 0.5
        key = (round(math.degrees(st)), retro, blink)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, st, retro, freccia=True if blink else False)
        P.incolla_auto(frm, self.cache[key], x, y, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        if i == 0 and u > dur - 0.6 or i == 1:
            k = P.ease(((u - (dur - 0.6)) if i == 0 else u + 0.6) / 0.3)
            T.disegna_x(d, self.punto, min(1, k), tt)
            px, py = P.w2s(self.punto[0] + 0.4, 6.6)
            d.text((px, py), 'AUTO ACCANTO!', font=font(52, 900), fill=(255, 80, 80), anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        if not errore and i <= 4:
            k = st / P.DELTA_MAX
            lab = ('TUTTO A SINISTRA' if k > 0.9 else 'A SINISTRA') if k > 0.1 else ('TUTTO A DESTRA' if k < -0.9 else 'A DESTRA') if k < -0.1 else 'DRITTO'
            P.volante(d, W - 130, 130, k * math.pi * 1.5, lab)
            d.rounded_rectangle([W - 330, 70, W - 250, 150], 18, fill=(18, 22, 30, 210))
            d.text((W - 290, 110), 'R' if retro else '1ª', font=font(46, 800), fill=(255, 90, 90) if retro else (120, 230, 140), anchor='mm')
        if errore:
            d.rounded_rectangle([40, 40, 330, 120], 22, fill=(214, 64, 69, 235))
            d.text((185, 80), 'SBAGLIATO', font=font(44, 900), fill=BIANCO, anchor='mm')
        elif i <= 4:
            d.rounded_rectangle([40, 40, 290, 120], 22, fill=VERDE + (235,))
            d.text((165, 80), 'GIUSTO', font=font(46, 900), fill=BIANCO, anchor='mm')
        return frm, False

# ------------------------------------------------------------------ FORMATO: dilemma SI/NO, hai superato l'uscita in autostrada: retromarcia? (vista dall'alto)
class DilemmaUscitaAutostrada:
    """autostrada a 2 corsie + corsia d'emergenza (come Pioggia), guida a destra, camera che segue la nostra auto ROSSA.
    Uscita 1: la nostra auto resta al centro della corsia di destra e la rampa se ne va a destra (l'uscita persa).
    La retromarcia sulla corsia d'emergenza e l'inversione sono SOLO disegnate (auto fantasma / freccia rossa con la X):
    la nostra auto non le fa mai. Uscita 2: freccia, entra nella corsia di decelerazione DAL SUO INIZIO, rallenta, rampa.
    Fonte: quiz ministeriali retromarcia-inversione-marcia (retromarcia vietata su carreggiate, rampe, svincoli VERO; anche
    sulle corsie di emergenza VERO; inversione vietata anche in emergenza VERO; contromano per brevi tratti FALSO) e
    ingorgo-uscita-immissione (impegnare per tempo la corsia di destra ed entrare nella decelerazione dal suo inizio VERO).
    cp['fasi']: domanda, pausa, verdetto, inversione, giusto (fine = ultima battuta)."""
    XC, XD, XE, V = 1.875, 5.625, 5.0, 16.0          # centro corsia destra, centro decelerazione, centro emergenza, m/s
    LD, A_R = 52.0, 0.006                             # lunghezza corsia di decelerazione; curvatura della rampa (x = a d^2)
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM = W, SH, 42.0
        self.SY = SH * 0.72                           # posizione dell'auto sullo schermo (asse posteriore)
        assert 0 < self.XC - P.LAR / 2 and self.XC + P.LAR / 2 < 3.75, 'auto fuori dalla corsia di destra'
        assert 3.75 < self.XE - P.LAR / 2 and self.XE + P.LAR / 2 < 6.25, 'fantasma fuori dalla corsia di emergenza'
        self.E1 = 16.0; self.traj = None; self.cache = {}
        rng = np.random.default_rng(5)
        img = np.zeros((SH, W, 3), np.float32) + np.array([84, 128, 70], np.float32) + rng.normal(0, 7, (SH, W, 1))
        self.verde = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')

    def prepara(self, tl):
        f = self.cp['fasi']; self.E2 = self.V * tl[f['giusto']]['t0'] + 24.0
        fine = tl[-1]['t1'] + 1.0; ys, y, v = [], 0.0, self.V
        for n in range(int(fine * FPS) + 2):
            ys.append(y)
            if y > self.E2 + 6: v = max(8.0, v - 3.0 / FPS)    # rallenta nella corsia di decelerazione
            y += v / FPS
        self.traj = ys
        for yy in np.arange(self.E2 - 5, self.E2 + self.LD + 40, 0.25):   # la nostra auto resta sempre dentro la corsia/rampa
            x = self.x_auto(yy); xl, xr = self.bordi(yy)
            assert xl + 0.15 <= x - P.LAR / 2 and x + P.LAR / 2 <= xr - 0.15 or self.E2 <= yy <= self.E2 + 26, f'auto fuori corsia a y={yy:.1f}'

    def x_auto(self, y):
        E = self.E2
        if y < E: return self.XC
        if y < E + 26: return self.XC + (self.XD - self.XC) * P.ease((y - E) / 26)
        if y < E + self.LD: return self.XD
        return self.XD + self.A_R * (y - E - self.LD) ** 2

    def bordi(self, y):
        """corsia occupata dalla nostra auto (dopo il cambio): decelerazione 3,75..7,5, poi rampa larga 3,75"""
        E = self.E2
        if y < E + self.LD: return (3.75, 7.5) if y >= E + 26 else (0.0, 3.75)
        c = self.XD + self.A_R * (y - E - self.LD) ** 2; return (c - 1.875, c + 1.875)

    def strada(self, frm, ycam):
        """disegna carreggiata, uscite e segnaletica orizzontale per la finestra visibile (coordinate del mondo)"""
        d = ImageDraw.Draw(frm, 'RGBA'); S = P.w2s; M = P.PPM
        y0, y1 = ycam - (SH - self.SY) / M - 2, ycam + self.SY / M + 2
        ASF, BI = (62, 65, 70), (238, 238, 232)
        d.rectangle([S(-5.2, 0)[0], 0, S(-4.6, 0)[0], SH], fill=(170, 172, 176))
        d.rectangle([S(-4.6, 0)[0], 0, S(6.6, 0)[0], SH], fill=ASF)
        uscite = [self.E1] + ([self.E2] if hasattr(self, 'E2') else [])
        ys = np.arange(y0, y1, 0.5)
        for E in uscite:
            a, b = E - 22, E + self.LD
            if a > y1 + 40: continue
            # corsia di decelerazione (con raccordo) e rampa
            rd = [(7.85 if y >= E else 6.6 + 1.25 * max(0, (y - a) / 22)) for y in ys]
            pol = [S(3.7, y) for y in ys if a <= y <= b + 0.6] + [S(r, y) for r, y in reversed(list(zip(rd, ys))) if a <= y <= b + 0.6]
            if len(pol) > 2: d.polygon(pol, fill=ASF)
            yr = [y for y in ys if y >= b]
            if yr:
                c = [self.XD + self.A_R * (y - b) ** 2 for y in yr]
                pol = [S(cc - 1.875 - 0.35, y) for cc, y in zip(c, yr)] + [S(cc + 1.875 + 0.35, y) for cc, y in reversed(list(zip(c, yr)))]
                if len(pol) > 2: d.polygon(pol, fill=ASF)
                # aiuola tra carreggiata e rampa (dove la rampa e' gia' lontana) e zebratura prima
                g = [(cc - 1.875 - 0.35, y) for cc, y in zip(c, yr) if cc - 1.875 - 0.35 > 6.6]
                if len(g) > 3: d.polygon([S(6.6, g[0][1])] + [S(x, y) for x, y in g] + [S(6.6, g[-1][1])], fill=(84, 128, 70))
                for y in np.arange(b + 2.0, b + 40, 2.5):
                    cl = self.XD + self.A_R * (y - b) ** 2 - 1.875
                    if 3.75 + 0.6 < cl < 6.6 + 0.2 and y0 < y < y1: d.line([S(3.95, y - 0.6), S(cl - 0.2, y + 0.6)], fill=BI, width=6)
                for sgn in (-1, 1):
                    pts = [S(cc + sgn * 1.875, y) for cc, y in zip(c, yr)]
                    if len(pts) > 1: d.line(pts, fill=BI, width=5)
            # bordo esterno della decelerazione
            pts = [S(r - 0.35, y) for r, y in zip(rd, ys) if a <= y <= b]
            if len(pts) > 1: d.line(pts, fill=BI, width=5)
        def in_uscita(y): return any(E <= y <= E + self.LD for E in uscite)
        def in_zona(y): return any(E - 22 <= y for E in uscite if y <= E + self.LD + 30)
        # margine sinistro continuo, tratteggio tra le corsie (4,5 m pieno, 7,5 m vuoto)
        d.line([S(-3.75, y0), S(-3.75, y1)], fill=BI, width=5)
        for k in range(int(y0 // 12) - 1, int(y1 // 12) + 2):
            d.line([S(0, k * 12.0), S(0, k * 12.0 + 4.5)], fill=BI, width=5)
        # linea a 3,75: continua (corsia d'emergenza), tratteggiata lungo la decelerazione
        for y in ys[:-1]:
            if in_uscita(y):
                if (y % 6.0) < 3.0: d.line([S(3.75, y), S(3.75, y + 0.5)], fill=BI, width=8)
            else: d.line([S(3.75, y), S(3.75, y + 0.5)], fill=BI, width=5)
            if not in_zona(y): d.line([S(6.25, y), S(6.25, y + 0.5)], fill=BI, width=5)
        # dopo la rampa l'emergenza riprende: margine esterno a 6,25 quando la rampa e' lontana
        for E in uscite:
            b = E + self.LD
            for y in ys[:-1]:
                if b <= y <= b + 30 and self.XD + self.A_R * (y - b) ** 2 - 1.875 > 6.8: d.line([S(6.25, y), S(6.25, y + 0.5)], fill=BI, width=5)

    def frame(self, tt, i, u, tl):
        if self.traj is None: self.prepara(tl)
        f = self.cp['fasi']; fr = min(int(tt * FPS), len(self.traj) - 2)
        yc = self.traj[fr] + (self.traj[fr + 1] - self.traj[fr]) * (tt * FPS - int(tt * FPS))
        xc = self.x_auto(yc); dx = (self.x_auto(yc + 0.3) - self.x_auto(yc - 0.3)) / 0.6
        th = math.atan2(1.0, dx)
        P.X_MID = 1.2 + max(0.0, xc - self.XC) * 0.9
        P.Y_TOP = yc + self.SY / P.PPM
        frm = self.verde.copy(); self.strada(frm, yc)
        d = ImageDraw.Draw(frm, 'RGBA')
        # etichetta dell'uscita persa (solo mentre e' visibile)
        if i == f['domanda'] and self.E1 + self.LD + 4 > yc - 6:
            ye = self.E1 + self.LD + 10; px, py = P.w2s(self.XD + self.A_R * 100 + 2.3, ye)
            d.text((px, py), "LA TUA\nUSCITA", font=font(46, 900), fill=GIALLO, anchor='lm', stroke_width=7, stroke_fill=(0, 0, 0), align='left')
        # auto fantasma in retromarcia sulla corsia d'emergenza: SOLO disegnata
        fantasma = (i == f['domanda'] and yc > self.E1 + self.LD + 34) or f['pausa'] <= i <= f['verdetto']
        if fantasma:
            if 'fant' not in self.cache:
                sp = P.auto_sprite((200, 200, 205), 0.0, True); a = sp.split()[3].point(lambda v: int(v * 0.55)); sp.putalpha(a); self.cache['fant'] = sp
            yf = yc - 1.0
            P.incolla_auto(frm, self.cache['fant'], self.XE, yf - P.C_OFF + P.LUN / 2, math.pi / 2)
            d = ImageDraw.Draw(frm, 'RGBA')
            col = (255, 70, 70, 240) if i >= f['verdetto'] else (255, 255, 255, 230)
            ax, ay = P.w2s(self.XE, yf - 2.5); bx, by = P.w2s(self.XE, yf - 4.6)
            d.line([ax, ay, bx, by], fill=col, width=12); d.polygon([(bx - 26, by - 30), (bx + 26, by - 30), (bx, by + 8)], fill=col)
            if i >= f['verdetto']: T.disegna_x(d, (self.XE, yf + 0.3), min(1.0, P.ease(u / 0.35)) if i == f['verdetto'] else 1.0, tt)
            elif tt % 1.0 < 0.7:
                qx, qy = P.w2s(self.XE + 2.6, yf + 1.2)
                d.text((qx, qy), '?', font=font(96, 900), fill=GIALLO, anchor='mm', stroke_width=8, stroke_fill=(0, 0, 0))
        # inversione e contromano: SOLO disegnati, in rosso con la X
        if i == f['inversione']:
            k = min(1.0, P.ease(u / 0.8)); pts = []
            for n in range(41):
                s_ = n / 40 * k; ang = math.pi * s_
                pts.append(P.w2s(self.XC - 2.9 * (1 - math.cos(ang)), yc + 3.6 + 3.2 * math.sin(ang)))
            for a_, b_ in list(zip(pts, pts[1:]))[::2]: d.line([a_, b_], fill=(255, 70, 70, 235), width=12)
            if k >= 1: T.disegna_x(d, (-1.0, yc + 6.6), 1.0, tt)
        # nostra auto (freccia a destra durante il cambio di corsia verso la decelerazione)
        blink = i >= f['giusto'] and self.E2 - 8 <= yc <= self.E2 + 26 and (tt * 1.4) % 1 < 0.5
        key = (blink,)
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO, 0.0, False, freccia=True if blink else False)
        P.incolla_auto(frm, self.cache[key], xc, yc, th)
        d = ImageDraw.Draw(frm, 'RGBA')
        giusta = self.cp.get('giusta', 'NO'); rivela = i >= f['verdetto']
        if i <= f['verdetto']:
            for j, lab in enumerate(('SI', 'NO')):
                x0 = 40 + j * 710; on = rivela and lab == giusta
                col = ((VERDE if lab == 'SI' else ROSSO_UI) if on else (90, 96, 108)) if rivela else (255, 255, 255)
                d.rounded_rectangle([x0, SH - 210, x0 + 290, SH - 70], 30, fill=col + (235,))
                d.text((x0 + 145, SH - 140), lab, font=font(84, 900), fill=BIANCO if rivela else SCURO, anchor='mm')
        if i >= f['giusto']:
            d.rounded_rectangle([40, 40, 290, 120], 22, fill=VERDE + (235,))
            d.text((165, 80), 'GIUSTO', font=font(46, 900), fill=BIANCO, anchor='mm')
        sfx = False
        if i == f['pausa']:
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cy = 900, 130
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cy - 62, cx + 62, cy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u) != int(u - 1 / FPS) and u > 0.05
        return frm, sfx

# ------------------------------------------------------------------ FORMATO: dilemma SI/NO, semaforo giallo fisso (vista dall'alto)
class DilemmaGiallo:
    """strada a doppio senso (2 corsie da 3,5 m) che arriva a un incrocio con semaforo, vista dall'alto; guida a destra:
    la nostra auto ROSSA sale sempre al centro della corsia di destra (x = 1,75) e non cambia mai corsia.
    Scena A (domanda, pausa, verdetto): il verde diventa giallo, al verdetto l'auto frena e si ferma PRIMA della linea di arresto,
    poi rosso. Scena B (fase 'vicino'): il giallo scatta quando l'auto e' a pochi metri dalla linea: prosegue dritta e libera l'incrocio.
    Dalla fase 'trappola' in poi torna la scena A ferma al rosso.
    Fonte: quiz ministeriali semafori (semaforo-giallo, regole-semaforo): la luce gialla fissa obbliga a fermarsi prima del punto di
    arresto purche' lo si possa fare senza creare pericolo (V); consente il passaggio solo se non ci si puo' arrestare in condizioni di
    sicurezza (V); obbliga chi ha gia' impegnato l'incrocio a liberarlo al piu' presto (V); consente in ogni caso di proseguire (F);
    obbliga ad arrestarsi in ogni caso (F).
    cp['fasi']: domanda, pausa, verdetto, vicino, trappola (fine = ultima battuta); cp['giusta'] = 'NO'."""
    CORSIA, XC, PPM = 3.5, 1.75, 36.0
    Y_LINEA, Y_INC = 19.0, 20.0                          # linea di arresto e bordo dell'incrocio (m)
    def __init__(self, cp):
        self.cp = cp
        P.W, P.H, P.PPM, P.X_MID, P.Y_TOP = W, SH, self.PPM, 0.0, SH / self.PPM + 0.2
        assert 0 < self.XC - P.LAR / 2 and self.XC + P.LAR / 2 < self.CORSIA, 'auto fuori dalla corsia di destra'
        self.base = self.sfondo(); self.cache = {}

    def sfondo(self):
        rng = np.random.default_rng(21)
        img = np.zeros((SH, W, 3), np.float32) + np.array([84, 128, 70], np.float32) + rng.normal(0, 7, (SH, W, 1))
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA'); d = ImageDraw.Draw(im)
        S = P.w2s; C, YI = self.CORSIA, self.Y_INC; YF = YI + 2 * C
        # marciapiedi (1,5 m) e asfalto: strada verticale + strada trasversale
        for (x0, y0, x1, y1), col in (((-C - 1.5, -2, C + 1.5, 60), (170, 170, 164)), ((-40, YI - 1.5, 40, YF + 1.5), (170, 170, 164)),
                                     ((-C, -2, C, 60), (62, 65, 70)), ((-40, YI, 40, YF), (62, 65, 70))):
            (a, b), (c, e) = S(x0, y1), S(x1, y0); d.rectangle([a, b, c, e], fill=col)
        # mezzeria tratteggiata sulla strada verticale (prima e dopo l'incrocio) e sulla trasversale
        y = 0.0
        while y < YI - 1.0:
            (a, b), (c, e) = S(-0.08, min(y + 3.0, self.Y_LINEA - 0.2)), S(0.08, y); d.rectangle([a, b, c, e], fill=(240, 240, 234)); y += 6.0
        (a, b), (c, e) = S(-0.08, self.Y_LINEA), S(0.08, self.Y_LINEA - 6.0); d.rectangle([a, b, c, e], fill=(240, 240, 234))  # continua prima della linea
        for xs in (-1, 1):
            x = C + 1.0
            while x < 22:
                xx = xs * x; (a, b), (c, e) = S(min(xx, xx + xs * 3.0), YI + C + 0.08), S(max(xx, xx + xs * 3.0), YI + C - 0.08)
                d.rectangle([a, b, c, e], fill=(240, 240, 234)); x += 6.0
        # linea di arresto (50 cm) solo sulla nostra corsia
        (a, b), (c, e) = S(0.1, self.Y_LINEA + 0.5), S(C - 0.1, self.Y_LINEA); d.rectangle([a, b, c, e], fill=(245, 245, 240))
        # palo del semaforo sul marciapiede a destra, prima dell'incrocio
        px, py = S(C + 0.75, self.Y_LINEA + 0.2); d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(40, 40, 44))
        return im

    def stato(self, tt, i, u, tl):
        """('verde'|'giallo'|'rosso', y del muso). Velocita' in scena: 3 m/s (scena schematica)."""
        f = self.cp['fasi']; V = 2.8; Y0 = 0.5
        t_dom = tl[f['domanda']]['t1'] - tl[f['domanda']]['t0']
        y_dom = Y0 + V * t_dom                                         # muso alla fine della domanda
        assert y_dom < self.Y_LINEA - 6.0, 'domanda troppo lunga: l\'auto arriverebbe sulla linea'
        if i == f['domanda']: return ('verde' if u < 1.0 else 'giallo'), Y0 + V * u
        if i == f['pausa']: return 'giallo', y_dom
        if i == f['verdetto']:
            dur = tl[i]['t1'] - tl[i]['t0']; T = min(dur - 0.4, 4.0)
            D = self.Y_LINEA - 0.5 - y_dom                               # si ferma 50 cm prima della linea
            k = min(1.0, u / T); y = y_dom + D * (1 - (1 - k) ** 2)        # decelerazione costante
            return ('giallo' if u < T * 0.8 else 'rosso'), y
        if i == f['vicino']:
            y0 = self.Y_LINEA - 3.0
            return ('verde' if u < 0.6 else 'giallo' if u < 4.2 else 'rosso'), y0 + V * 1.4 * u
        return 'rosso', self.Y_LINEA - 0.5

    def semaforo(self, d, x, y, s, luce):
        """semaforo veicolare visto di fronte: rosso in alto, giallo, verde in basso (luce accesa piena, le altre spente)"""
        d.rounded_rectangle([x, y, x + 1.0 * s, y + 2.7 * s], int(0.18 * s), fill=(22, 24, 28, 245), outline=(240, 240, 240, 255), width=max(2, int(s * 0.05)))
        for k, (nome, on, off) in enumerate((('rosso', (235, 45, 45), (70, 25, 25)), ('giallo', (255, 196, 30), (75, 60, 20)), ('verde', (40, 210, 90), (20, 60, 35)))):
            cx, cy, r = x + 0.5 * s, y + (0.47 + 0.88 * k) * s, 0.33 * s
            acc = luce == nome
            if acc: d.ellipse([cx - r * 1.5, cy - r * 1.5, cx + r * 1.5, cy + r * 1.5], fill=on + (70,))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(on if acc else off) + (255,))

    def frame(self, tt, i, u, tl):
        f = self.cp['fasi']; frm = self.base.copy()
        luce, ym = self.stato(tt, i, u, tl)
        key = 'auto'
        if key not in self.cache: self.cache[key] = P.auto_sprite(ROSSO)
        P.incolla_auto(frm, self.cache[key], self.XC, ym - P.LUN + P.SBALZO_P, math.pi / 2)
        d = ImageDraw.Draw(frm, 'RGBA')
        px, py = P.w2s(self.CORSIA + 0.75, self.Y_LINEA + 0.2)
        self.semaforo(d, px - 21, py - 120, 42, luce)                    # piccolo, sul palo
        self.semaforo(d, 40, 40, 100, luce)                              # grande, in alto a sinistra
        if i == f['vicino'] and 0.6 < u < 3.5:
            qx, qy = P.w2s(self.CORSIA + 1.5, self.Y_LINEA - 3.0)
            testo_box(d, 'TROPPO VICINO PER FERMARTI', (qx + 30, qy - 90, W - 40, qy + 90), 52, 30, 900, (255, 214, 60), stroke=6, max_righe=3)
        if i in (f['domanda'], f['pausa']) and (i == f['pausa'] or u > 1.2):
            qx, qy = P.w2s(self.XC, self.Y_LINEA - 2.5)
            d.text((qx, qy), '?', font=font(110, 900), fill=GIALLO, anchor='mm', stroke_width=9, stroke_fill=(0, 0, 0))
        giusta = self.cp.get('giusta', 'NO'); rivela = i >= f['verdetto']
        if i <= f['verdetto']:
            for j, lab in enumerate(('SI', 'NO')):
                x0 = 40 + j * 710; on = rivela and lab == giusta
                col = (VERDE if on else (90, 96, 108)) if rivela else (255, 255, 255)
                d.rounded_rectangle([x0, SH - 210, x0 + 290, SH - 70], 30, fill=col + (235,))
                d.text((x0 + 145, SH - 140), lab, font=font(84, 900), fill=BIANCO if rivela else SCURO, anchor='mm')
        sfx = False
        if i == f['pausa']:
            dur = tl[i]['t1'] - tl[i]['t0']; resta = max(0.0, dur - u); n = int(math.ceil(resta - 1e-6))
            cx, cy = 900, 300
            d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(255, 198, 41, 245))
            d.arc([cx - 62, cy - 62, cx + 62, cy + 62], -90, -90 + 360 * (resta / dur), fill=ROSSO_UI, width=12)
            d.text((cx, cy), str(max(n, 1)), font=font(72, 900), fill=SCURO, anchor='mm')
            sfx = int(u) != int(u - 1 / FPS) and u > 0.05
        return frm, sfx

FORMATI = {'manovra_uscita_s': UscitaS, 'quiz_cartello': QuizCartello, 'frenata': Frenata, 'correzione_pettine': CorrezionePettine, 'pioggia': Pioggia, 'parcheggio_s_errore': ParcheggioSErrore, 'dilemma_strisce': DilemmaStrisce, 'spina_pesce': SpinaPesce, 'dilemma_sorpasso_strisce': DilemmaSorpassoStrisce, 'dilemma_sorpasso_moto': DilemmaSorpassoMoto, 'pettine_avanti_errore': PettineAvantiErrore, 'dilemma_uscita_autostrada': DilemmaUscitaAutostrada, 'dilemma_giallo': DilemmaGiallo}

# ------------------------------------------------------------------ montaggio
def main(cp_path, out, senza_voce=False, fotogrammi=None):
    cp = json.load(open(cp_path)); bt = cp['battute']
    scena = FORMATI[cp['formato']](cp)
    tl, con_voce = tempi_battute(bt, senza_voce)
    fine = tl[-1]['t1'] + cp.get('coda', 0.5)
    print(f"{cp['formato']}: durata {fine:.1f} s, voce: {'si' if con_voce else 'NO (stima)'}")
    if not 30 <= fine <= 60: print('ATTENZIONE: durata fuori da 30-60 s')
    subs = [p for b, s in zip(bt, tl) if b.get('voce', '').strip() for p in pezzi_sottotitoli(b.get('sottotitolo', b['voce']), s['dur'], s['t0'])]
    sfx = []
    base_wav = out + '.mix.wav'
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', out + '.v.mp4'], stdin=subprocess.PIPE)
    if fotogrammi: os.makedirs(fotogrammi, exist_ok=True)
    salva = {int(fine * FPS * q) for q in (0.02, 0.12, 0.25, 0.4, 0.55, 0.7, 0.85, 0.97)}
    rivelate = set(cp.get('ding', []))
    for fr in range(int(fine * FPS)):
        tt = fr / FPS
        i = max(j for j, s in enumerate(tl) if s['t0'] <= tt) if tt >= tl[0]['t0'] else 0
        u = tt - tl[i]['t0']
        img = Image.new('RGBA', (W, H), NAVY + (255,)); d = ImageDraw.Draw(img, 'RGBA')
        sc, suono = scena.frame(tt, i, u, tl)
        if suono: sfx.append((tt, 'tick' if cp['formato'] in ('quiz_cartello', 'dilemma_strisce', 'dilemma_sorpasso_strisce', 'dilemma_sorpasso_moto', 'dilemma_uscita_autostrada', 'dilemma_giallo') else 'click'))
        if i in rivelate and abs(u) < 0.5 / FPS: sfx.append((tt, 'ding'))
        img.alpha_composite(sc, (0, SY0)); d = ImageDraw.Draw(img, 'RGBA')
        d.rectangle([0, SY0 - 4, W, SY0], fill=GIALLO); d.rectangle([0, SY0 + SH, W, SY0 + SH + 4], fill=GIALLO)
        logo(d); titolo_alto(d, bt[i], u)
        for a, b_, testo in subs:
            if a <= tt < b_: disegna_sottotitolo(d, testo)
        if not con_voce: d.text((W - 20, H - 20), 'BOZZA SENZA VOCE', font=font(26, 700), fill=(255, 120, 120), anchor='rb')
        rgb = img.convert('RGB')
        if fotogrammi and fr in salva: rgb.save(os.path.join(fotogrammi, f'f{fr:04d}.jpg'), quality=85)
        ff.stdin.write(rgb.tobytes())
    ff.stdin.close(); ff.wait()
    mix_audio(tl, [(s['wav'], s['dur']) for s in tl], sfx, fine, base_wav)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out + '.v.mp4', '-i', base_wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
                    '-ar', '44100', '-shortest', '-movflags', '+faststart', out], check=True)
    os.remove(out + '.v.mp4'); os.remove(base_wav)
    normalizza(out)
    print('ok', out, f'{lufs(out):.1f} LUFS', 'CON VOCE' if con_voce else 'SENZA VOCE')
    return con_voce

if __name__ == '__main__':
    a = sys.argv
    fot = a[a.index('--fotogrammi') + 1] if '--fotogrammi' in a else None
    main(a[1], a[2], '--senza-voce' in a, fot)
