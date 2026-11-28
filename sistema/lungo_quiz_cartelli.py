"""Guidiamo - prova formato lungo QUIZ CARTELLI (16:9, 1920x1080, 30 fps), domande vero/falso come all'esame.
Uso: python3 lungo_quiz_cartelli.py out.mp4 [--quiz quiz.json] [--senza-voce]
quiz.json: {"titolo": "QUIZ CARTELLI", "sottotitolo": "...", "intro": voce, "outro": voce, "domande": [
  {"segnale": tipo di segnali.ELENCO o null, "valore": 50 (solo limite), "testo": "...", "voce_q": "...", "giusta": true/false,
   "nome": "NOME SEGNALE", "spiega": "...", "voce_r": "...", "confronto": ["tipo", "NOME"] o null}]}"""
import json
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segnali as SG
from lungo_parcheggio_s import font, ease, whoosh, ding, tono, leggi_wav, BLU, GIALLO, BIANCO, SCURO

W, H, FPS, SR = 1920, 1080, 30, 44100
T_PENSA = 4.0
ROSSO_S, BLU_S = (200, 16, 46), (0, 82, 156)          # rosso e blu dei segnali
VERDE, ROSSO_UI = (29, 154, 78), (214, 64, 69)
F_TIT, F_Q, F_BTN, F_SM, F_XS, F_NUM = font(96, 900), font(54, 800), font(62, 900), font(38, 700), font(30, 600), font(120, 900)

QUIZ = {
    'titolo': 'QUIZ CARTELLI', 'sottotitolo': "3 segnali che fanno sbagliare all'esame",
    'intro': "Tre segnali che all'esame della patente fanno sbagliare tantissime persone. Per ognuno, rispondi vero o falso prima che scada il tempo.",
    'outro': "Quanti ne hai indovinati? Scrivilo nei commenti.",
    'domande': [
        {'segnale': 'fermata', 'testo': "Con questo segnale posso fermarmi un attimo per far scendere un passeggero.",
         'voce_q': "Primo segnale. Vero o falso: con questo segnale posso fermarmi un attimo per far scendere un passeggero.",
         'giusta': False, 'nome': 'DIVIETO DI FERMATA',
         'spiega': "Croce rossa: vietato anche fermarsi per far salire o scendere qualcuno.",
         'voce_r': "Falso. Questo è il divieto di fermata, quello con la croce rossa. Qui non puoi fermarti nemmeno per far salire o scendere qualcuno.",
         'confronto': None},
        {'segnale': 'sosta', 'testo': "Con questo segnale posso fermarmi un attimo per far scendere un passeggero.",
         'voce_q': "Secondo segnale, quasi uguale. Stessa domanda: vero o falso, con questo segnale posso fermarmi un attimo per far scendere un passeggero.",
         'giusta': True, 'nome': 'DIVIETO DI SOSTA',
         'spiega': "Una sola barra: la sosta è vietata, la fermata breve è consentita.",
         'voce_r': "Vero. Questo è il divieto di sosta, con una sola barra. La sosta è vietata, ma la fermata breve per far salire o scendere qualcuno è consentita.",
         'confronto': ('fermata', 'DIVIETO DI FERMATA')},
        {'segnale': 'transito', 'testo': "Questo segnale vieta il transito in entrambi i sensi di marcia.",
         'voce_q': "Terzo segnale. Vero o falso: questo cerchio bianco con il bordo rosso vieta il transito in entrambi i sensi di marcia.",
         'giusta': True, 'nome': 'DIVIETO DI TRANSITO',
         'spiega': "Nessun veicolo può passare, in nessuno dei due sensi.",
         'voce_r': "Vero. È il divieto di transito: nessun veicolo può passare, in nessuno dei due sensi. Non confonderlo con il senso vietato, che è rosso con la barra bianca.",
         'confronto': ('senso', 'SENSO VIETATO')},
    ]}

