"""Guidiamo - cercatore di idee per i VIDEO LUNGHI (gratis, yt-dlp).
Uso: python3 idee_lunghi.py --out idee.json [--archivio archivio_lunghi.json]
1) per ogni canale della nicchia (IT + estero) prende gli ultimi video lunghi e calcola quante volte battono la mediana del canale;
2) cerca su YouTube i video lunghi piu' visti dell'ultimo mese/anno per parole chiave IT;
3) classifica il formato, segna se e' animabile da Guidiamo e scarta le idee gia' usate (archivio)."""
import argparse, json, re, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

CANALI_IT = ['@GuidareOggi-AndreaBrusadin', '@AutoscuolaMantica', '@AutoscuolaMARINOBorotto', '@MarioRacconta', '@AutoscuolaJolanda',
             '@GuidaeVai_QuizPatente', '@portalepatente', '@ilredellepatenti', '@lorenzo.balboni-driving.school', '@autoscuolautoclub',
             '@Aspirantiallaguida', '@AngeloGreco', '@TolfidoGiosi', '@gianfalco4990']
CANALI_EST = ['@ZedDrivingSchool', '@ParkingTutorial', '@dmvpermitpracticetest', '@roadsignsfordrivingtest', '@ConquerDriving',
              '@worlddriving', '@ConduiteFacile', '@smartdrivetest', '@DrivingTV1111', '@LamarsDrivingInstructor', '@TorontoDrivers']
RICERCHE_IT = ['quiz patente b 2026', 'esame teoria patente', 'esame di guida patente b', 'parcheggio a s', 'parcheggio in retromarcia',
               'rotatoria come si percorre', 'precedenza incroci patente', 'segnali stradali patente', 'nuovo codice della strada',
               'errori esame di guida', 'neopatentati', 'multe codice della strada', 'spie auto cruscotto', 'autostrada come guidare']
# sp: ordina per visualizzazioni + caricati nell'ultimo mese / anno, solo video, durata 4-20 min
SP = {'mese': 'CAMSBggEEAEYAw%3D%3D', 'anno': 'CAMSBggFEAEYAw%3D%3D'}

FORMATI = [
    ('Quiz / simulazione esame', r'quiz|scheda|simulazion|domand|vero o falso|test|esame (di )?teoria|written test|permit'),
    ('Segnali stradali', r'segnal|cartell|sign'),
    ('Manovre / parcheggio', r'parchegg|retromarcia|manovr|park|inversione|partenza in salita|frizion'),
    ('Rotatorie e incroci', r'rotatori|rotond|incroc|precedenz|roundabout|right of way|intersection'),
    ('Esame pratico', r'esame (di |della )?guida|fase 1|esaminatore|driving test|road test'),
    ('Codice della strada / multe', r'codice della strada|multa|sanzion|punti|legge|alcol|telefono'),
    ('Errori e consigli', r'error|sbagli|consigl|trucc|mistake|tips|non fare|evitare'),
    ('Auto e cruscotto', r'spi[ae]|cruscott|luci|fari|freni|olio|pneumatic|gomme|dashboard'),
]
ANIMABILE = {'Quiz / simulazione esame', 'Segnali stradali', 'Manovre / parcheggio', 'Rotatorie e incroci', 'Errori e consigli',
             'Codice della strada / multe', 'Esame pratico', 'Auto e cruscotto'}
GUIDA = r'guid|patent|auto|strad|traffic|segnal|cartell|parchegg|rotatori|rotond|incroc|precedenz|multa|esame|quiz|neopatentat|autostrad|semafor|sorpass|cruscott|spi[ae]|drive|driving|park|road|dmv|permit|sign|lane|corsia|freni|retromarcia|manovr'
ESCLUDI = r'vlog|reaction|minecraft|gta|gameplay|simulator|android|moto gp|f1|prank|camion|truck|tractor|trattore|punjabi|urdu|wolof'

