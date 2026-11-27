"""Guidiamo - il sistema che impara.
Ogni giorno legge l'archivio (i nostri video con le views, le idee virali esterne)
e decide il piano del giorno dopo: argomenti, dettagli del parcheggio a S, stile del
gancio e ordine degli orari. Piu dati ha, piu si fida dei nostri numeri e meno della
ricerca esterna; tiene sempre una quota di esplorazione per scoprire cose nuove.

Uso: python3 impara.py archivio.json piano.json
archivio.json = {"nostri": [riga, ...], "virali": [riga, ...], "soglia": 3}
  riga nostri: {"data","ora","tipo","argomento","dettaglio","gancio","durata","yt_3g","fb_3g","tt_3g"}
  riga virali: {"data","argomento","views","score"}
"""
import json, math, random, statistics, sys
from collections import defaultdict
from datetime import date, timedelta

ORARI = ['05:00', '09:00', '13:00', '17:00', '21:00']
TIPI_FISSI = {'Quiz': 1, 'Parcheggio a S': 1}          # al giorno
N_ARGOMENTI = 3                                          # video su argomenti con dati solidi
DETTAGLI_S = ['posizione di partenza', 'quando girare tutto il volante', "l'errore del marciapiede",
              'spazio stretto', "all'esame", 'vista dall\'alto', 'quando raddrizzare', 'in salita',
              'con le auto vicine', 'gli specchietti giusti']
GANCI = ['domanda', 'errore', 'numero', 'POV', 'sfida']
ESPLORAZIONE = 0.2           # quota minima di prove nuove
GIORNI_VIRALI = 30           # la ricerca esterna conta solo se recente

def punteggio(r, mediana):
    """Rendimento di un nostro video: views a 3 giorni (YT+FB+TT) / mediana del canale."""
    v = sum((r.get(k) or 0) for k in ('yt_3g', 'fb_3g', 'tt_3g'))
    return v / max(mediana, 1)

def beta_campione(successi, prove, a0=1.0, b0=1.0):
    return random.betavariate(a0 + successi, b0 + max(prove - successi, 0))

def stima(gruppi, prior):
    """Thompson sampling: per ogni opzione, prior dalla ricerca esterna + nostri risultati.
    Un 'successo' e' un video che batte la mediana del canale."""
    out = {}
    for k in set(gruppi) | set(prior):
        rs = gruppi.get(k, [])
        succ = sum(1 for s in rs if s >= 1.0)
        a0, b0 = prior.get(k, (1.0, 1.0))
        out[k] = beta_campione(succ, len(rs), a0, b0)
    return out

