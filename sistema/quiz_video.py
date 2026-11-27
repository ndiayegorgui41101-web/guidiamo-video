"""Guidiamo - generatore di video quiz (1080x1920, 30 fps) in Python puro.
Uso: python3 quiz_video.py quiz.json out.mp4
quiz.json: {"titolo": "...", "domande": [{"q": "...", "opzioni": ["A","B","C"], "giusta": 1, "spiega": "..."}]}
"""
import json, math, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BLU, BLU2, GIALLO, BIANCO, ASFALTO = (11, 95, 176), (10, 79, 148), (255, 198, 41), (255, 255, 255), (43, 47, 54)
VERDE, ROSSO, SCURO = (29, 154, 78), (214, 64, 69), (27, 30, 35)
FONT = '/usr/share/fonts/truetype/google-fonts/ofl/montserrat/'

def font(size, peso='ExtraBold'):
    import glob
    path = [p for p in sorted(glob.glob(FONT + 'Montserrat*.ttf')) if 'Italic' not in p][0]
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([{'Black': 900, 'ExtraBold': 800, 'Bold': 700, 'SemiBold': 600}[peso]])
    return f

F_TIT, F_Q, F_OPT, F_SM, F_NUM = font(96, 'Black'), font(64), font(54, 'Bold'), font(46, 'SemiBold'), font(130, 'Black')
T_INTRO, T_Q, T_OUT = 2.2, 9.5, 3.0   # secondi
T_PENSA = 5.0                          # tempo per rispondere

def ease(t): t = max(0, min(1, t)); return 1 - (1 - t) ** 3

def a_capo(d, testo, f, larg):
    righe, riga = [], ''
    for p in testo.split():
        prova = (riga + ' ' + p).strip()
        if d.textlength(prova, font=f) <= larg: riga = prova
        else: righe.append(riga); riga = p
    righe.append(riga); return righe

def testo_centrato(d, y, righe, f, col, inter=1.18):
    h = f.size * inter
    for i, r in enumerate(righe):
        d.text((W / 2, y + i * h), r, font=f, fill=col, anchor='mt')
    return y + len(righe) * h

def sfondo(t):
    img = Image.new('RGB', (W, H), BLU); d = ImageDraw.Draw(img)
    # strada in basso con strisce che scorrono
    d.rectangle([0, 1560, W, H], fill=ASFALTO); d.rectangle([0, 1550, W, 1562], fill=BIANCO)
    off = int(t * 260) % 190
    for x in range(-190 + off, W, 190): d.rounded_rectangle([x, 1730, x + 110, 1744], 6, fill=GIALLO)
    macchina(d, 140 + 40 * math.sin(t * 1.3), 1600, (230, 57, 70))
    return img, d

def macchina(d, x, y, col, s=1.4):
    P = lambda px, py: (x + px * s, y + py * s)
    d.rounded_rectangle([*P(10, 28), *P(150, 56)], 14, fill=col)
    d.polygon([P(40, 30), P(56, 10), P(110, 10), P(128, 30)], fill=col)
    d.polygon([P(58, 15), P(80, 15), P(80, 29), P(46, 29)], fill=(207, 232, 255))
    d.polygon([P(86, 15), P(106, 15), P(120, 29), P(86, 29)], fill=(207, 232, 255))
    for cx in (42, 118):
        d.ellipse([*P(cx - 12, 44), *P(cx + 12, 68)], fill=SCURO); d.ellipse([*P(cx - 5, 51), *P(cx + 5, 61)], fill=(201, 206, 214))

def logo(d):
    d.rounded_rectangle([W / 2 - 170, 70, W / 2 + 170, 140], 35, fill=BLU2)
    d.text((W / 2, 105), 'GUIDIAMO', font=F_SM, fill=BIANCO, anchor='mm')

def frame_intro(t, quiz):
    img, d = sfondo(t); logo(d)
    k = ease(t / 0.6)
    y = 520 + (1 - k) * 200
    d.rounded_rectangle([110, y, W - 110, y + 150], 30, fill=GIALLO)
    d.text((W / 2, y + 75), 'QUIZ PATENTE', font=F_TIT, fill=SCURO, anchor='mm')
    righe = a_capo(d, quiz['titolo'], F_Q, 860)
    testo_centrato(d, y + 220, righe, F_Q, BIANCO)
    n = len(quiz['domande'])
    d.text((W / 2, y + 520), f'{n} domande · 5 secondi ciascuna', font=F_SM, fill=GIALLO, anchor='mt')
    return img