def ytdlp(url, n, timeout=150):
    try:
        out = subprocess.run(['yt-dlp', '--flat-playlist', '-j', '--extractor-args', 'youtube:lang=it', '--playlist-end', str(n), url], capture_output=True, text=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return []
    rows = []
    for line in out.splitlines():
        try: rows.append(json.loads(line))
        except json.JSONDecodeError: pass
    return rows

def formato(t):
    for nome, rx in FORMATI:
        if re.search(rx, t, re.I): return nome
    return 'Altro'

def canale(handle, lingua, n=40):
    vids = [v for v in ytdlp(f'https://www.youtube.com/{handle}/videos', n) if v.get('view_count') and (v.get('duration') or 0) >= 240]
    if len(vids) < 5: return []
    med = statistics.median(v['view_count'] for v in vids)
    out = []
    for pos, v in enumerate(vids):
        t = (v.get('title') or '').strip()
        if re.search(ESCLUDI, t, re.I) or not re.search(GUIDA, t, re.I) or not re.search(r'[a-zA-Zàèéìòù]{3}', t) or re.search(r'[\u0400-\u04FF]|Lekcje|Parkowania', t): continue
        score = v['view_count'] / max(med, 1)
        recenza = 1.0 if pos < 10 else 0.8 if pos < 20 else 0.6   # i primi della lista sono i piu' recenti
        out.append({'fonte': 'canale', 'lingua': lingua, 'canale': handle, 'titolo': t[:120], 'views': v['view_count'],
                    'mediana': int(med), 'score': round(score, 1), 'punteggio': round(score * recenza, 2),
                    'durata_min': round((v.get('duration') or 0) / 60, 1), 'link': f"https://www.youtube.com/watch?v={v.get('id')}",
                    'formato': formato(t)})
    return out

def ricerca(q, periodo):
    url = f'https://www.youtube.com/results?search_query={q.replace(" ", "+")}&sp={SP[periodo]}'
    out = []
    for v in ytdlp(url, 15):
        t = (v.get('title') or '').strip()
        if not v.get('view_count') or re.search(ESCLUDI, t, re.I) or not re.search(GUIDA, t, re.I): continue
        out.append({'fonte': f'ricerca {periodo}', 'lingua': 'IT', 'canale': v.get('channel') or v.get('uploader') or '', 'query': q,
                    'titolo': t[:120], 'views': v['view_count'], 'durata_min': round((v.get('duration') or 0) / 60, 1),
                    'link': f"https://www.youtube.com/watch?v={v.get('id')}", 'formato': formato(t)})
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default='idee.json'); ap.add_argument('--archivio')
    ap.add_argument('--min-score', type=float, default=2.0); a = ap.parse_args()
    usati, pesi = set(), {}
    if a.archivio:
        try:
            arch = json.load(open(a.archivio)); usati = {x['link'] for x in arch.get('idee_usate', [])}
            pesi = arch.get('cosa_funziona', {}).get('pesi_formati', {})     # imparati dai NOSTRI video
        except FileNotFoundError: pass
    jobs = [(h, 'IT') for h in CANALI_IT] + [(h, 'EST') for h in CANALI_EST]
    with ThreadPoolExecutor(6) as ex:
        dai_canali = [r for res in ex.map(lambda j: canale(*j), jobs) for r in res]
    with ThreadPoolExecutor(4) as ex:
        dalle_ricerche = [r for res in ex.map(lambda qp: ricerca(*qp), [(q, p) for q in RICERCHE_IT for p in ('mese', 'anno')]) for r in res]
    outlier = sorted((r for r in dai_canali if r['score'] >= a.min_score and r['views'] >= 20000 and r['link'] not in usati),
                     key=lambda r: r['punteggio'], reverse=True)
    visti, top_ricerche = set(), []
    for r in sorted(dalle_ricerche, key=lambda r: r['views'], reverse=True):
        if r['link'] in visti or r['link'] in usati: continue
        visti.add(r['link']); top_ricerche.append(r)
    for r in outlier + top_ricerche:
        r['animabile'] = r['formato'] in ANIMABILE
        r['peso_nostro_canale'] = pesi.get(r['formato'], 1.0)
        if 'punteggio' in r: r['punteggio'] = round(r['punteggio'] * r['peso_nostro_canale'], 2)
    outlier.sort(key=lambda r: r['punteggio'], reverse=True)
    # riepilogo per formato: quanto rende ogni formato (mediana dello score degli outlier e views delle ricerche)
    per_formato = {}
    for r in outlier:
        per_formato.setdefault(r['formato'], {'outlier': 0, 'score': [], 'views_ricerca': []})
        per_formato[r['formato']]['outlier'] += 1; per_formato[r['formato']]['score'].append(r['score'])
    for r in top_ricerche[:80]:
        per_formato.setdefault(r['formato'], {'outlier': 0, 'score': [], 'views_ricerca': []})['views_ricerca'].append(r['views'])
    riepilogo = {k: {'outlier': v['outlier'], 'score_mediano': round(statistics.median(v['score']), 1) if v['score'] else 0,
                     'views_mediane_ricerca': int(statistics.median(v['views_ricerca'])) if v['views_ricerca'] else 0}
                 for k, v in per_formato.items()}
    json.dump({'data': time.strftime('%Y-%m-%d'), 'riepilogo_formati': riepilogo, 'outlier_canali': outlier[:60],
               'top_ricerche': top_ricerche[:60]}, open(a.out, 'w'), indent=1, ensure_ascii=False)
    print(f'{len(dai_canali)} video dai canali, {len(outlier)} outlier, {len(top_ricerche)} dalle ricerche -> {a.out}')

if __name__ == '__main__':
    sys.exit(main())
