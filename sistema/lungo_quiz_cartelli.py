"""Guidiamo - prova formato lungo QUIZ CARTELLI (16:9, 1920x1080, 30 fps), domande vero/falso come all'esame.
Uso: python3 lungo_quiz_cartelli.py out.mp4 [--quiz quiz.json] [--senza-voce]
quiz.json: {"titolo": "QUIZ CARTELLI", "sottotitolo": "...", "intro": voce, "outro": voce, "domande": [
  {"segnale": tipo di segnali.ELENCO o null, "valore": 50 (solo limite), "testo": "...", "voce_q": "...", "giusta": true/false,
   "nome": "NOME SEGNALE", "spiega": "...", "voce_r": "...", "confronto": ["tipo", "NOME"] o null, "figura": {"tipo": "distanza"|"secondo"|"arresto"|"rotatoria"|"sorpasso" (con "variante": sinistra|continua|frontale|rientro|autostrada|destra)|"meteo" (variante neve|ghiaccio|nebbia|sgombraneve)|"immagine" (con "file", "centro", "zoom"), "kmh": 50, "etichetta": "..."} o assente}]}
Versione "spiegata": un elemento con "tipo": "spiega" e' una scheda senza timer (segnale, "nome" come titolo, "spiega" come testo,
"voce_q" come voce, "extra": [[tipo, valore, "ETICHETTA"], ...] cartelli piccoli in basso); "capitolo": "..." su un elemento apre un capitolo.
--tempi tempi.json salva l'inizio di ogni capitolo (per i capitoli della descrizione)."""
import json
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segnali as SG
from lungo_parcheggio_s import font, ease, whoosh, ding, tono, leggi_wav, BLU, GIALLO, BIANCO, SCURO

W, H, FPS, SR = 1920, 1080, 30, 44100
T_PENSA = 4.0
TEMPI = None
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

def lufs(mp4):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', mp4, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(r[r.rindex('I:'):].split()[1])

def normalizza(mp4, target=-14.0):
    """Porta l'audio a -14 LUFS: guadagno misurato + limitatore (picchi sotto -1,5 dB), fino a 3 giri. Il video non viene ricodificato.
    (loudnorm a uno o due passaggi restava a -16/-17 LUFS sulle tracce con molte pause.)"""
    for _ in range(3):
        g = target - lufs(mp4)
        if abs(g) < 0.5: break
        tmp = mp4 + '.norm.mp4'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp4, '-c:v', 'copy', '-af', f'volume={g + 0.3:.2f}dB,alimiter=limit=0.84:level=false',
                        '-ar', '44100', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', tmp], check=True)
        os.replace(tmp, mp4)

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


