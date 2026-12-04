"""Guidiamo - unisce piu' parti dello stesso video lungo (es. animazione + quiz finale) e i loro capitoli.
Uso: python3 unisci_video.py out.mp4 parte1.mp4 tempi1.json parte2.mp4 tempi2.json [...] --tempi tempi_out.json
Le parti devono avere gli stessi parametri (1920x1080, 30 fps, H.264, AAC 44,1 kHz): si uniscono senza ricodificare il video,
poi l'audio viene riportato a -14 LUFS (normalizza di lungo_quiz_cartelli)."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lungo_quiz_cartelli import normalizza
from voce import durata

def unisci(out, parti, tempi_out):
    lista = out + '.lista.txt'
    with open(lista, 'w') as f:
        for mp4, _ in parti: f.write(f"file '{os.path.abspath(mp4)}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lista, '-c', 'copy', '-movflags', '+faststart', out], check=True)
    os.remove(lista)
    cap, t0 = [], 0.0
    for mp4, tj in parti:
        for c in json.load(open(tj))['capitoli']:
            cap.append({'t': round(t0 + c['t'], 1), 'titolo': c['titolo']})
        t0 += durata(mp4)
    normalizza(out)
    json.dump({'durata': round(durata(out), 1), 'capitoli': cap}, open(tempi_out, 'w'), ensure_ascii=False, indent=1)
    print('ok', out, round(durata(out), 1), 's,', len(cap), 'capitoli')

if __name__ == '__main__':
    a = sys.argv; to = a[a.index('--tempi') + 1]; resto = a[2:a.index('--tempi')]
    unisci(a[1], list(zip(resto[0::2], resto[1::2])), to)
