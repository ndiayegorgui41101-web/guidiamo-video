"""Guidiamo - ricerca Shorts virali su YouTube (gratis, yt-dlp).
Uso: python3 ricerca_yt.py --canali canali.txt --out yt_virali.json
Cerca negli hashtag (IT + EN) e nei canali seguiti, calcola quante volte ogni Short
supera la mediana del suo canale e assegna un formato (quiz, manovra, consiglio...).
"""
import argparse, json, re, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HASHTAG = ['patente', 'patenteb', 'quizpatente', 'esamepatente', 'scuolaguida', 'autoscuola',
           'parcheggio', 'rotatoria', 'guidasicura', 'codicedellastrada',
           'drivingtips', 'drivingtest', 'drivingquiz', 'learningtodrive', 'parallelparking',
           'roundabout', 'drivinglessons', 'drivingschool']
CANALI = ['@GuidaeVai_QuizPatente', '@ConquerDriving', '@smartdrivetest', '@GuidareOggi-AndreaBrusadin']

FORMATI = [
    ('Quiz', r'quiz|domand|sai rispondere|indovin|vero o falso|which one|guess|do you know|answer|lo sapevi'),
    ('Parcheggio', r'parche|parking|park\b|pettine|parallel'),
    ('Rotatoria', r'rotator|rotond|roundabout'),
    ('Precedenza / segnali', r'preceden|segnal|stop\b|semafor|sign|right of way|priority|traffic light'),
    ('Errore comune', r'errore|sbagli|mistake|wrong|never|mai |non fare|don.t'),
    ('Comandi base', r'volante|frizion|cambio|freno|frena|pedal|clutch|brake|steer|gear|marcia'),
    ('Consiglio / trucco', r'trucc|consigl|tip\b|tips|trick|how to|come si|come fare|skill'),
    ('Esame pratico', r'esame|exam|test di guida|driving test|bocciat|fail'),
    ('Autostrada / corsie', r'autostrad|corsia|sorpass|lane|highway|motorway|overtak|merge'),
]

def ytdlp(url, n):
    try:
        out = subprocess.run(['yt-dlp', '--flat-playlist', '-j', '--playlist-end', str(n), url],
                             capture_output=True, text=True, timeout=180).stdout
    except subprocess.TimeoutExpired:
        return []
    rows = []
    for line in out.splitlines():
        try: rows.append(json.loads(line))
        except json.JSONDecodeError: pass
    return rows

def formato(titolo):
    t = (titolo or '').lower()
    for nome, rx in FORMATI:
        if re.search(rx, t): return nome
    return 'Altro'

def da_canale(handle, n=40):
    vids = [v for v in ytdlp(f'https://www.youtube.com/{handle}/shorts', n) if v.get('view_count')]
    if len(vids) < 5: return []
    med = statistics.median(v['view_count'] for v in vids)
    return [{'fonte': 'canale', 'canale': handle, 'titolo': v.get('title'), 'views': v['view_count'],
             'mediana': int(med), 'score': round(v['view_count'] / max(med, 1), 1),
             'link': f"https://www.youtube.com/shorts/{v['id']}", 'formato': formato(v.get('title'))} for v in vids]

def da_hashtag(tag, n=50):
    vids = [v for v in ytdlp(f'https://www.youtube.com/hashtag/{tag}/shorts', n) if v.get('view_count')]
    return [{'fonte': '#' + tag, 'canale': None, 'titolo': v.get('title'), 'views': v['view_count'],
             'mediana': None, 'score': None, 'link': f"https://www.youtube.com/shorts/{v['id']}",
             'formato': formato(v.get('title'))} for v in vids]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--canali'); ap.add_argument('--out', default='yt_virali.json')
    ap.add_argument('--min-score', type=float, default=2.5); ap.add_argument('--min-views', type=int, default=100000)
    a = ap.parse_args()
    canali = CANALI
    if a.canali:
        canali = [l.strip() for l in open(a.canali) if l.strip().startswith('@')] or CANALI
    with ThreadPoolExecutor(6) as ex:
        c_rows = [r for res in ex.map(da_canale, canali) for r in res]
        h_rows = [r for res in ex.map(da_hashtag, HASHTAG) for r in res]
    outlier = [r for r in c_rows if r['score'] >= a.min_score and r['views'] >= 20000]
    grandi = [r for r in h_rows if r['views'] >= a.min_views]
    visti, risultati = set(), []
    for r in sorted(outlier, key=lambda r: -r['score']) + sorted(grandi, key=lambda r: -r['views']):
        if r['link'] in visti: continue
        visti.add(r['link']); risultati.append(r)
    per_formato = {}
    for r in risultati:
        f = per_formato.setdefault(r['formato'], {'video': 0, 'views_tot': 0})
        f['video'] += 1; f['views_tot'] += r['views']
    json.dump({'risultati': risultati, 'per_formato': per_formato}, open(a.out, 'w'), indent=1, ensure_ascii=False)
    print(f'{len(c_rows)} video dai canali, {len(h_rows)} dagli hashtag -> {len(risultati)} virali')
    for nome, f in sorted(per_formato.items(), key=lambda x: -x[1]['views_tot']):
        print(f"  {nome}: {f['video']} video, {f['views_tot']:,} views")

if __name__ == '__main__':
    sys.exit(main())
