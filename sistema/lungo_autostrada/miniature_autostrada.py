"""Miniature A/B/C del lungo 'autostrada' (24/12/2026) sui fotogrammi 3D puliti. Uso: python3 miniature_autostrada.py <cartella_out> <prefisso>"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from miniature import *
from PIL import ImageEnhance
OUT, PRE = sys.argv[1], sys.argv[2]
def sfondo(f, x, y, w):
    im = Image.open(os.path.join(HERE, f)).convert('RGB').crop((x, y, x+w, y+w*9//16)).resize((TW, TH), Image.LANCZOS)
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.2)).enhance(1.1).convert('RGBA'); vignetta(im, 90); return im
def freccia_curva(im, P, col, sp=40, testa=62):
    """freccia lungo una curva di Bezier quadratica (p0, controllo, p1), bordo bianco"""
    p0, c, p1 = P; q = [((1-t)**2*p0[0]+2*t*(1-t)*c[0]+t*t*p1[0], (1-t)**2*p0[1]+2*t*(1-t)*c[1]+t*t*p1[1]) for t in [i/60 for i in range(61)]]
    a = math.atan2(p1[1]-c[1], p1[0]-c[0]); g = ImageDraw.Draw(im)
    for d, colr in ((12, BIANCO), (0, col)):
        r = (sp+d)/2
        for x, y in q: g.ellipse([x-r, y-r, x+r, y+r], fill=colr)
        L, W = testa*1.5+d*1.6, testa+d
        g.polygon([(p1[0]+L*math.cos(a), p1[1]+L*math.sin(a)), (p1[0]-d*math.cos(a)+W*math.sin(a), p1[1]-d*math.sin(a)-W*math.cos(a)), (p1[0]-d*math.cos(a)-W*math.sin(a), p1[1]-d*math.sin(a)+W*math.cos(a))], fill=colr)
VERDE_F = (24, 200, 110)
def A():   # la domanda di chi ha paura (schema 'COME ESCO?', la miniatura che ha vinto l'8/12)
    im = sfondo('sfondo_A.jpg', 560, 250, 1200)
    freccia_curva(im, ((612, 368), (548, 326), (476, 300)), VERDE_F, sp=46, testa=66)
    testo_box(im, (400, 26), 'COME ENTRO?', 104, fg=BIANCO, bg=ROSSO); logo_piccolo(im); return im
def B():   # errore: ferma in fondo alla corsia, il camion passa
    im = sfondo('sfondo_B.jpg', 420, 200, 1150)
    testo_box(im, (40, 520), 'FERMA QUI?', 108, fg=BIANCO, bg=ROSSO); logo_piccolo(im); return im
def C():   # errore: retromarcia sull'emergenza
    im = sfondo('sfondo_C.jpg', 480, 230, 1200)
    freccia_curva(im, ((305, 350), (300, 280), (270, 215)), (225, 40, 40), sp=46, testa=66)
    testo_box(im, (470, 520), 'INDIETRO?', 112, fg=BIANCO, bg=ROSSO); logo_piccolo(im); return im
for n, f in zip('ABC', (A, B, C)): f().convert('RGB').save(f'{OUT}/{PRE}_{n}.jpg', quality=92)