# ---------- segnali (disegno vettoriale, supercampionato) ----------
def segnale(tipo, d):
    """Disco di diametro d px con bordo metallico, sfumatura e lucentezza (finto 3D). RGBA."""
    S = 3; D = d * S; m = int(D * 0.08); im = Image.new('RGBA', (D + 2 * m, D + 2 * m), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    c, r = D / 2 + m, D / 2
    g.ellipse([c - r, c - r, c + r, c + r], fill=(150, 154, 160))                 # bordo metallico
    r1 = r * 0.965
    if tipo == 'senso':
        g.ellipse([c - r1, c - r1, c + r1, c + r1], fill=ROSSO_S)
        g.rounded_rectangle([c - r1 * 0.78, c - r1 * 0.17, c + r1 * 0.78, c + r1 * 0.17], int(r1 * 0.03), fill=BIANCO)
    else:
        g.ellipse([c - r1, c - r1, c + r1, c + r1], fill=BIANCO)                    # bordino bianco esterno
        r2 = r1 * 0.95; g.ellipse([c - r2, c - r2, c + r2, c + r2], fill=ROSSO_S)     # corona rossa
        r3 = r1 * 0.75; fondo = BIANCO if tipo == 'transito' else BLU_S
        g.ellipse([c - r3, c - r3, c + r3, c + r3], fill=fondo)
        if tipo in ('sosta', 'fermata'):
            bw = r3 * 0.30
            def barra(ang):
                dx, dy = math.cos(ang) * r3, math.sin(ang) * r3; nx, ny = -math.sin(ang) * bw / 2, math.cos(ang) * bw / 2
                g.polygon([(c - dx + nx, c - dy + ny), (c + dx + nx, c + dy + ny), (c + dx - nx, c + dy - ny), (c - dx - nx, c - dy - ny)], fill=ROSSO_S)
            barra(math.radians(45))                                                   # da in alto a sinistra a in basso a destra
            if tipo == 'fermata': barra(math.radians(-45))
            mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).ellipse([c - r3, c - r3, c + r3, c + r3], fill=255)
            corona = Image.new('RGBA', im.size, (0, 0, 0, 0)); gc = ImageDraw.Draw(corona)
            gc.ellipse([c - r2, c - r2, c + r2, c + r2], fill=ROSSO_S); gc.ellipse([c - r3, c - r3, c + r3, c + r3], fill=(0, 0, 0, 0))
            im.alpha_composite(corona)                                                # le barre restano dentro il fondo blu
    # lucentezza: sfumatura diagonale leggera
    lum = Image.new('L', im.size, 0); gl = ImageDraw.Draw(lum)
    gl.ellipse([c - r * 0.95, c - r * 0.95, c + r * 0.35, c + r * 0.35], fill=60)
    lum = lum.filter(ImageFilter.GaussianBlur(D * 0.12))
    a = np.array(im); al = a[..., 3:4] / 255.0; L = np.array(lum)[..., None] / 255.0
    a[..., :3] = np.clip(a[..., :3] * (1 - L * 0.4) + 255 * L * 0.4, 0, 255).astype(np.uint8)
    im = Image.fromarray(a)
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)

def con_ombra(sp, off=(14, 18), blur=14, op=0.45):
    a = np.array(sp.split()[3]).astype(np.float32) * op
    pad = blur * 3; out = Image.new('RGBA', (sp.width + pad * 2 + off[0], sp.height + pad * 2 + off[1]), (0, 0, 0, 0))
    sh = Image.new('RGBA', sp.size, (0, 0, 0, 255)); sh.putalpha(Image.fromarray(a.astype(np.uint8)))
    out.alpha_composite(sh, (pad + off[0], pad + off[1])); out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(sp, (pad, pad)); return out, pad

