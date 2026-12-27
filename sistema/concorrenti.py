"""Ricerca quotidiana dei concorrenti di Guidiamo (patente / guida).

1) canali seguiti (ricerca_concorrenti.json + liste di ricerca_yt.py e idee_lunghi.py)
2) canali nuovi trovati con ytsearch (IT + EN), tenuti solo se della nicchia
3) ultimi 30 video/Shorts di ogni canale, mediana degli ultimi 20, outlier = views/mediana
4) per gli outlier: data, commenti, durata, descrizione (metadati completi)

Uso: python3 concorrenti.py --out /percorso/risultati.json [--giorni 30]
Solo lettura: yt-dlp, nessun credito a pagamento.
"""
import argparse, json, re, statistics, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUI = Path(__file__).parent
QUERY_IT = ['quiz patente', 'quiz patente b 2026', 'patente B 2026', 'esame di guida', 'parcheggio a S',
            'rotatoria precedenza', 'codice della strada multe', 'scuola guida', 'esame teoria patente',
            'incrocio precedenza patente', 'segnali stradali patente', 'neopatentati consigli']
QUERY_EN = ['driving test tips', 'parallel parking', 'roundabout rules', 'driving quiz', 'driving theory test 2026']
NICCHIA = re.compile(r'patent|quiz|guid|esame|parchegg|rotator|incroc|preceden|segnal|codice della strada|multa|autoscuol|'
                     r'scuola guida|driv|parking|roundabout|traffic|road sign|highway code|permit|dmv|learner|conduite|'
                     r'permis|code de la route|auto|car\b', re.I)
FUORI = re.compile(r'gta|minecraft|roblox|forza|euro truck|simulator|beamng|f1\b|formula 1|rally|drift', re.I)
TEMA = re.compile(r'patent|guid|strad|auto\b|macchin|parchegg|rotator|rotond|incroc|preceden|segnal|cartell|multa|multe|sorpass|corsia|semafor|pedon|freno|frena|frizion|spi[ae]\b|benzina|gomm|pneumat|retromarcia|volante|specchiett|fari\b|sosta|autostrad|limit|velocit|esame|quiz|autovelox|tutor\b|cintur|assicuraz|bollo|revisione|scooter|monopattin|bicicl|ciclist|driv|park|road|\bcar\b|lane|junction|roundabout|mph|permis|conduite|rond-point|examen|inspecteur|feu\b|voiture|code de la route', re.I)
ESCLUSI = set()   # handle tolti dalla lista (canali deboli o fuori nicchia), da ricerca_concorrenti.json
LANG = ['--extractor-args', 'youtube:lang=it', '--extractor-args', 'youtubetab:approximate_date']


