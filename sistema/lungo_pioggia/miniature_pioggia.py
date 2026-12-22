"""Miniature A/B/C del lungo 'pioggia' (21/12/2026). Uso: python3 miniature_pioggia.py <cartella_out> <prefisso>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from miniature import *
from PIL import ImageEnhance
OUT, PRE = sys.argv[1], sys.argv[2]

def sfondo3d():
    im = Image.open(os.path.join(HERE, 'sfondo_miniatura.jpg')).convert('RGB').resize((TW, TH), Image.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.12).convert('RGBA'); vignetta(im, 120)
    d = ImageDraw.Draw(im); rng = np.random.default_rng(7)      # pioggia piu' visibile in piccolo
    for _ in range(170):
        x, y = int(rng.integers(0, TW)), int(rng.integers(0, TH)); d.line([x, y, x - 8, y + 40], fill=(225, 235, 245, 150), width=3)
    return im

def barra(img, cx, cy, d):   # X rossa sopra un cartello
    g = ImageDraw.Draw(img); r = d * 0.5
    for a, b in (((cx - r, cy - r), (cx + r, cy + r)), ((cx - r, cy + r), (cx + r, cy - r))):
        g.line([a, b], fill=SCURO, width=30); g.line([a, b], fill=ROSSO, width=18)

def A():   # domanda dell'hook: il 130 vale ancora quando piove? (il cartello col punto di domanda)
    img = sfondo3d()
    incolla_segnale(img, 'limite', 360, 400, 400, valore=130)
    testo_box(img, (545, 250), '?', 260, fg=BIANCO, bg=None, ang=-8)
    testo_box(img, (770, 110), 'CON LA', 96, fg=SCURO, bg=GIALLO, ang=3)
    testo_box(img, (735, 250), 'PIOGGIA', 104, fg=BIANCO, bg=ROSSO, ang=-3)
    logo(img); return img

def B():   # la risposta: 130 barrato -> 110
    img = sfondo3d()
    incolla_segnale(img, 'limite', 300, 400, 360, valore=130); barra(img, 300, 400, 300)
    testo_box(img, (505, 290), '→', 190, fg=GIALLO, bg=None)
    incolla_segnale(img, 'limite', 900, 400, 420, valore=110)
    testo_box(img, (TW / 2, 70), 'SE PIOVE', 104, fg=BIANCO, bg=ROSSO, anchor='mt')
    logo(img); return img

def C():   # quiz: strada sdrucciolevole + VERO o FALSO
    img = sfondo_blu()
    tri = Image.open(os.path.join(HERE, 'img', '24.png')).convert('RGBA'); s = 470 / tri.width
    for p in ((0, 0), (tri.width - 1, 0), (0, tri.height - 1), (tri.width - 1, tri.height - 1)):
        ImageDraw.floodfill(tri, p, (0, 0, 0, 0), thresh=40)
    tri = tri.resize((470, int(tri.height * s)), Image.LANCZOS); img.alpha_composite(tri, (90, 150))
    testo_box(img, (600, 150), '23 DOMANDE', 84, ang=2)
    testo_box(img, (690, 320), 'VERO', 104, fg=BIANCO, bg=VERDE, ang=-3)
    testo_box(img, (720, 480), 'FALSO?', 104, fg=BIANCO, bg=ROSSO, ang=3)
    logo(img); return img

for n, fn in (('A', A), ('B', B), ('C', C)):
    fn().convert('RGB').save(os.path.join(OUT, f'{PRE}_{n}.jpg'), quality=92)
g = Image.new('RGB', (1280, 1100), (24, 24, 24))
for i, n in enumerate('ABC'): g.paste(Image.open(os.path.join(OUT, f'{PRE}_{n}.jpg')).resize((640, 360)), ((i % 2) * 640, (i // 2) * 370))
g.save(os.path.join(OUT, 'griglia_miniature.jpg'))
