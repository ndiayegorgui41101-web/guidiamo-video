"""Guidiamo - libreria di segnali stradali italiani disegnati in Python (finto 3D: bordo metallico, lucentezza).
segnale(tipo, d, **param) -> PIL RGBA di larghezza ~d px.  ELENCO = tipi disponibili con il nome ufficiale.
Aggiungere un segnale SOLO se si e' sicuri di forma, colori e disegno (controllare sul Codice della Strada/Regolamento)."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import glob

ROSSO, BLU, BIANCO, NERO, GIALLO = (200, 16, 46), (0, 82, 156), (255, 255, 255), (20, 20, 22), (255, 184, 0)
FONT_DIR = '/usr/share/fonts/truetype/google-fonts/ofl/montserrat/'

ELENCO = {
    'sosta': 'Divieto di sosta', 'fermata': 'Divieto di fermata', 'transito': 'Divieto di transito', 'senso': 'Senso vietato',
    'limite': 'Limite massimo di velocità', 'precedenza': 'Dare precedenza', 'stop': 'Fermarsi e dare precedenza (STOP)',
    'diritto_precedenza': 'Strada con diritto di precedenza',
    'pericolo': 'Altri pericoli', 'incrocio_destra': 'Intersezione con precedenza a destra',
    'intersezione_diritto': 'Intersezione con diritto di precedenza', 'semaforo': 'Semaforo',
    'dritto': 'Direzione obbligatoria diritto', 'destra': 'Direzione obbligatoria a destra', 'sinistra': 'Direzione obbligatoria a sinistra',
    'passaggio_destra': 'Passaggio obbligatorio a destra', 'rotatoria': 'Rotatoria', 'parcheggio': 'Parcheggio',
    'senso_unico': 'Senso unico parallelo', 'alternato_dare': 'Dare precedenza nel senso unico alternato',
    'alternato_diritto': 'Diritto di precedenza nel senso unico alternato',
    'divieto_sorpasso': 'Divieto di sorpasso', 'fine_divieto_sorpasso': 'Fine del divieto di sorpasso',
    'catene': 'Catene per neve obbligatorie (circolazione solo con catene o pneumatici invernali)',
    'preavviso_precedenza': 'Preavviso di dare precedenza (con pannello della distanza)',
    'preavviso_stop': 'Preavviso di fermarsi e dare precedenza (con pannello STOP e distanza)',
    'fine_diritto_precedenza': 'Fine del diritto di precedenza',
    'intersezione_t_destra': 'Intersezione a T con diritto di precedenza, strada secondaria a destra',
    'intersezione_t_sinistra': 'Intersezione a T con diritto di precedenza, strada secondaria a sinistra',
    'confluenza_destra': 'Confluenza a destra',
    'confluenza_sinistra': 'Confluenza a sinistra',
}
# segnali disegnati con la figura ufficiale della banca dati dei quiz ministeriali (img_sign/<n>.png), sfondo bianco esterno tolto
UFFICIALI = {
    'preavviso_precedenza': 'precedenza_precedenza_preavviso_quiz42.png', 'preavviso_stop': 'precedenza_stop_preavviso_quiz43.png',
    'fine_diritto_precedenza': 'precedenza_fine_diritto_precedenza_quiz46.png',
    'intersezione_t_destra': 'precedenza_intersezione_t_destra_quiz48.png', 'intersezione_t_sinistra': 'precedenza_intersezione_t_sinistra_quiz49.png',
    'confluenza_destra': 'precedenza_confluenza_destra_quiz50.png', 'confluenza_sinistra': 'precedenza_confluenza_sinistra_quiz51.png',
}
import os
_DIR = os.path.dirname(os.path.abspath(__file__))

def _font(size, peso=800):
    path = [p for p in sorted(glob.glob(FONT_DIR + 'Montserrat*.ttf')) if 'Italic' not in p][0]
    f = ImageFont.truetype(path, size); f.set_variation_by_axes([peso]); return f

def _freccia(g, cx, cy, lun, larg, ang, col, punta=1.0):
    """freccia dritta centrata in (cx,cy), ang in gradi (0 = su)"""
    a = math.radians(ang); ux, uy = math.sin(a), -math.cos(a); nx, ny = -uy, ux
    h = lun / 2; pl = larg * 1.9 * punta; pp = larg * 1.6 * punta
    base = [(cx - ux * h + nx * larg / 2, cy - uy * h + ny * larg / 2), (cx - ux * h - nx * larg / 2, cy - uy * h - ny * larg / 2)]
    collo = [(cx + ux * (h - pp) - nx * larg / 2, cy + uy * (h - pp) - ny * larg / 2), (cx + ux * (h - pp) + nx * larg / 2, cy + uy * (h - pp) + ny * larg / 2)]
    g.polygon([base[0], base[1], collo[0], collo[1]], fill=col)
    g.polygon([(cx + ux * (h - pp) + nx * pl / 2, cy + uy * (h - pp) + ny * pl / 2), (cx + ux * h, cy + uy * h),
               (cx + ux * (h - pp) - nx * pl / 2, cy + uy * (h - pp) - ny * pl / 2)], fill=col)

def _freccia_curva(g, cx, cy, r, larg, a0, a1, col):
    """arco liscio con punta: angoli in gradi matematici (0 = destra), percorso da a0 ad a1"""
    n = 80; ap = a1 - (a1 - a0) * 0.22                 # l'arco si ferma dove inizia la punta
    for i in range(n + 1):
        a = math.radians(a0 + (ap - a0) * i / n); x, y = cx + r * math.cos(a), cy - r * math.sin(a)
        g.ellipse([x - larg / 2, y - larg / 2, x + larg / 2, y + larg / 2], fill=col)
    s = 1 if a1 > a0 else -1; a = math.radians(ap)
    bx, by = cx + r * math.cos(a), cy - r * math.sin(a); tx, ty = -math.sin(a) * s, -math.cos(a) * s   # tangente
    nx, ny = math.cos(a), -math.sin(a); L = r * math.radians(abs(a1 - ap)) * 1.15
    g.polygon([(bx + nx * larg * 1.05, by + ny * larg * 1.05), (bx + tx * L, by + ty * L), (bx - nx * larg * 1.05, by - ny * larg * 1.05)], fill=col)

def _lucido(im, forza=0.35):
    S = im.width; lum = Image.new('L', im.size, 0); gl = ImageDraw.Draw(lum)
    gl.ellipse([S * 0.02, S * 0.02, S * 0.62, S * 0.62], fill=70); lum = lum.filter(ImageFilter.GaussianBlur(S * 0.12))
    a = np.array(im).astype(np.float32); L = np.array(lum)[..., None].astype(np.float32) / 255
    a[..., :3] = np.clip(a[..., :3] * (1 - L * forza) + 255 * L * forza, 0, 255)
    return Image.fromarray(a.astype(np.uint8))

def _auto_fronte(g, cx, cy, w, col, fondo=BIANCO):
    """auto vista di fronte come nei segnali di divieto di sorpasso (fig. II.48/II.49): tetto basso con parabrezza, corpo largo con griglia, due ruote"""
    top, mid, bot = cy - w * 0.30, cy - w * 0.08, cy + w * 0.20
    g.polygon([(cx - w * 0.40, mid + w * 0.02), (cx - w * 0.29, top), (cx + w * 0.29, top), (cx + w * 0.40, mid + w * 0.02)], fill=col)   # tetto
    g.polygon([(cx - w * 0.32, mid), (cx - w * 0.24, top + w * 0.05), (cx + w * 0.24, top + w * 0.05), (cx + w * 0.32, mid)], fill=fondo)  # parabrezza
    g.rounded_rectangle([cx - w * 0.5, mid, cx + w * 0.5, bot], int(w * 0.05), fill=col)                              # corpo
    for k in range(4):                                                                                              # griglia
        y = mid + w * 0.05 + k * w * 0.04
        g.rectangle([cx - w * 0.46, y, cx - w * 0.17, y + w * 0.018], fill=fondo); g.rectangle([cx + w * 0.17, y, cx + w * 0.46, y + w * 0.018], fill=fondo)
    g.rectangle([cx - w * 0.12, mid + w * 0.06, cx + w * 0.12, mid + w * 0.13], fill=fondo)                         # targa
    for sx in (-1, 1):                                                                                              # ruote
        g.rectangle([cx + sx * w * 0.38 - w * 0.07, bot - w * 0.01, cx + sx * w * 0.38 + w * 0.07, bot + w * 0.11], fill=col)

def _ufficiale(nome, d):
    """figura ufficiale dei quiz: tolgo il bianco esterno (riempimento dai bordi), la metto in un quadrato d x ~1.12d come gli altri"""
    S = 3; D = d * S; m = int(D * 0.06); W = D + 2 * m
    src = Image.open(os.path.join(_DIR, 'img_segnali', nome)).convert('RGBA'); src = src.resize((src.width * 3, src.height * 3), Image.LANCZOS)
    a = np.array(src); rgb = a[..., :3].astype(int); bianco = (rgb.min(axis=2) > 235)
    mk = Image.fromarray(np.where(rgb.min(axis=2) > 225, 255, 0).astype(np.uint8)).copy(); w, h = mk.size
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]:
        if mk.getpixel(xy) == 255: ImageDraw.floodfill(mk, xy, 128)
    fuori = np.array(Image.fromarray(np.where(np.array(mk) == 128, 255, 0).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    fuori &= rgb.min(axis=2) > 170
    a[..., 3] = np.where(fuori, 0, a[..., 3]); src = Image.fromarray(a)
    k = D / max(src.width, src.height); src = src.resize((int(src.width * k), int(src.height * k)), Image.LANCZOS)
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0)); im.alpha_composite(src, ((W - src.width) // 2, (W - src.height) // 2))
    im = _lucido(im, 0.2)
    return im.resize((W // S, W // S), Image.LANCZOS)

def segnale(tipo, d=300, valore=None):
    if tipo not in ELENCO: raise KeyError(f'segnale {tipo!r} non nella libreria: {sorted(ELENCO)}')
    if tipo in UFFICIALI: return _ufficiale(UFFICIALI[tipo], d)
    S = 3; D = d * S; m = int(D * 0.06); W = D + 2 * m
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    c = W / 2; r = D / 2
    disco = lambda rr, col: g.ellipse([c - rr, c - rr, c + rr, c + rr], fill=col)
    METAL = (150, 154, 160)

    if tipo in ('sosta', 'fermata', 'transito', 'limite', 'alternato_dare'):
        disco(r, METAL); disco(r * 0.965, BIANCO); disco(r * 0.92, ROSSO)
        r3 = r * 0.72; disco(r3, BLU if tipo in ('sosta', 'fermata') else BIANCO)
        if tipo in ('sosta', 'fermata'):
            bw = r3 * 0.30
            for ang in ((45,) if tipo == 'sosta' else (45, -45)):
                a = math.radians(ang); dx, dy = math.cos(a) * r3, math.sin(a) * r3; nx, ny = -math.sin(a) * bw / 2, math.cos(a) * bw / 2
                g.polygon([(c - dx + nx, c - dy + ny), (c + dx + nx, c + dy + ny), (c + dx - nx, c + dy - ny), (c - dx - nx, c - dy - ny)], fill=ROSSO)
            cor = Image.new('RGBA', im.size, (0, 0, 0, 0)); gc = ImageDraw.Draw(cor)
            gc.ellipse([c - r * 0.92, c - r * 0.92, c + r * 0.92, c + r * 0.92], fill=ROSSO); gc.ellipse([c - r3, c - r3, c + r3, c + r3], fill=(0, 0, 0, 0))
            im.alpha_composite(cor); g = ImageDraw.Draw(im)
        elif tipo == 'limite':
            t = str(valore or 50); fs = int(r3 * (1.05 if len(t) < 3 else 0.78))
            g.text((c, c + r3 * 0.03), t, font=_font(fs, 800), fill=NERO, anchor='mm')
        elif tipo == 'alternato_dare':   # nostra freccia rossa in su a destra, quella di fronte nera in giu' a sinistra
            _freccia(g, c - r3 * 0.33, c, r3 * 1.3, r3 * 0.2, 180, NERO); _freccia(g, c + r3 * 0.33, c, r3 * 1.3, r3 * 0.2, 0, ROSSO)
    elif tipo == 'senso':
        disco(r, METAL); disco(r * 0.965, BIANCO); disco(r * 0.94, ROSSO)
        g.rounded_rectangle([c - r * 0.72, c - r * 0.15, c + r * 0.72, c + r * 0.15], int(r * 0.02), fill=BIANCO)
    elif tipo in ('dritto', 'destra', 'sinistra', 'passaggio_destra', 'rotatoria'):
        disco(r, METAL); disco(r * 0.965, BIANCO); disco(r * 0.93, BLU); r3 = r * 0.93
        if tipo == 'dritto': _freccia(g, c, c, r3 * 1.35, r3 * 0.26, 0, BIANCO)
        if tipo == 'destra': _freccia(g, c, c, r3 * 1.35, r3 * 0.26, 90, BIANCO)
        if tipo == 'sinistra': _freccia(g, c, c, r3 * 1.35, r3 * 0.26, -90, BIANCO)
        if tipo == 'passaggio_destra': _freccia(g, c, c, r3 * 1.35, r3 * 0.26, 135, BIANCO)
        if tipo == 'rotatoria':      # tre frecce curve in senso antiorario
            for k in range(3):
                a0 = 90 + k * 120 + 14; _freccia_curva(g, c, c, r3 * 0.5, r3 * 0.16, a0, a0 + 92, BIANCO)
    elif tipo in ('precedenza', 'pericolo', 'incrocio_destra', 'intersezione_diritto', 'semaforo'):
        h = D * 0.88; giu = tipo == 'precedenza'
        def tri(scala, col):
            hh = h * scala; ww = hh * 2 / math.sqrt(3); y0 = c - h * 0.42 + (h - hh) * (0.62 if not giu else 0.38)
            if giu: y0 = c - h * 0.58 + (h - hh) * 0.38
            pts = [(c - ww / 2, y0 + hh), (c + ww / 2, y0 + hh), (c, y0)] if not giu else [(c - ww / 2, y0), (c + ww / 2, y0), (c, y0 + hh)]
            g.polygon(pts, fill=col); return pts
        tri(1.0, METAL); tri(0.95, BIANCO); tri(0.89, ROSSO); inn = tri(0.62, BIANCO)
        cy = (sum(p[1] for p in inn) / 3); s = h * 0.62
        if tipo == 'pericolo':
            g.rounded_rectangle([c - s * 0.05, cy - s * 0.26, c + s * 0.05, cy + s * 0.08], int(s * 0.03), fill=NERO)
            g.ellipse([c - s * 0.055, cy + s * 0.14, c + s * 0.055, cy + s * 0.25], fill=NERO)
        if tipo == 'incrocio_destra':
            for ang in (45, -45):
                a = math.radians(ang); dx, dy = math.cos(a) * s * 0.33, math.sin(a) * s * 0.33
                g.line([(c - dx, cy + s * 0.06 - dy), (c + dx, cy + s * 0.06 + dy)], fill=NERO, width=int(s * 0.13))
        if tipo == 'intersezione_diritto':
            g.rectangle([c - s * 0.07, cy - s * 0.25, c + s * 0.07, cy + s * 0.3], fill=NERO)
            g.rectangle([c - s * 0.28, cy + s * 0.02, c + s * 0.28, cy + s * 0.07], fill=NERO)
        if tipo == 'semaforo':
            g.rounded_rectangle([c - s * 0.1, cy - s * 0.28, c + s * 0.1, cy + s * 0.3], int(s * 0.06), fill=NERO)
            for k, col in enumerate(((230, 30, 30), (255, 190, 0), (30, 170, 70))):
                yy = cy - s * 0.18 + k * s * 0.19; g.ellipse([c - s * 0.065, yy - s * 0.065, c + s * 0.065, yy + s * 0.065], fill=col)
    elif tipo == 'stop':
        def otto(rr, col): g.polygon([(c + rr * math.cos(math.radians(22.5 + 45 * k)), c + rr * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)], fill=col)
        otto(r, METAL); otto(r * 0.965, BIANCO); otto(r * 0.92, ROSSO)
        g.text((c, c), 'STOP', font=_font(int(r * 0.52), 800), fill=BIANCO, anchor='mm')
    elif tipo in ('diritto_precedenza', 'fine_diritto_precedenza'):
        rombo = lambda rr, col: g.polygon([(c, c - rr), (c + rr, c), (c, c + rr), (c - rr, c)], fill=col)
        rombo(r, METAL); rombo(r * 0.965, NERO); rombo(r * 0.93, BIANCO); rombo(r * 0.62, GIALLO)
        if tipo == 'fine_diritto_precedenza':
            lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); gl = ImageDraw.Draw(lay)
            for k in range(-3, 4):
                off = k * r * 0.13; gl.line([(c - r + off, c + r * 0.0 + off - r), (c + r + off, c + r + off)], fill=(60, 60, 60), width=int(r * 0.045))
            mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).polygon([(c, c - r * 0.9), (c + r * 0.9, c), (c, c + r * 0.9), (c - r * 0.9, c)], fill=255)
            lay.putalpha(Image.fromarray(np.minimum(np.array(lay.split()[3]), np.array(mask)))); im.alpha_composite(lay); g = ImageDraw.Draw(im)
    elif tipo in ('parcheggio', 'senso_unico', 'alternato_diritto'):
        lato = D * (0.9 if tipo != 'senso_unico' else 0.92); hh = lato if tipo != 'senso_unico' else lato * 0.55
        box = lambda k, col, rad: g.rounded_rectangle([c - lato / 2 * k, c - hh / 2 * k - (lato - hh) * 0 , c + lato / 2 * k, c + hh / 2 * k], int(rad), fill=col)
        box(1.0, METAL, lato * 0.07); box(0.97, BIANCO, lato * 0.06); box(0.92, BLU, lato * 0.05)
        if tipo == 'parcheggio': g.text((c, c + lato * 0.02), 'P', font=_font(int(lato * 0.72), 800), fill=BIANCO, anchor='mm')
        if tipo == 'senso_unico': _freccia(g, c, c, lato * 0.7, hh * 0.22, 90, BIANCO)
        if tipo == 'alternato_diritto':   # nostra freccia bianca in su a destra, quella di fronte rossa in giu' a sinistra
            _freccia(g, c - lato * 0.17, c, lato * 0.62, lato * 0.1, 180, ROSSO); _freccia(g, c + lato * 0.17, c, lato * 0.62, lato * 0.1, 0, BIANCO)
    elif tipo == 'divieto_sorpasso':      # fig. II.48: auto ROSSA a sinistra, auto NERA a destra (disegno dei quiz ministeriali)
        disco(r, METAL); disco(r * 0.965, BIANCO); disco(r * 0.92, ROSSO); r3 = r * 0.72; disco(r3, BIANCO)
        _auto_fronte(g, c - r3 * 0.5, c, r3 * 0.82, ROSSO); _auto_fronte(g, c + r3 * 0.5, c, r3 * 0.82, NERO)
    elif tipo == 'fine_divieto_sorpasso': # fig. II.49: fondo bianco, bordo sottile, auto grigie, banda nera obliqua
        GR = (150, 152, 156)
        disco(r, METAL); disco(r * 0.965, NERO); disco(r * 0.945, BIANCO); r3 = r * 0.72
        _auto_fronte(g, c - r * 0.5, c, r * 0.58, GR); _auto_fronte(g, c + r * 0.5, c, r * 0.58, GR)
        msk = Image.new('L', im.size, 0); gm = ImageDraw.Draw(msk); gm.ellipse([c - r * 0.945, c - r * 0.945, c + r * 0.945, c + r * 0.945], fill=255)
        band = Image.new('RGBA', im.size, (0, 0, 0, 0)); gb = ImageDraw.Draw(band); bw = r * 0.2; a = math.radians(-79)
        ux, uy = math.cos(a), math.sin(a); nx, ny = -uy * bw / 2, ux * bw / 2; L = r * 1.2
        gb.polygon([(c - ux * L + nx, c - uy * L + ny), (c + ux * L + nx, c + uy * L + ny), (c + ux * L - nx, c + uy * L - ny), (c - ux * L - nx, c - uy * L - ny)], fill=NERO + (255,))
        band.putalpha(Image.fromarray(np.minimum(np.array(band.split()[3]), np.array(msk)))); im.alpha_composite(band); g = ImageDraw.Draw(im)
    elif tipo == 'catene':                # figura ufficiale dei quiz ministeriali (banca dati, img_sign/107) dentro il bordo metallico
        disco(r, METAL); rr = r * 0.965
        fig = Image.open(os.path.join(_DIR, 'img_segnali', 'obbligo_catene_quiz107.png')).convert('RGBA').resize((int(2 * rr), int(2 * rr)), Image.LANCZOS)
        msk = Image.new('L', fig.size, 0); ImageDraw.Draw(msk).ellipse([0, 0, fig.width - 1, fig.height - 1], fill=255)
        fig.putalpha(msk); im.alpha_composite(fig, (int(c - rr), int(c - rr))); g = ImageDraw.Draw(im)
    im = _lucido(im)
    return im.resize((W // S, W // S), Image.LANCZOS)

def con_ombra(sp, off=(12, 16), blur=12, op=0.5):
    a = np.array(sp.split()[3]).astype(np.float32) * op
    pad = blur * 3; out = Image.new('RGBA', (sp.width + pad * 2 + off[0], sp.height + pad * 2 + off[1]), (0, 0, 0, 0))
    sh = Image.new('RGBA', sp.size, (0, 0, 0, 255)); sh.putalpha(Image.fromarray(a.astype(np.uint8)))
    out.alpha_composite(sh, (pad + off[0], pad + off[1])); out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(sp, (pad, pad)); return out, pad

if __name__ == '__main__':   # tavola di controllo con tutti i segnali
    tipi = list(ELENCO); n = len(tipi); col = 6; lato = 260
    tav = Image.new('RGB', (col * lato, ((n + col - 1) // col) * (lato + 40)), (90, 120, 150)); d = ImageDraw.Draw(tav)
    for i, t in enumerate(tipi):
        sp = segnale(t, 210, 90 if t == 'limite' else None); x, y = (i % col) * lato, (i // col) * (lato + 40)
        tav.paste(sp, (x + (lato - sp.width) // 2, y + 10), sp); d.text((x + lato / 2, y + lato + 8), t, font=_font(18, 700), fill=BIANCO, anchor='mt')
    tav.save('/tmp/tavola_segnali.png'); print('ok', n, 'segnali')