def ytdlp_json(args, timeout=150):
    try:
        out = subprocess.run(['yt-dlp', '-j', '--no-warnings', *LANG, *args], capture_output=True, text=True,
                             timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return []
    righe = []
    for l in out.splitlines():
        try:
            righe.append(json.loads(l))
        except json.JSONDecodeError:
            pass
    return righe


def lista_flat(url, n=30):
    return ytdlp_json(['--flat-playlist', '-I', f'1:{n}', url])


def date_approssimate(url, n=30):
    """Con lang=it yt-dlp non sa leggere "3 giorni fa" e la data resta vuota (scoperto l'11/12):
    seconda lettura in inglese solo per le date, id -> timestamp."""
    try:
        out = subprocess.run(['yt-dlp', '-j', '--no-warnings', '--flat-playlist', '--extractor-args',
                              'youtubetab:approximate_date', '-I', f'1:{n}', url],
                             capture_output=True, text=True, timeout=150).stdout
    except subprocess.TimeoutExpired:
        return {}
    d = {}
    for l in out.splitlines():
        try:
            r = json.loads(l)
        except json.JSONDecodeError:
            continue
        if r.get('timestamp'):
            d[r['id']] = r['timestamp']
    return d


def date_rss(channel_id):
    """Date di pubblicazione degli ultimi 15 upload (anche Shorts) dal feed RSS del canale."""
    import urllib.request, xml.etree.ElementTree as ET
    if not channel_id:
        return {}
    try:
        x = urllib.request.urlopen(f'https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}', timeout=30).read()
    except Exception:
        return {}
    ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
    ns['m'] = 'http://search.yahoo.com/mrss/'
    out = {}
    for e in ET.fromstring(x).findall('a:entry', ns):
        vid = e.find('yt:videoId', ns).text
        out[vid] = datetime.fromisoformat(e.find('a:published', ns).text).timestamp()
        st = e.find('m:group/m:community/m:statistics', ns)
        if st is not None and st.get('views'):
            VIEWS_RSS[vid] = int(st.get('views'))
    return out


VIEWS_RSS = {}   # dic 2026: la scheda Shorts di yt-dlp non dà più le views, il feed RSS sì (ultimi 15 upload)


def canali_seguiti():
    d = json.load(open(QUI / 'ricerca_concorrenti.json'))
    seg, esclusi = {}, {e.lower() for e in d.get('esclusi', [])}
    ESCLUSI.update(esclusi)
    for c in d.get('canali_seguiti', []):
        seg[c['link'].rstrip('/')] = c
    txt = (QUI / 'ricerca_yt.py').read_text() + (QUI / 'idee_lunghi.py').read_text()
    for h in sorted(set(re.findall(r"'(@[\w.\-]+)'", txt))):
        link = f'https://www.youtube.com/{h}'
        if h.lower() in esclusi or any(k.lower() == link.lower() for k in seg):
            continue
        seg[link] = {'piattaforma': 'youtube', 'link': link, 'handle': h}
    return seg


def scopri(seg):
    """ytsearch40 per query: canali YouTube nuovi con almeno 2 video in nicchia o uno >= 20k views."""
    trovati = {}
    def cerca(q):
        return [(q, r) for r in ytdlp_json(['--flat-playlist', f'ytsearch40:{q}'])]
    with ThreadPoolExecutor(6) as ex:
        for res in ex.map(cerca, QUERY_IT + QUERY_EN):
            for q, r in res:
                h = r.get('uploader_id') or ''
                if not h.startswith('@'):
                    continue
                link = f'https://www.youtube.com/{h}'
                t = r.get('title') or ''
                if link.lower() in {k.lower() for k in seg} or h.lower() in ESCLUSI or FUORI.search(t) or not NICCHIA.search(t):
                    continue
                c = trovati.setdefault(link, {'piattaforma': 'youtube', 'link': link, 'handle': h,
                                              'nome': r.get('channel'), 'lingua': 'it' if q in QUERY_IT else 'en',
                                              'hit': 0, 'max_views': 0, 'query': set()})
                c['hit'] += 1; c['query'].add(q)
                c['max_views'] = max(c['max_views'], r.get('view_count') or 0)
    out = [c for c in trovati.values() if c['hit'] >= 2 or c['max_views'] >= 20000]
    for c in out:
        c['query'] = sorted(c['query'])
    return sorted(out, key=lambda c: (-c['hit'], -c['max_views']))[:25]


def analizza(c):
    """Ultimi 30 per scheda, mediana degli ultimi 20, candidati outlier."""
    if c['piattaforma'] == 'instagram':   # yt-dlp non legge i profili: si guardano con vidIQ
        return {'canale': c, 'schede': {}, 'video': []}
    tabs = [('tiktok', c['link'])] if c['piattaforma'] == 'tiktok' else \
        [('lunghi', c['link'] + '/videos'), ('shorts', c['link'] + '/shorts')]
    ris = {'canale': c, 'schede': {}, 'video': []}
    rss = None
    for tipo, url in tabs:
        tutti = lista_flat(url)
        if tipo == 'shorts' and tutti and all(v.get('view_count') is None for v in tutti):
            if rss is None:
                rss = date_rss(next((v.get('playlist_channel_id') or v.get('channel_id') for v in tutti
                                     if v.get('playlist_channel_id') or v.get('channel_id')), None))
            for v in tutti:
                v['view_count'] = VIEWS_RSS.get(v.get('id'))
        vv = [v for v in tutti if v.get('view_count') is not None]
        if not vv:
            continue
        if tipo == 'lunghi':
            date = date_approssimate(url)
            for v in vv:
                v['timestamp'] = v.get('timestamp') or date.get(v.get('id'))
        if tipo == 'shorts':
            if rss is None:
                rss = date_rss(next((v.get('playlist_channel_id') or v.get('channel_id') for v in tutti
                                     if v.get('playlist_channel_id') or v.get('channel_id')), None))
            for v in vv:
                v['timestamp'] = v.get('timestamp') or rss.get(v.get('id'))
        med = statistics.median([v['view_count'] for v in vv[:20]])
        ris['schede'][tipo] = {'n': len(vv), 'mediana': med}
        for v in vv:
            link = v.get('webpage_url') or v.get('url')
            if tipo != 'tiktok' and 'watch' in (link or '') and tipo == 'shorts':
                link = link.replace('watch?v=', 'shorts/')
            ris['video'].append({'tipo': tipo, 'titolo': v.get('title') or (v.get('description') or '')[:100],
                                 'link': link, 'views': v['view_count'], 'mediana': med,
                                 'punteggio': round(v['view_count'] / med, 2) if med else 0,
                                 'durata': v.get('duration'), 'commenti': v.get('comment_count'),
                                 'timestamp': v.get('timestamp'), 'descrizione': (v.get('description') or '')[:600]})
    return ris


def dettagli(v):
    if v.get('timestamp'):
        return v   # YouTube blocca i metadati completi ("not a bot"): bastano data da flat/RSS
    r = ytdlp_json(['--skip-download', v['link']], timeout=90)
    if r:
        r = r[0]
        v['timestamp'] = r.get('timestamp') or (r.get('upload_date') and
                                                datetime.strptime(r['upload_date'], '%Y%m%d').replace(tzinfo=timezone.utc).timestamp())
        v['commenti'] = r.get('comment_count'); v['like'] = r.get('like_count')
        v['durata'] = r.get('duration') or v.get('durata'); v['titolo'] = r.get('title') or v['titolo']
        v['descrizione'] = (r.get('description') or '')[:600]; v['iscritti'] = r.get('channel_follower_count')
        v['miniatura'] = r.get('thumbnail')
    return v


def rete_ok():
    """YouTube e TikTok raggiungibili? Se il proxy li blocca, yt-dlp restituisce liste vuote e il giro
    sembrerebbe '0 outlier': meglio fermarsi e dirlo (9/12: rete dell'ambiente senza YouTube/TikTok)."""
    import urllib.request
    esito = {}
    for host in ('https://www.youtube.com', 'https://www.tiktok.com'):
        try:
            urllib.request.urlopen(host, timeout=20)
            esito[host] = True
        except Exception as e:
            esito[host] = 'HTTP' in type(e).__name__   # una risposta HTTP (anche 4xx) vuol dire che il sito si raggiunge
    return esito


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--giorni', type=int, default=30)
    ap.add_argument('--no-scoperta', action='store_true')
    a = ap.parse_args()
    rete = rete_ok()
    if not any(rete.values()):
        print(f'ERRORE RETE: YouTube e TikTok non raggiungibili da questo ambiente {rete}. Nessun risultato scritto.')
        raise SystemExit(2)
    seg = canali_seguiti()
    nuovi = [] if a.no_scoperta else scopri(seg)
    print(f'{len(seg)} canali seguiti, {len(nuovi)} candidati nuovi')
    with ThreadPoolExecutor(8) as ex:
        analisi = list(ex.map(analizza, list(seg.values()) + nuovi))
    limite = (datetime.now(timezone.utc) - timedelta(days=a.giorni)).timestamp()
    cand = []
    for an in analisi:
        for v in an['video']:
            soglia = 10000 if v['tipo'] == 'lunghi' else 20000
            if v['punteggio'] >= 2.5 and v['views'] >= soglia and TEMA.search(v['titolo'] + ' ' + v.get('descrizione', '')):
                v['canale'] = an['canale'].get('handle') or an['canale']['link']
                v['piattaforma'] = an['canale']['piattaforma']
                cand.append(v)
    with ThreadPoolExecutor(8) as ex:
        cand = list(ex.map(dettagli, cand))
    outlier = sorted([v for v in cand if (v.get('timestamp') or 0) >= limite], key=lambda v: -v['punteggio'])
    for v in outlier:
        v['data'] = datetime.fromtimestamp(v['timestamp'], timezone.utc).strftime('%Y-%m-%d')
    riass = [{'link': an['canale']['link'], 'piattaforma': an['canale']['piattaforma'],
              'nuovo': an['canale'] in nuovi, 'schede': an['schede'],
              'scoperta': {k: an['canale'].get(k) for k in ('hit', 'max_views', 'query', 'nome', 'lingua')}
              if an['canale'] in nuovi else None,
              'titoli_recenti': [v['titolo'] for v in an['video'][:8]]} for an in analisi]
    # i lunghi YouTube restano spesso sotto 2,5x: i migliori del mese servono comunque ai giri dei lunghi
    lunghi_top = []
    for an in analisi:
        for v in an['video']:
            if v['tipo'] == 'lunghi' and (v.get('timestamp') or 0) >= limite and v['punteggio'] >= 1.5 \
                    and v['views'] >= 5000 and TEMA.search(v['titolo']):
                lunghi_top.append(dict(v, canale=an['canale'].get('handle'), piattaforma='youtube',
                                       data=datetime.fromtimestamp(v['timestamp'], timezone.utc).strftime('%Y-%m-%d')))
    lunghi_top.sort(key=lambda v: -v['punteggio'])
    # stesso discorso per gli Shorts YouTube (views dal feed RSS, solo ultimi 15 upload): i migliori sopra 1,5x
    shorts_top = []
    for an in analisi:
        for v in an['video']:
            if v['tipo'] == 'shorts' and (v.get('timestamp') or 0) >= limite and v['punteggio'] >= 1.5 \
                    and v['views'] >= 5000 and TEMA.search(v['titolo'] + ' ' + v.get('descrizione', '')):
                shorts_top.append(dict(v, canale=an['canale'].get('handle'), piattaforma='youtube',
                                       data=datetime.fromtimestamp(v['timestamp'], timezone.utc).strftime('%Y-%m-%d')))
    shorts_top.sort(key=lambda v: -v['punteggio'])
    json.dump({'data': time.strftime('%Y-%m-%d'), 'canali': riass, 'outlier': outlier,
               'lunghi_top': lunghi_top[:20], 'shorts_top': shorts_top[:20]}, open(a.out, 'w'),
              indent=1, ensure_ascii=False)
    print(f'{len(outlier)} outlier negli ultimi {a.giorni} giorni (candidati {len(cand)})')


if __name__ == '__main__':
    main()