def sfondo():
    """Strada in prospettiva, cielo e colline, sfocata: il cartello e' il protagonista."""
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        k = y / 520
        d.line([0, y, W, y], fill=tuple(int(a + (b - a) * min(1, k)) for a, b in zip((120, 178, 232), (205, 228, 245))))
    d.polygon([(0, 560), (300, 470), (700, 520), (1100, 455), (1500, 510), (1920, 470), (1920, 640), (0, 640)], fill=(118, 166, 96))
    d.rectangle([0, 600, W, H], fill=(96, 150, 80))
    hx, hy = 1250, 560
    d.polygon([(hx - 30, hy), (hx + 30, hy), (W + 900, H), (-300, H)], fill=(70, 74, 80))
    for i in range(12):
        t0, t1 = (i / 12) ** 2, ((i + 0.5) / 12) ** 2
        y0, y1 = hy + (H - hy) * t0, hy + (H - hy) * t1
        x0, x1 = hx + (W / 2 + 300 - hx) * t0, hx + (W / 2 + 300 - hx) * t1
        w0, w1 = 1 + 12 * t0, 1 + 12 * t1
        d.polygon([(x0 - w0, y0), (x0 + w0, y0), (x1 + w1, y1), (x1 - w1, y1)], fill=(235, 235, 230))
    im = im.filter(ImageFilter.GaussianBlur(7))
    v = Image.new('RGBA', (W, H), (8, 20, 40, 70)); im = im.convert('RGBA'); im.alpha_composite(v)
    return im

def palo(base, x, y_top):
    d = ImageDraw.Draw(base)
    for i in range(36):
        k = i / 35; col = tuple(int(110 + 110 * math.sin(k * math.pi)) for _ in range(3))
        d.line([x - 18 + i, y_top, x - 18 + i, H], fill=col)

def a_capo(d, testo, f, larg):
    righe, riga = [], ''
    for p in testo.split():
        prova = (riga + ' ' + p).strip()
        if d.textlength(prova, font=f) <= larg: riga = prova
        else: righe.append(riga); riga = p
    return righe + [riga]

def bottone(d, x, y, w, h, testo, stato, k=1.0):
    col = {'neutro': (255, 255, 255, 235), 'giusto': VERDE + (255,), 'sbagliato': (120, 126, 136, 200)}[stato]
    tc = SCURO if stato == 'neutro' else BIANCO
    s = 1 + (0.06 * math.sin(min(1, k) * math.pi) if stato == 'giusto' else 0)
    cx, cy = x + w / 2, y + h / 2; w2, h2 = w * s / 2, h * s / 2
    d.rounded_rectangle([cx - w2, cy - h2, cx + w2, cy + h2], 28, fill=col)
    d.text((cx, cy), testo, font=F_BTN, fill=tc, anchor='mm')

def timer(d, cx, cy, frac, sec):
    d.ellipse([cx - 70, cy - 70, cx + 70, cy + 70], fill=(18, 22, 30, 220))
    d.arc([cx - 60, cy - 60, cx + 60, cy + 60], -90, -90 + 360 * frac, fill=GIALLO, width=12)
    d.text((cx, cy), str(sec), font=F_Q, fill=BIANCO, anchor='mm')

