"""Video piu' visti di sempre su un tema (ricerca YouTube ordinata per views).

Serve quando i canali seguiti danno pochi outlier nuovi: i temi evergreen che ricorrono in piu' canali
diventano formule e idee (vedi ricerca_concorrenti.json). Solo lettura, nessun credito a pagamento.

Uso: python3 evergreen.py "tutor autostrada" "svolta a sinistra incrocio" [--n 10] [--min 20000]
"""
import argparse, json, subprocess, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PER_VIEWS = '&sp=CAM%253D'   # filtro YouTube "ordina per numero di visualizzazioni"


def cerca(tema, n, tentativi=4):
    """Video trovati, oppure None se YouTube ha rifiutato la ricerca (403 a caso, piu' spesso in parallelo)."""
    url = 'https://www.youtube.com/results?search_query=' + urllib.parse.quote_plus(tema) + PER_VIEWS
    for i in range(tentativi):
        try:
            p = subprocess.run(['yt-dlp', '-j', '--flat-playlist', '--no-warnings', '-I', f'1:{n}', url],
                               capture_output=True, text=True, timeout=40)
        except subprocess.TimeoutExpired:
            continue
        video = [json.loads(l) for l in p.stdout.splitlines() if l.startswith('{')]
        if video or p.returncode == 0:
            return video
        time.sleep(2 * (i + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('temi', nargs='+')
    ap.add_argument('--n', type=int, default=10)
    ap.add_argument('--min', type=int, default=0, help='views minime')
    a = ap.parse_args()
    with ThreadPoolExecutor(3) as ex:
        risultati = list(ex.map(lambda t: cerca(t, a.n), a.temi))
    for tema, video in zip(a.temi, risultati):
        print(f'## {tema}')
        if video is None:
            print('   RICERCA NON RIUSCITA (YouTube ha rifiutato): non vuol dire che il tema non funziona')
            continue
        for v in video:
            if v.get('view_count') is not None and v['view_count'] >= a.min:   # le playlist non hanno views
                print(f"{v['view_count']:>10} {int(v.get('duration') or 0):>5}s {v.get('channel')} | {v.get('title')} | "
                      f"https://www.youtube.com/watch?v={v['id']}")


if __name__ == '__main__':
    main()
