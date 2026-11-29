"""Guidiamo - descrizione YouTube con capitoli presi dai tempi veri del video (--tempi di lungo_quiz_cartelli.py).
Uso: python3 descrizione.py tempi.json "frasi iniziali" "#tag1 #tag2 ..." [--fonti "riga fonti"]
Controlla le regole di YouTube: 00:00 per primo, almeno 3 capitoli, ognuno di almeno 10 secondi."""
import json, sys

def mmss(t):
    t = int(t); return f'{t // 60:02d}:{t % 60:02d}'

def descrizione(tempi, testa, tag, fonti=''):
    T = json.load(open(tempi)); cap = T['capitoli']
    assert cap[0]['t'] == 0 and len(cap) >= 3, 'servono almeno 3 capitoli e il primo a 00:00'
    fine = [c['t'] for c in cap[1:]] + [T['durata']]
    for c, f in zip(cap, fine): assert f - c['t'] >= 10, f'capitolo troppo corto: {c}'
    righe = [testa, '', 'Capitoli'] + [f"{mmss(c['t'])} {c['titolo']}" for c in cap]
    if fonti: righe += ['', fonti]
    return '\n'.join(righe + ['', tag])

if __name__ == '__main__':
    a = sys.argv; fonti = a[a.index('--fonti') + 1] if '--fonti' in a else ''
    print(descrizione(a[1], a[2], a[3], fonti))