def frame_domanda(t, i, dom, tot, t_timer=0.6, t_rivela=None):
    img, d = sfondo(t); logo(d)
    k = ease(t / 0.5)
    # numero domanda
    d.text((W / 2, 200), f'DOMANDA {i + 1}/{tot}', font=F_SM, fill=GIALLO, anchor='mt')
    # card domanda
    x0 = 70 + (1 - k) * W
    righe = a_capo(d, dom['q'], F_Q, W - 260)
    hq = 90 + len(righe) * F_Q.size * 1.18
    d.rounded_rectangle([x0, 290, x0 + W - 140, 290 + hq], 36, fill=BIANCO)
    yq = 335
    for r in righe:
        d.text((x0 + (W - 140) / 2, yq), r, font=F_Q, fill=SCURO, anchor='mt'); yq += F_Q.size * 1.18
    # timer
    t_rivela = t_rivela if t_rivela is not None else t_timer + T_PENSA
    y_opt = 290 + hq + 60
    if t_timer <= t < t_rivela:
        rest = max(0, t_rivela - t); frac = rest / T_PENSA
        d.rounded_rectangle([110, y_opt, W - 110, y_opt + 22], 11, fill=BLU2)
        d.rounded_rectangle([110, y_opt, 110 + (W - 220) * frac, y_opt + 22], 11, fill=GIALLO)
    y_opt += 60
    # opzioni
    for j, op in enumerate(dom['opzioni']):
        kj = ease((t - 0.35 - j * 0.15) / 0.4)
        if kj <= 0: continue
        y = y_opt + j * 175 + (1 - kj) * 60
        col, txt = BIANCO, SCURO
        if t >= t_rivela:
            if j == dom['giusta']: col, txt = VERDE, BIANCO
            else: col, txt = (225, 228, 233), (130, 134, 140)
        pop = 1 + 0.06 * math.sin(min(1, (t - t_rivela) / 0.3) * math.pi) if (t >= t_rivela and j == dom['giusta']) else 1
        cx, w2, h2 = W / 2, (W - 180) / 2 * pop, 70 * pop
        d.rounded_rectangle([cx - w2, y, cx + w2, y + 2 * h2], 34, fill=col)
        lett = 'ABC'[j]
        d.ellipse([cx - w2 + 20, y + h2 - 45, cx - w2 + 110, y + h2 + 45], fill=GIALLO if col == BIANCO else BIANCO)
        d.text((cx - w2 + 65, y + h2), lett, font=F_OPT, fill=SCURO, anchor='mm')
        lines = a_capo(d, op, F_OPT, 2 * w2 - 190)
        for li, l in enumerate(lines[:2]):
            d.text((cx - w2 + 140, y + h2 + (li - (len(lines[:2]) - 1) / 2) * 60), l, font=F_OPT, fill=txt, anchor='lm')
    # spiegazione
    if t >= t_rivela + 0.4:
        ke = ease((t - t_rivela - 0.4) / 0.4)
        ys = y_opt + 3 * 175 + 20 + (1 - ke) * 40
        righe = a_capo(d, dom['spiega'], F_SM, W - 220)
        hb = 50 + len(righe) * F_SM.size * 1.2
        d.rounded_rectangle([90, ys, W - 90, ys + hb], 28, fill=BLU2)
        testo_centrato(d, ys + 25, righe, F_SM, BIANCO, 1.2)
    elif t_timer <= t < t_rivela:
        sec = math.ceil(t_rivela - t)
        d.text((W / 2, y_opt + 3 * 175 + 40), str(sec), font=F_NUM, fill=BIANCO, anchor='mt')
    return img

def frame_outro(t):
    img, d = sfondo(t); logo(d)
    k = ease(t / 0.5)
    y = 600 + (1 - k) * 150
    testo_centrato(d, y, ['Quante ne hai', 'indovinate?'], F_TIT, BIANCO, 1.15)
    d.rounded_rectangle([150, y + 300, W - 150, y + 420], 60, fill=GIALLO)
    d.text((W / 2, y + 360), 'Scrivilo nei commenti', font=F_OPT, fill=SCURO, anchor='mm')
    d.text((W / 2, y + 520), 'Seguici per un quiz ogni giorno', font=F_SM, fill=BIANCO, anchor='mt')
    return img

# ---------- suoni sintetizzati ----------
SR = 44100
def tono(f, dur, vol=0.4, dec=30, tipo='sin'):
    t = np.arange(int(SR * dur)) / SR
    w = np.sin(2 * np.pi * f * t) if tipo == 'sin' else np.sign(np.sin(2 * np.pi * f * t)) * 0.5
    return w * np.exp(-t * dec) * vol
def whoosh(dur=0.35, vol=0.25):
    n = int(SR * dur); r = np.random.default_rng(1).standard_normal(n)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    b = np.convolve(r, np.ones(30) / 30, 'same')
    return b * env * vol * 3
def ding():
    return tono(880, 0.9, 0.35, 5) + tono(1320, 0.9, 0.2, 6) + tono(1760, 0.9, 0.1, 8)
def tick():
    return tono(1500, 0.06, 0.35, 80) + tono(700, 0.06, 0.2, 90)

def colonna_sonora(durata, eventi):
    a = np.zeros(int(SR * (durata + 1)))
    for t0, s in eventi:
        i = int(t0 * SR); a[i:i + len(s)] += s[:len(a) - i]
    a = np.clip(a, -1, 1)
    return (a * 32767).astype(np.int16)

def main(qpath, out):
    quiz = json.load(open(qpath)); dom = quiz['domande']; n = len(dom)
    durata = T_INTRO + n * T_Q + T_OUT
    eventi = [(0, whoosh()), (0.1, tono(660, 0.25, 0.3, 12)), (0.25, tono(990, 0.3, 0.3, 10))]
    for i in range(n):
        t0 = T_INTRO + i * T_Q
        eventi.append((t0, whoosh()))
        for s in range(5): eventi.append((t0 + 0.6 + s, tick()))
        eventi.append((t0 + 0.6 + T_PENSA, ding()))
        eventi.append((t0 + 0.6 + T_PENSA + 0.4, whoosh(0.25, 0.15)))
    eventi.append((T_INTRO + n * T_Q, whoosh())); eventi.append((T_INTRO + n * T_Q + 0.3, ding()))
    with wave.open('/tmp/quiz_audio.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(colonna_sonora(durata, eventi).tobytes())
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', '/tmp/quiz_audio.wav', '-c:v', 'libx264', '-preset', 'veryfast',
                           '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', out], stdin=subprocess.PIPE)
    for f in range(int(durata * FPS)):
        t = f / FPS
        if t < T_INTRO: img = frame_intro(t, quiz)
        elif t < T_INTRO + n * T_Q:
            i = int((t - T_INTRO) // T_Q); img = frame_domanda(t - T_INTRO - i * T_Q, i, dom[i], n)
        else: img = frame_outro(t - T_INTRO - n * T_Q)
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait()
    print('ok', out, round(durata, 1), 's')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