def piano(arch, oggi=None):
    random.seed()
    oggi = oggi or date.today()
    nostri = [r for r in arch.get('nostri', []) if any(r.get(k) is not None for k in ('yt_3g', 'fb_3g', 'tt_3g'))]
    tot = [sum((r.get(k) or 0) for k in ('yt_3g', 'fb_3g', 'tt_3g')) for r in nostri]
    mediana = statistics.median(tot) if tot else 1
    sc = [(r, punteggio(r, mediana)) for r in nostri]

    # 1) argomenti: prior dalla ricerca esterna (solo quelli che passano la soglia)
    soglia = arch.get('soglia', 3)
    recenti = [v for v in arch.get('virali', []) if (oggi - date.fromisoformat(v['data'])).days <= GIORNI_VIRALI]
    conta = defaultdict(int)
    for v in recenti: conta[v['argomento']] += 1
    validi = {a: n for a, n in conta.items() if n >= soglia and a not in TIPI_FISSI}
    # il peso della ricerca esterna cala man mano che abbiamo dati nostri (max 20 video equivalenti)
    peso_ext = max(2.0, 10.0 - len(nostri) / 10)
    prior_arg = {a: (1 + peso_ext * min(n, 10) / 10, 1 + peso_ext * (1 - min(n, 10) / 10)) for a, n in validi.items()}
    per_arg = defaultdict(list)
    for r, s in sc:
        if r['tipo'] == 'Argomento': per_arg[r['argomento']].append(s)
    for a in list(per_arg):            # un argomento nostro che va bene resta anche se la ricerca lo perde
        if a not in prior_arg and statistics.mean(per_arg[a]) >= 1.2: prior_arg[a] = (1, 1)
    # ogni posto viene estratto a parte: l'argomento migliore puo uscire 2 volte, quello debole sparisce
    scelti = []
    for i in range(N_ARGOMENTI):
        st = stima(per_arg, prior_arg)
        pool = [a for a in sorted(st, key=st.get, reverse=True) if scelti.count(a) < 2]
        if not pool: break
        if random.random() < ESPLORAZIONE and len(pool) > 1:
            scelti.append(random.choice(pool[1:]))      # prova un argomento meno sicuro
        else:
            scelti.append(pool[0])

    # 2) dettaglio del parcheggio a S: prima tutti quelli mai fatti, poi i migliori
    fatti_s = defaultdict(list)
    for r, s in sc:
        if r['tipo'] == 'Parcheggio a S': fatti_s[r.get('dettaglio')].append(s)
    usati = {r.get('dettaglio') for r in arch.get('nostri', []) if r['tipo'] == 'Parcheggio a S'}
    nuovi = [d for d in DETTAGLI_S if d not in usati]
    if nuovi and (random.random() < 0.6 or not fatti_s):
        dettaglio_s = nuovi[0]
    else:
        st_s = stima(fatti_s, {})
        dettaglio_s = max(st_s, key=st_s.get) if st_s else DETTAGLI_S[0]

    # 3) stile del gancio per ogni video
    per_gancio = defaultdict(list)
    for r, s in sc: per_gancio[r.get('gancio')].append(s)
    def gancio():
        st_g = stima(per_gancio, {g: (1, 1) for g in GANCI})
        return random.choice(GANCI) if random.random() < ESPLORAZIONE else max(st_g, key=st_g.get)

    # 4) orari: dopo 14 giorni di dati, il tipo che rende di piu va nell'orario che rende di piu
    per_ora = defaultdict(list)
    for r, s in sc: per_ora[r.get('ora')].append(s)
    ore_ok = len({r['data'] for r, _ in sc}) >= 14
    video = [{'tipo': 'Argomento', 'argomento': a} for a in scelti]
    video.insert(1, {'tipo': 'Parcheggio a S', 'argomento': 'Parcheggio a S', 'dettaglio': dettaglio_s})
    video.insert(3, {'tipo': 'Quiz', 'argomento': 'Quiz'})
    orari = list(ORARI)
    if ore_ok:
        resa_ora = {o: statistics.mean(per_ora[o]) for o in ORARI if per_ora[o]}
        orari = sorted(ORARI, key=lambda o: resa_ora.get(o, 1.0), reverse=True)
        per_a = defaultdict(list)
        for r, s in sc: per_a[r['argomento']].append(s)
        video.sort(key=lambda v: statistics.mean(per_a[v['argomento']]) if per_a[v['argomento']] else 1.0, reverse=True)
    for v, o in zip(video, orari):
        v['ora'] = o; v['gancio'] = gancio()
    video.sort(key=lambda v: v['ora'])

    # 5) cosa ha imparato, in italiano semplice
    lezioni = []
    def media(lst): return round(statistics.mean(lst), 2) if lst else None
    for nome, gr in (('argomento', per_arg), ('gancio', per_gancio), ('orario', per_ora)):
        rank = sorted(((k, media(v), len(v)) for k, v in gr.items() if len(v) >= 3), key=lambda x: -x[1])
        if len(rank) >= 2:
            lezioni.append(f"Miglior {nome}: {rank[0][0]} ({rank[0][1]}x la mediana su {rank[0][2]} video); "
                           f"peggiore: {rank[-1][0]} ({rank[-1][1]}x)")
    if not lezioni:
        lezioni.append(f'Pochi dati nostri ({len(nostri)} video misurati): per ora decide soprattutto la ricerca esterna.')
    return {'giorno': str(oggi + timedelta(days=1)), 'video': video, 'mediana_canale_3g': mediana,
            'video_misurati': len(nostri), 'peso_ricerca_esterna': round(peso_ext, 1), 'lezioni': lezioni}

if __name__ == '__main__':
    arch = json.load(open(sys.argv[1]))
    p = piano(arch)
    json.dump(p, open(sys.argv[2], 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(p, indent=1, ensure_ascii=False))
