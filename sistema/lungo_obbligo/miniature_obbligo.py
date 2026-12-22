"""Miniature A/B/C del lungo 'Tutti i cartelli di obbligo spiegati'. Uso: python3 miniature_obbligo.py cartella_uscita prefisso"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(QUI, '..'))
import miniature as M
TW, TH = M.TW, M.TH
def segno(n, d):
    im = Image.open(os.path.join(QUI, 'img', f'{n}.png')).convert('RGBA'); s = d / max(im.size)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
def incolla(img, n, cx, cy, d, ang=0, carta=True):
    s = segno(n, d)
    if carta:
        pad = int(d * .07); c = Image.new('RGBA', (s.width + 2 * pad, s.height + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(c).rounded_rectangle([0, 0, c.width - 1, c.height - 1], int(d * .1), fill=(251, 247, 239, 255)); c.alpha_composite(s, (pad, pad)); s = c
    if ang: s = s.rotate(ang, expand=True, resample=Image.BICUBIC)
    sh = Image.new('RGBA', s.size, (0, 0, 0, 255)); sh.putalpha(s.split()[3].point(lambda v: int(v * .5))); sh = sh.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(sh, (int(cx - s.width / 2 + 8), int(cy - s.height / 2 + 12))); img.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))
def sfondo3d():
    bg = Image.open(os.path.join(QUI, 'sfondo_miniatura.png')).convert('RGBA').crop((560, 170, 1880, 912)).resize((TW, TH), Image.LANCZOS)
    bg = ImageEnhance.Brightness(bg).enhance(.82); return bg
def A():   # incrocio 3D + 3 cartelli grandi + TUTTI E 29
    img = sfondo3d()
    for n, x, y, d, a in [(104, 230, 230, 250, 4), (95, 200, 520, 280, -6), (102, 480, 500, 250, 5)]: incolla(img, n, x, y, d, a)
    M.testo_box(img, (930, 160), 'TUTTI E 29', 118, anchor='mt', ang=-2)
    M.testo_box(img, (930, 340), 'IN 8 MINUTI', 84, fg=M.BIANCO, bg=M.ROSSO, anchor='mt', ang=2)
    M.logo(img); return img
def B():   # muro con tutti e 29 + LI SAI TUTTI?
    img = M.sfondo_blu(); rng = np.random.default_rng(5); ns = list(range(93, 121)) + [150]
    for i, n in enumerate(ns):
        r, c = divmod(i, 8); incolla(img, n, 95 + c * 156, 150 + r * 160 + (c % 2) * 22, 140, int(rng.integers(-7, 7)))
    img.alpha_composite(Image.new('RGBA', (TW, TH), (8, 20, 40, 90)))
    M.testo_box(img, (TW / 2, 220), 'CARTELLI DI OBBLIGO', 92, anchor='mt', ang=-2)
    M.testo_box(img, (TW / 2, 390), 'LI SAI TUTTI?', 104, fg=M.BIANCO, bg=M.ROSSO, anchor='mt', ang=2)
    M.logo(img); return img
def C():   # trappola: passaggio obbligatorio = svolta? FALSO
    img = sfondo3d()
    incolla(img, 102, 330, 400, 430, -4)
    M.testo_box(img, (910, 150), 'DEVI GIRARE', 90, anchor='mt', ang=-2)
    M.testo_box(img, (910, 280), 'A DESTRA?', 90, anchor='mt', ang=-1)
    M.testo_box(img, (910, 450), 'FALSO', 110, fg=M.BIANCO, bg=M.ROSSO, anchor='mt', ang=3)
    M.logo(img); return img
if __name__ == '__main__':
    out, pre = sys.argv[1], sys.argv[2]
    for k, fn in zip('ABC', (A, B, C)): fn().convert('RGB').save(os.path.join(out, f'{pre}_{k}.jpg'), quality=90)
    print('ok')