# ---------- figure per le domande senza cartello (dall'alto, stesse auto delle manovre) ----------
def figura(fg):
    """fg: {"tipo": "distanza"|"secondo"|"arresto", "kmh": 50, "etichetta": "..."} -> RGBA ~900x620 (centro = centro del disegno)."""
    import lungo_parcheggio_s as LP
    Wf, Hf = 900, 620; im = Image.new('RGBA', (Wf, Hf), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    tipo = fg.get('tipo', 'distanza')
    d.rounded_rectangle([0, 0, Wf - 1, Hf - 1], 36, fill=(14, 24, 44, 150))           # fondo scuro: la figura si legge su ogni sfondo
    def strada(y0, y1):
        d.rounded_rectangle([10, y0, Wf - 10, y1], 26, fill=(62, 65, 70, 245))
        d.rectangle([10, y0 + 8, Wf - 10, y0 + 14], fill=(235, 235, 230)); d.rectangle([10, y1 - 14, Wf - 10, y1 - 8], fill=(235, 235, 230))
    def auto(col, cx, cy):
        ppm, LP.PPM = LP.PPM, 70.0; sp = LP.auto_sprite(col); LP.PPM = ppm; sp = sp.resize((int(sp.width * 0.82), int(sp.height * 0.82)), Image.LANCZOS)
        a = np.array(sp.split()[3]); om = Image.fromarray((a * 0.5).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
        nero = Image.new('RGBA', sp.size, (0, 0, 0, 255)); nero.putalpha(om)
        im.alpha_composite(nero, (int(cx - sp.width / 2 + 8), int(cy - sp.height / 2 + 10)))
        im.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
    def freccia(x0, x1, y, col=GIALLO):
        d.line([x0 + 18, y, x1 - 18, y], fill=col, width=9)
        d.polygon([(x0, y), (x0 + 30, y - 20), (x0 + 30, y + 20)], fill=col); d.polygon([(x1, y), (x1 - 30, y - 20), (x1 - 30, y + 20)], fill=col)
    def badge(x, y, t, fondo=BIANCO, col=SCURO):
        f = F_Q; tw = d.textlength(t, font=f)
        d.rounded_rectangle([x - tw / 2 - 26, y - 44, x + tw / 2 + 26, y + 44], 22, fill=fondo); d.text((x, y), t, font=f, fill=col, anchor='mm')
    if tipo in ('distanza', 'secondo'):
        strada(150, 400)
        if tipo == 'distanza':
            auto((238, 238, 232), 720, 275); auto(LP.ROSSO, 190, 275)
            freccia(318, 592, 470); d.text((455, 530), fg.get('etichetta', 'DISTANZA DI SICUREZZA'), font=F_XS, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        else:
            auto(LP.ROSSO, 190, 275); freccia(318, 860, 470)
            d.text((595, 530), 'IN 1 SECONDO', font=F_SM, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        if fg.get('kmh'): badge(190, 80, f"{fg['kmh']} km/h", GIALLO)
    elif tipo == 'rotatoria':                # la rotatoria dall'alto del video lungo_rotatoria (stessa grafica)
        import lungo_rotatoria as R
        global _ROT
        if '_ROT' not in globals() or _ROT is None: _ROT = R.costruisci_maschera()[1]
        sf = R.sfondo(_ROT, fg.get('variante', 'precedenza')).crop((W / 2 - 700, H / 2 - 470, W / 2 + 700, H / 2 + 470)).resize((860, 578), Image.LANCZOS)
        mk = Image.new('L', sf.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, sf.width - 1, sf.height - 1], 30, fill=255)
        im.paste(sf, (20, 21), mk)
        if fg.get('etichetta'):
            tw = d.textlength(fg['etichetta'], font=F_SM)
            d.rounded_rectangle([450 - tw / 2 - 24, 530, 450 + tw / 2 + 24, 600], 20, fill=GIALLO); d.text((450, 565), fg['etichetta'], font=F_SM, fill=SCURO, anchor='mm')
    elif tipo == 'immagine':                 # fotogramma di un video lungo (es. --figure di lungo_uscita_stretto.py)
        src = Image.open(fg['file']).convert('RGB'); cx, cy = fg.get('centro', (src.width / 2, src.height / 2)); z = fg.get('zoom', 1.0)
        w2, h2 = 700 / z, 470 / z
        cx = min(max(cx, w2), src.width - w2); cy = min(max(cy, h2), src.height - h2)      # il ritaglio resta dentro il fotogramma (niente bande nere)
        sf = src.crop((int(cx - w2), int(cy - h2), int(cx + w2), int(cy + h2))).resize((860, 578), Image.LANCZOS)
        mk = Image.new('L', sf.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, sf.width - 1, sf.height - 1], 30, fill=255)
        im.paste(sf, (20, 21), mk)
        if fg.get('etichetta'):
            tw = d.textlength(fg['etichetta'], font=F_SM)
            d.rounded_rectangle([450 - tw / 2 - 24, 530, 450 + tw / 2 + 24, 600], 20, fill=GIALLO); d.text((450, 565), fg['etichetta'], font=F_SM, fill=SCURO, anchor='mm')
    elif tipo == 'sorpasso':                 # strada a doppio senso dall'alto: noi nella corsia in basso verso destra (guida a destra)
        var = fg.get('variante', 'sinistra'); autos = var in ('autostrada', 'destra')
        y0, y1 = 110, 490; ym = (y0 + y1) / 2; ys, yg = (y0 + ym) / 2, (ym + y1) / 2          # centro corsia di sinistra / di destra
        d.rounded_rectangle([10, y0, Wf - 10, y1], 26, fill=(62, 65, 70, 245))
        for yb in (y0 + 10, y1 - 16): d.rectangle([10, yb, Wf - 10, yb + 6], fill=(235, 235, 230))
        if var == 'continua': d.rectangle([10, ym - 4, Wf - 10, ym + 4], fill=(240, 240, 235))
        else:
            for x in range(30, Wf - 30, 90): d.rectangle([x, ym - 4, x + 50, ym + 4], fill=(240, 240, 235))
        def curva(tratti, col=GIALLO, w=10):
            """tratti: [(x0, y0), (x1, y1), ...]: tra due punti con y diverse il passaggio e' una S morbida (coseno), cosi' il tratto in corsia resta al centro"""
            C = []
            for (xa, ya), (xb, yb) in zip(tratti[:-1], tratti[1:]):
                for k in range(25):
                    u = k / 25; C.append((xa + (xb - xa) * u, ya + (yb - ya) * (1 - math.cos(math.pi * u)) / 2))
            C.append(tratti[-1]); xb, yb = C[-1]; xa, ya = C[-3]; ang = math.atan2(yb - ya, xb - xa)
            d.line(C[:-2], fill=col, width=w, joint='curve')
            d.polygon([(xb + 8 * math.cos(ang), yb + 8 * math.sin(ang)), (xb - 30 * math.cos(ang) + 20 * math.sin(ang), yb - 30 * math.sin(ang) - 20 * math.cos(ang)),
                       (xb - 30 * math.cos(ang) - 20 * math.sin(ang), yb - 30 * math.sin(ang) + 20 * math.cos(ang))], fill=col)
        def auto_g(col, cx, cy, gira=False, freccia=False):
            ppm, LP.PPM = LP.PPM, 70.0; sp = LP.auto_sprite(col, freccia=freccia); LP.PPM = ppm; sp = sp.resize((int(sp.width * 0.74), int(sp.height * 0.74)), Image.LANCZOS)
            if gira: sp = sp.rotate(180)
            im.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
        if var in ('sinistra', 'continua', 'autostrada'):
            auto_g((238, 238, 232), 560, yg); auto_g(LP.ROSSO, 200, yg)
            curva([(300, yg), (320, yg), (440, ys), (690, ys), (810, yg), (870, yg)])
            if var == 'continua':
                xc, yc = 470, ym; d.line([xc - 50, yc - 50, xc + 50, yc + 50], fill=ROSSO_UI, width=22); d.line([xc - 50, yc + 50, xc + 50, yc - 50], fill=ROSSO_UI, width=22)
            if var == 'autostrada':
                d.text((Wf / 2, y0 - 46), '→ STESSO SENSO DI MARCIA →', font=F_XS, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        elif var == 'destra':                # senso unico a due corsie: chi precede svolta a sinistra (freccia sx), si supera a destra
            auto_g((238, 238, 232), 600, ys, freccia='sx'); auto_g(LP.ROSSO, 200, yg)
            curva([(300, yg), (870, yg)])
            d.text((Wf / 2, y0 - 46), '→ STESSO SENSO DI MARCIA →', font=F_XS, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        elif var == 'frontale':
            auto_g((238, 238, 232), 280, yg); auto_g(LP.ROSSO, 300, ys); auto_g((70, 120, 200), 740, ys, gira=True)
            badge(520, ys, '!', ROSSO_UI, BIANCO)
        elif var == 'rientro':
            auto_g((238, 238, 232), 250, yg); auto_g(LP.ROSSO, 520, ys)
            curva([(630, ys), (660, ys), (800, yg), (870, yg)])
        lab = fg.get('etichetta')
        if lab:
            tw = d.textlength(lab, font=F_SM)
            d.rounded_rectangle([450 - tw / 2 - 24, 528, 450 + tw / 2 + 24, 598], 20, fill=GIALLO); d.text((450, 563), lab, font=F_SM, fill=SCURO, anchor='mm')
    elif tipo == 'meteo':                    # strada d'inverno dall'alto: neve / ghiaccio / nebbia / sgombraneve (auto al centro della corsia)
        var = fg.get('variante', 'neve'); rng = np.random.default_rng(7)
        strada(150, 400)
        if var in ('neve', 'sgombraneve'):
            d.rounded_rectangle([10, 150, Wf - 10, 400], 26, fill=(222, 228, 236, 245))           # asfalto coperto di neve
            for yt in (240, 310): d.rectangle([10, yt - 9, Wf - 10, yt + 9], fill=(150, 156, 166, 255))   # tracce delle ruote
        if var == 'ghiaccio':
            for cx, cy, rx, ry in ((260, 230, 170, 60), (600, 320, 220, 55), (760, 210, 110, 40)):
                d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(170, 215, 245, 150))
                d.line([cx - rx * 0.5, cy - ry * 0.3, cx - rx * 0.1, cy - ry * 0.5], fill=(255, 255, 255, 220), width=5)
        if var == 'sgombraneve':
            auto((240, 140, 20), 720, 275); auto(LP.ROSSO, 190, 275)
            for xx in (690, 750): d.ellipse([xx - 14, 255, xx + 14, 283], fill=(255, 190, 40, 255))
            freccia(318, 592, 470); d.text((455, 530), fg.get('etichetta', 'ALMENO 20 METRI'), font=F_SM, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        elif var == 'nebbia':
            auto((238, 238, 232), 720, 275)
            d.ellipse([588, 262, 604, 288], fill=(255, 40, 40, 255))                                 # luce posteriore per nebbia di chi precede
            auto(LP.ROSSO, 220, 275)
            fasci = Image.new('RGBA', im.size, (0, 0, 0, 0)); gf = ImageDraw.Draw(fasci)
            gf.polygon([(330, 245), (560, 200), (560, 350), (330, 305)], fill=(255, 240, 170, 110)); im.alpha_composite(fasci)
            neb = np.zeros((Hf, Wf, 4), np.uint8); xs = np.linspace(0, 1, Wf)[None, :]
            neb[..., :3] = 205; neb[..., 3] = (np.clip(xs * 1.25 - 0.1, 0, 1) * 200 * np.ones((Hf, 1))).astype(np.uint8)
            mk = Image.new('L', (Wf, Hf), 0); ImageDraw.Draw(mk).rounded_rectangle([10, 150, Wf - 10, 400], 26, fill=255)
            nb = Image.fromarray(neb, 'RGBA'); nb.putalpha(Image.fromarray(np.minimum(np.array(nb.split()[3]), np.array(mk)))); im.alpha_composite(nb)
        else:
            auto(LP.ROSSO, 450 if var == 'ghiaccio' else 330, 275)
        if var == 'neve':
            for _ in range(140):
                x, y, r = rng.uniform(20, Wf - 20), rng.uniform(40, 600), rng.uniform(3, 8); d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 230))
        d = ImageDraw.Draw(im)
        lab = fg.get('etichetta') if var != 'sgombraneve' else None
        if lab:
            tw = d.textlength(lab, font=F_SM)
            d.rounded_rectangle([450 - tw / 2 - 24, 450, 450 + tw / 2 + 24, 520], 20, fill=GIALLO); d.text((450, 485), lab, font=F_SM, fill=SCURO, anchor='mm')
    elif tipo == 'panne':                    # auto in panne dall'alto: quattro frecce, triangolo, giubbotto (guida a destra: la nostra corsia e' quella in basso, verso destra)
        var = fg.get('variante', 'triangolo')
        def auto_p(col, cx, cy, frecce=False, gira=False):
            ppm, LP.PPM = LP.PPM, 70.0; sp = LP.auto_sprite(col, freccia='entrambe' if frecce else False); LP.PPM = ppm
            sp = sp.resize((int(sp.width * 0.70), int(sp.height * 0.70)), Image.LANCZOS)
            if gira: sp = sp.rotate(180)
            im.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
        def triangolo(cx, cy, r=34):            # segnale mobile di pericolo: bordo rosso, centro vuoto (icona, non in scala)
            pts = lambda rr: [(cx, cy - rr), (cx + rr * 0.87, cy + rr * 0.5), (cx - rr * 0.87, cy + rr * 0.5)]
            d.polygon(pts(r + 6), fill=(255, 255, 255, 255)); d.polygon(pts(r), fill=(220, 30, 40, 255)); d.polygon(pts(r * 0.45), fill=(255, 255, 255, 255))
        def persona(cx, cy):                     # persona vista dall'alto con il giubbotto giallo ad alta visibilita'
            d.rounded_rectangle([cx - 36, cy - 24, cx + 36, cy + 24], 16, fill=(214, 255, 40, 255), outline=(40, 40, 40, 255), width=3)
            for xx in (cx - 18, cx + 11): d.rectangle([xx, cy - 24, xx + 7, cy + 24], fill=(205, 205, 205, 255))
            d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=(120, 80, 50, 255))
        def quota(x0, x1, y, testo):
            freccia(x0, x1, y + 22, BIANCO)
            d.text(((x0 + x1) / 2, y - 22), testo, font=F_SM, fill=BIANCO, anchor='mm', stroke_width=5, stroke_fill=(0, 0, 0))
        if var == 'simbolo':                     # comando delle quattro frecce: due triangoli rossi uno dentro l'altro (figura del quiz)
            d.rounded_rectangle([270, 90, 630, 450], 60, fill=(30, 32, 36, 255), outline=(90, 94, 100, 255), width=6)
            for rr, w in ((140, 20), (62, 16)):
                cy = 290; pts = [(450, cy - rr), (450 + rr * 0.87, cy + rr * 0.5), (450 - rr * 0.87, cy + rr * 0.5)]
                d.line(pts + [pts[0]], fill=(235, 40, 45, 255), width=w, joint='curve')
        elif var in ('emergenza', 'autostrada'):  # autostrada a senso unico: 2 corsie + corsia di emergenza in basso
            y0, y1 = 110, 470; ye = 400
            d.rounded_rectangle([10, y0, Wf - 10, y1], 26, fill=(62, 65, 70, 245))
            d.rectangle([10, y0 + 10, Wf - 10, y0 + 16], fill=(235, 235, 230)); d.rectangle([10, ye - 4, Wf - 10, ye + 4], fill=(235, 235, 230))
            for x in range(30, Wf - 30, 90): d.rectangle([x, (y0 + ye) / 2 - 4, x + 50, (y0 + ye) / 2 + 4], fill=(240, 240, 235))
            d.text((Wf / 2, y0 - 46), '→ AUTOSTRADA →', font=F_XS, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
            d.text((Wf - 30, y1 + 30), 'CORSIA DI EMERGENZA ↑', font=F_XS, fill=BIANCO, anchor='rm', stroke_width=4, stroke_fill=(0, 0, 0))
            auto_p(LP.ROSSO, 420, (ye + y1) / 2, frecce=True)
            if var == 'emergenza': triangolo(90, (ye + y1) / 2 - 2, 26); persona(220, (ye + y1) / 2)
            else: auto_p((238, 238, 232), 720, ((y0 + ye) / 2 + ye) / 2)            # chi passa non si ferma: tira dritto nella sua corsia
        else:                                    # strada extraurbana a doppio senso
            y0, y1 = (50, 400) if var == 'fuori' else (110, 490); ym = (y0 + y1) / 2; ys, yg = (y0 + ym) / 2, (ym + y1) / 2
            d.rounded_rectangle([10, y0, Wf - 10, y1], 26, fill=(62, 65, 70, 245))
            for yb in (y0 + 10, y1 - 16): d.rectangle([10, yb, Wf - 10, yb + 6], fill=(235, 235, 230))
            for x in range(30, Wf - 30, 90): d.rectangle([x, ym - 4, x + 50, ym + 4], fill=(240, 240, 235))
            ya = yg + 22                         # auto ferma sul margine destro della sua corsia (dentro la carreggiata)
            if var == 'fuori':                   # auto portata fuori dalla carreggiata, sull'erba a destra
                d.rectangle([10, y1 - 4, Wf - 10, y1 + 80], fill=(96, 140, 70, 255)); d.rectangle([10, y1 - 16, Wf - 10, y1 - 10], fill=(235, 235, 230))
                auto_p(LP.ROSSO, 640, y1 + 46, frecce=True)
            elif var == 'carico':                # carico caduto sulla corsia, triangolo dietro
                d.rounded_rectangle([600, yg - 36, 690, yg + 36], 8, fill=(150, 100, 50, 255), outline=(90, 60, 30, 255), width=5)
                d.line([600, yg - 36, 690, yg + 36], fill=(90, 60, 30, 255), width=4); d.line([600, yg + 36, 690, yg - 36], fill=(90, 60, 30, 255), width=4)
                triangolo(230, yg); quota(268, 590, 60, 'ALMENO 50 m')
            elif var == 'incidente':             # tamponamento: due auto ferme con le quattro frecce
                auto_p((238, 238, 232), 700, ya, frecce=True); auto_p(LP.ROSSO, 455, ya, frecce=True)
                badge(578, ys, '!', ROSSO_UI, BIANCO); triangolo(140, yg)
            else:                                # 'triangolo' / 'visibile' / 'giubbotto': triangolo dietro l'auto, nella sua corsia
                auto_p(LP.ROSSO, 700, ya, frecce=True)
                if var == 'visibile':
                    triangolo(450, yg); auto_p((238, 238, 232), 120, yg); quota(250, 440, 60, '100 m')
                else:
                    triangolo(230, yg); quota(240, 575, 60, 'ALMENO 50 m')
                    if var == 'giubbotto': persona(330, ya + 8)
        lab = fg.get('etichetta')
        if lab:
            tw = d.textlength(lab, font=F_SM); yl = 563
            d.rounded_rectangle([450 - tw / 2 - 24, yl - 35, 450 + tw / 2 + 24, yl + 35], 20, fill=GIALLO); d.text((450, yl), lab, font=F_SM, fill=SCURO, anchor='mm')
    elif tipo == 'arresto':
        d.text((450, 60), fg.get('etichetta', 'SPAZIO DI ARRESTO'), font=F_SM, fill=BIANCO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
        x0, x1 = 40, 860; xm = x0 + (x1 - x0) * 0.34
        d.rounded_rectangle([x0, 200, xm, 300], 18, fill=GIALLO); d.rounded_rectangle([xm + 8, 200, x1, 300], 18, fill=ROSSO_UI)
        d.text(((x0 + xm) / 2, 250), 'REAZIONE', font=F_XS, fill=SCURO, anchor='mm'); d.text(((xm + x1) / 2, 250), 'FRENATA', font=F_XS, fill=BIANCO, anchor='mm')
        d.text(((x0 + xm) / 2, 330), 'vedi il pericolo', font=F_XS, fill=BIANCO, anchor='mt', stroke_width=3, stroke_fill=(0, 0, 0))
        d.text(((xm + x1) / 2, 330), 'premi il freno', font=F_XS, fill=BIANCO, anchor='mt', stroke_width=3, stroke_fill=(0, 0, 0))
        freccia(x0, x1, 430, BIANCO)
        d.text((450, 490), 'REAZIONE + FRENATA = ARRESTO', font=F_SM, fill=GIALLO, anchor='mm', stroke_width=4, stroke_fill=(0, 0, 0))
    return im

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
        if dom[i].get('tipo') == 'spiega':
            t_timer = t_riv = 0.6 + lq + 0.3 + lr; dur = t_riv + 1.0
        else:
            t_timer = 0.6 + lq + 0.3; t_riv = t_timer + T_PENSA; dur = t_riv + 0.3 + lr + 1.2
        blocchi.append(dict(t0=t, dur=dur, t_timer=t_timer, t_riv=t_riv, vq=voci[1 + 2 * i][0], vr=voci[2 + 2 * i][0], spiega=dom[i].get('tipo') == 'spiega')); t += dur
    t_out = t; fine = t + voci[-1][1] + 1.8
    print('durata', round(fine, 1), 's')
    if TEMPI:
        cap = [{'t': 0, 'titolo': QZ.get('capitolo_intro', 'Introduzione')}] + \
              [{'t': round(b['t0'], 1), 'titolo': q['capitolo']} for b, q in zip(blocchi, dom) if q.get('capitolo')]
        json.dump({'durata': round(fine, 1), 'capitoli': cap}, open(TEMPI, 'w'), ensure_ascii=False, indent=1)

    # audio (file temporanei legati all'uscita: due render in parallelo non si pestano i piedi)
    MIX, MIXN = out + '.mix.wav', out + '.mixn.wav'
    a = np.zeros(int(SR * (fine + 1)), np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:max(0, len(a) - i)]; a[i:i + len(s)] += s * vol
    if voci[0][0]: metti(0.4, leggi_wav(voci[0][0]))
    for b in blocchi:
        metti(b['t0'], whoosh(), 0.5)
        if b['vq']: metti(b['t0'] + 0.6, leggi_wav(b['vq']))
        if not b.get('spiega'):
            for s in range(int(T_PENSA)): metti(b['t0'] + b['t_timer'] + s, tono(1800, 0.05, 0.35, 60), 0.8)
            metti(b['t0'] + b['t_riv'], ding(), 0.7)
        if b['vr']: metti(b['t0'] + b['t_riv'] + 0.3, leggi_wav(b['vr']))
    metti(t_out, whoosh(), 0.5)
    if voci[-1][0]: metti(t_out + 0.4, leggi_wav(voci[-1][0]))
    a = np.clip(a, -1, 1)
    with wave.open(MIX, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '44100', MIXN], check=True)

    base = sfondo()
    grande = {(q.get('segnale'), q.get('valore')): SG.con_ombra(SG.segnale(q['segnale'], 470, q.get('valore'))) for q in dom if q.get('segnale')}
    val = {q['segnale']: q.get('valore') for q in dom if q.get('segnale')}
    tipi_p = {(q['confronto'][0], val.get(q['confronto'][0])) for q in dom if q.get('confronto')} | \
             {(q['segnale'], q.get('valore')) for q in dom if q.get('segnale')} | {(e[0], e[1]) for q in dom for e in q.get('extra', [])}
    piccoli = {k: SG.con_ombra(SG.segnale(k[0], 190, k[1]), (6, 8), 6) for k in tipi_p}
    intro_segni = QZ.get('segnali_intro') or [[q['segnale'], q.get('valore')] for q in dom if q.get('segnale')][:3]
    intro_segni = [(a, b) for a, b in intro_segni]
    for k in intro_segni:
        if k not in piccoli: piccoli[k] = SG.con_ombra(SG.segnale(k[0], 190, k[1]), (6, 8), 6)
    XS, YS = 520, 430                                  # centro del cartello
    figure = {json.dumps(q['figura'], sort_keys=True): figura(q['figura']) for q in dom if q.get('figura')}

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', MIXN, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for f in range(int(fine * FPS)):
        tt = f / FPS; frm = base.copy(); d = ImageDraw.Draw(frm, 'RGBA')
        d.rounded_rectangle([W - 300, H - 86, W - 40, H - 34], 26, fill=BLU); d.text((W - 170, H - 60), 'GUIDIAMO', font=F_SM, fill=BIANCO, anchor='mm')
        if tt < T_IN:
            k = ease(tt / 0.5) * (1 - ease((tt - T_IN + 0.5) / 0.5))
            tit = QZ.get('titolo', 'QUIZ CARTELLI'); ft = F_TIT
            while d.textlength(tit, font=ft) > W - 300: ft = font(ft.size - 4, 900)
            bw = max(620, d.textlength(tit, font=ft) / 2 + 70)          # il riquadro si allarga con il titolo
            d.rounded_rectangle([W / 2 - bw, 330, W / 2 + bw, 500], 34, fill=GIALLO + (int(255 * k),))
            d.text((W / 2, 415), tit, font=ft, fill=SCURO + (int(255 * k),), anchor='mm')
            d.text((W / 2, 580), QZ.get('sottotitolo', ''), font=F_Q, fill=(255, 255, 255, int(255 * k)), anchor='mm')
            for j, kk in enumerate(intro_segni):
                sp, pad = piccoli[kk]; x = W / 2 + (j - (len(intro_segni) - 1) / 2) * 260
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
            elif q.get('figura'):   # domanda senza cartello ma con figura (auto dall'alto, schema)
                fi = figure[json.dumps(q['figura'], sort_keys=True)]; frm.alpha_composite(fi, (int(XS - fi.width / 2), int(yy - fi.height / 2)))
            else:   # domanda senza cartello: grande punto di domanda
                ImageDraw.Draw(frm).text((XS, yy), '?', font=font(420, 900), fill=GIALLO, anchor='mm', stroke_width=14, stroke_fill=SCURO)
            d = ImageDraw.Draw(frm, 'RGBA')
            # pannello domanda
            px0 = 960 + (1 - ease((u - 0.2) / 0.5)) * 1000
            d.rounded_rectangle([px0, 90, px0 + 880, 940], 36, fill=(14, 24, 44, 215))
            if q.get('tipo') == 'spiega':
                d.text((px0 + 50, 130), QZ.get('etichetta_spiega', 'LA REGOLA'), font=F_SM, fill=GIALLO)
                fn = F_TIT
                while d.textlength(q['nome'], font=fn) > 780 and fn.size > 50: fn = font(fn.size - 4, 900)
                rr = a_capo(d, q['nome'], fn, 780) if d.textlength(q['nome'], font=fn) > 780 else [q['nome']]
                y = 190
                for r in rr: d.text((px0 + 50, y), r, font=fn, fill=BIANCO); y += int(fn.size * 1.15)
                y += 30; ke = ease((u - 0.8) / 0.5)
                fs = F_Q
                while len(a_capo(d, q['spiega'], fs, 780)) * fs.size * 1.3 > 900 - y and fs.size > 34: fs = font(fs.size - 2, 800)
                for r in a_capo(d, q['spiega'], fs, 780):
                    d.text((px0 + 50, y), r, font=fs, fill=(255, 255, 255, int(255 * ke))); y += int(fs.size * 1.3)
                for j, e in enumerate(q.get('extra', [])):
                    kc = ease((u - 1.5 - j * 0.4) / 0.5)
                    if kc <= 0: continue
                    sp2, pad2 = piccoli[(e[0], e[1])]; x2, y2 = (150, 360, 700)[j], 830
                    tmp = sp2.copy(); tmp.putalpha(Image.fromarray((np.array(sp2.split()[3]) * kc).astype(np.uint8)))
                    frm.alpha_composite(tmp, (int(x2 - sp2.width / 2 + pad2 / 2), int(y2 - sp2.height / 2 + pad2 / 2)))
                    d = ImageDraw.Draw(frm, 'RGBA')
                    d.text((x2, y2 + 115), e[2], font=F_XS, fill=(255, 255, 255, int(255 * kc)), anchor='mt', stroke_width=4, stroke_fill=(0, 0, 0, int(200 * kc)))
                ff.stdin.write(frm.convert('RGB').tobytes()); continue
            nq = sum(1 for x in dom if x.get('tipo') != 'spiega'); iq = sum(1 for x in dom[:i + 1] if x.get('tipo') != 'spiega')
            d.text((px0 + 50, 130), f'DOMANDA {iq}/{nq}', font=F_SM, fill=GIALLO)
            fq = F_Q
            while len(a_capo(d, q['testo'], fq, 780)) * fq.size * 1.26 > 232 and fq.size > 34: fq = font(fq.size - 2, 800)
            y = 200
            for r in a_capo(d, q['testo'], fq, 780): d.text((px0 + 50, y), r, font=fq, fill=BIANCO); y += int(fq.size * 1.26)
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
                yy2 = 765; fs = F_SM
                while len(a_capo(d, q['spiega'], fs, 780)) * fs.size * 1.3 > 160 and fs.size > 28: fs = font(fs.size - 2, 700)
                for r in a_capo(d, q['spiega'], fs, 780): d.text((px0 + 50, yy2), r, font=fs, fill=(255, 255, 255, int(255 * ke))); yy2 += int(fs.size * 1.3)
                # confronto: il segnale gemello sotto il cartello
                if q.get('confronto') and u > b['t_riv'] + 2.0:
                    kc = ease((u - b['t_riv'] - 2.0) / 0.5); tipo, nome = q['confronto']
                    sp2, pad2 = piccoli[(tipo, val.get(tipo))]; x2, y2 = 250, 800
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
    ff.stdin.close(); ff.wait()
    for x in (MIX, MIXN):
        if os.path.exists(x): os.remove(x)
    normalizza(out)
    print('ok', out)

if __name__ == '__main__':
    qj = json.load(open(sys.argv[sys.argv.index('--quiz') + 1])) if '--quiz' in sys.argv else None
    TEMPI = sys.argv[sys.argv.index('--tempi') + 1] if '--tempi' in sys.argv else None
    main(sys.argv[1], '--senza-voce' in sys.argv, qj)
