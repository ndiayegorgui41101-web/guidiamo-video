"""Video piu' visti di sempre su un tema (ricerca YouTube ordinata per views).

Serve quando i canali seguiti danno pochi outlier nuovi: i temi evergreen che ricorrono in piu' canali
diventano formule e idee (vedi ricerca_concorrenti.json). Solo lettura, nessun credito a pagamento.

Uso: python3 evergreen.py "tutor autostrada" "svolta a sinistra incrocio" [--n 10] [--min 20000]
"""
import argparse, json, subprocess, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PER_VIEWS = '&sp=CAM%253D'   # filtro YouTube "ordina per numero di visualizzazioni"


def cerca(tema, n):
    url = 'https://www.youtube.com/results?search_query=' + urllib.parse.quote_plus(tema) + PER_VIEWS
    try:
        out = subprocess.run(['yt-dlp', '-j', '--flat-playlist', '--no-warnings', '-I', f'1:{n}', url],
                             capture_output=True, text=True, timeout=100).stdout
    except subprocess.TimeoutExpired:
        return []
    return [json.loads(l) for l in out.splitlines() if l.startswith('{')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('temi', nargs='+')
    ap.add_argument('--n', type=int, default=10)
    ap.add_argument('--min', type=int, default=0, help='views minime')
    a = ap.parse_args()
    with ThreadPoolExecutor(8) as ex:
        risultati = list(ex.map(lambda t: cerca(t, a.n), a.temi))
    for tema, video in zip(a.temi, risultati):
        print(f'## {tema}')
        for v in video:
            if v.get('view_count') is not None and v['view_count'] >= a.min:   # le playlist non hanno views
                print(f"{v['view_count']:>10} {int(v.get('duration') or 0):>5}s {v.get('channel')} | {v.get('title')} | "
                      f"https://www.youtube.com/watch?v={v['id']}")


if __name__ == '__main__':
    main()