def main(out, senza_voce, quiz=None):
    QZ = quiz or QUIZ; dom = QZ['domande']; n = len(dom)
    testi = [QZ['intro']] + [x for q in dom for x in (q['voce_q'], q['voce_r'])] + [QZ['outro']]
    if senza_voce: voci = [(None, len(t.split()) / 2.55) for t in testi]
    else:
        from voce import tts_molti; voci = tts_molti(testi)
    T_IN = voci[0][1] + 1.0
    blocchi, t = [], T_IN
    for i in range(n):
        lq, lr = voci[1 + 2 * i][1], voci[2 + 2 * i][1]
        t_timer = 0.6 + lq + 0.3; t_riv = t_timer + T_PENSA; dur = t_riv + 0.3 + lr + 1.2
        blocchi.append(dict(t0=t, dur=dur, t_timer=t_timer, t_riv=t_riv, vq=voci[1 + 2 * i][0], vr=voci[2 + 2 * i][0])); t += dur
    t_out = t; fine = t + voci[-1][1] + 1.8
    print('durata', round(fine, 1), 's')

    # audio
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    if voci[0][0]: metti(0.4, leggi_wav(voci[0][0]))
    for b in blocchi:
        metti(b['t0'], whoosh(), 0.5)
        if b['vq']: metti(b['t0'] + 0.6, leggi_wav(b['vq']))
        for s in range(int(T_PENSA)): metti(b['t0'] + b['t_timer'] + s, tono(1800, 0.05, 0.35, 60), 0.8)
        metti(b['t0'] + b['t_riv'], ding(), 0.7)
        if b['vr']: metti(b['t0'] + b['t_riv'] + 0.3, leggi_wav(b['vr']))
    metti(t_out, whoosh(), 0.5)
    if voci[-1][0]: metti(t_out + 0.4, leggi_wav(voci[-1][0]))
    a = np.clip(a, -1, 1)
    with wave.open('/tmp/qc_mix.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/qc_mix.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', '/tmp/qc_mix_n.wav'], check=True)

    base = sfondo()
    grande = {(q.get('segnale'), q.get('valore')): SG.con_ombra(SG.segnale(q['segnale'], 470, q.get('valore'))) for q in dom if q.get('segnale')}
    tipi_p = {q['confronto'][0] for q in dom if q.get('confronto')} | {q['segnale'] for q in dom[:3] if q.get('segnale')}
    val = {q['segnale']: q.get('valore') for q in dom if q.get('segnale')}
    piccoli = {k: SG.con_ombra(SG.segnale(k, 190, val.get(k)), (6, 8), 6) for k in tipi_p}
    XS, YS = 520, 430                                  # centro del cartello

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', '/tmp/qc_mix_n.wav', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for f in range(int(fine * FPS)):
        tt = f / FPS; frm = base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        d.rounded_rectangle([W - 300, H - 86, W - 40, H - 34], 26, fill=BLU); d.text((W - 170, H - 60), 'GUIDIAMO', font=F_SM, fill=BIANCO, anchor='mm')
        if tt < T_IN:
            k = ease(tt / 0.5) * (1 - ease((tt - T_IN + 0.5) / 0.5))
            d.rounded_rectangle([W / 2 - 620, 330, W / 2 + 620, 500], 34, fill=GIALLO + (int(255 * k),))
            d.text((W / 2, 415), QZ.get('titolo', 'QUIZ CARTELLI'), font=F_TIT, fill=SCURO + (int(255 * k),), anchor='mm')
            d.text((W / 2, 580), QZ.get('sottotitolo', ''), font=F_Q, fill=(255, 255, 255, int(255 * k)), anchor='mm')
            for j, kk in enumerate([q['segnale'] for q in dom if q.get('segnale')][:3]):
                sp, pad = piccoli[kk]; x = W / 2 + (j - 1) * 260
                if k > 0.05:
                    tmp = sp.copy(); tmp.putalpha(Image.fromarray((np.array(sp.split()[3]) * k).astype(np.uint8)))
                    frm.alpha_composite(tmp, (int(x - sp.width / 2 + pad / 2), int(740 - sp.height / 2 + pad / 2)))
        elif tt < t_out:
            i = max(j for j, b in enumerate(blocchi) if b['t0'] <= tt); b = blocchi[i]; q = dom[i]; u = tt - b['t0']
            k = ease(u / 0.6)
            # palo + cartello che entra dall'alto con un piccolo rimbalzo
            yy = YS - (1 - k) * 700 + math.sin(min(1, u / 0.9) * math.pi * 2) * 12 * (1 - min(1, u / 0.9))
            if q.get('segnale'): palo(frm, XS, yy + 200)
            if q.get('segnale'):
                sp, pad = grande[(q['segnale'], q.get('valore'))]; frm.alpha_composite(sp, (int(XS - sp.width / 2 + pad / 2), int(yy - sp.height / 2 + pad / 2)))
            else:   # domanda senza cartello: grande punto di domanda
                ImageDraw.Draw(frm).text((XS, yy), '?', font=font(420, 900), fill=GIALLO, anchor='mm', stroke_width=14, stroke_fill=SCURO)
            d = ImageDraw.Draw(frm, 'RGBA')
            # pannello domanda
            px0 = 960 + (1 - ease((u - 0.2) / 0.5)) * 1000
            d.rounded_rectangle([px0, 90, px0 + 880, 940], 36, fill=(14, 24, 44, 215))
            d.text((px0 + 50, 130), f'DOMANDA {i + 1}/{n}', font=F_SM, fill=GIALLO)
            y = 200
            for r in a_capo(d, q['testo'], F_Q, 780): d.text((px0 + 50, y), r, font=F_Q, fill=BIANCO); y += 68
            riv = u >= b['t_riv']; kr = (u - b['t_riv']) / 0.5
            st_v = 'neutro' if not riv else ('giusto' if q['giusta'] else 'sbagliato')
            st_f = 'neutro' if not riv else ('giusto' if not q['giusta'] else 'sbagliato')
            bottone(d, px0 + 50, 470, 370, 120, 'VERO', st_v, kr); bottone(d, px0 + 460, 470, 370, 120, 'FALSO', st_f, kr)
            if b['t_timer'] <= u < b['t_riv']:
                rest = b['t_riv'] - u; timer(d, px0 + 440, 740, rest / T_PENSA, math.ceil(rest))
            if riv:
                ke = ease((u - b['t_riv'] - 0.3) / 0.5)
                d.rounded_rectangle([px0 + 50, 640, px0 + 830, 730], 20, fill=GIALLO + (int(255 * ke),))
                fn = F_Q
                while d.textlength(q['nome'], font=fn) > 740: fn = font(fn.size - 4, 800)
                d.text((px0 + 440, 685), q['nome'], font=fn, fill=SCURO + (int(255 * ke),), anchor='mm')
                yy2 = 765
                for r in a_capo(d, q['spiega'], F_SM, 780): d.text((px0 + 50, yy2), r, font=F_SM, fill=(255, 255, 255, int(255 * ke))); yy2 += 50
                # confronto: il segnale gemello sotto il cartello
                if q['confronto'] and u > b['t_riv'] + 2.0:
                    kc = ease((u - b['t_riv'] - 2.0) / 0.5); tipo, nome = q['confronto']
                    sp2, pad2 = piccoli[tipo]; x2, y2 = 250, 800
                    tmp = sp2.copy(); tmp.putalpha(Image.fromarray((np.array(sp2.split()[3]) * kc).astype(np.uint8)))
                    frm.alpha_composite(tmp, (int(x2 - sp2.width / 2 + pad2 / 2), int(y2 - sp2.height / 2 + pad2 / 2)))
                    d = ImageDraw.Draw(frm, 'RGBA')
                    d.text((x2, y2 + 120), nome, font=F_XS, fill=(255, 255, 255, int(255 * kc)), anchor='mt', stroke_width=4, stroke_fill=(0, 0, 0, int(200 * kc)))
                    d.text((x2, y2 - 130), 'NON CONFONDERLO CON', font=F_XS, fill=GIALLO + (int(255 * kc),), anchor='mb', stroke_width=4, stroke_fill=(0, 0, 0, int(200 * kc)))
        else:
            u = tt - t_out; k = ease(u / 0.5)
            d.rounded_rectangle([W / 2 - 560, 380, W / 2 + 560, 560], 34, fill=GIALLO + (int(255 * k),))
            d.text((W / 2, 470), 'QUANTI NE HAI INDOVINATI?', font=F_Q, fill=SCURO + (int(255 * k),), anchor='mm')
            d.text((W / 2, 640), 'Scrivilo nei commenti', font=F_Q, fill=(255, 255, 255, int(255 * k)), anchor='mm')
        ff.stdin.write(frm.convert('RGB').tobytes())
    ff.stdin.close(); ff.wait(); print('ok', out)

if __name__ == '__main__':
    qj = json.load(open(sys.argv[sys.argv.index('--quiz') + 1])) if '--quiz' in sys.argv else None
    main(sys.argv[1], '--senza-voce' in sys.argv, qj)
