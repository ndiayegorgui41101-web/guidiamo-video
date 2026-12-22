"""Costruisce timeline.json (tempi di ogni battuta) e voce.wav dal copione e dalla cache_voce.
Uso: python3 tempi.py copione.json uscita_dir [--stima]"""
import sys, json, os, hashlib, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import voce
cop = json.load(open(sys.argv[1])); out = sys.argv[2]; stima = '--stima' in sys.argv
def wav(t): return os.path.join(voce.CACHE, hashlib.md5(f'{voce.VOICE}|{voce.SPEED}|{t}'.encode()).hexdigest()[:12] + '.wav')
def dur(t):
    if stima: return len(t) / 14.5
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav(t)]))
t = 0.0; segs = []; parts = []
for i, S in enumerate(cop):
    s0 = t; t += 0.5 if i else 0.3
    righe = []
    for j, r in enumerate(S['righe']):
        txt, key = r[0], r[1]; badge = r[2] if len(r) > 2 else None
        if badge: t += 0.25
        d = dur(txt); righe.append({'s': round(t, 3), 'd': round(d, 3), 'text': txt, 'key': key, 'badge': badge}); parts.append((t, txt))
        t += d + (0.35 if j < len(S['righe']) - 1 else 0.0)
    t += 2.4 if S['scena']['tipo'] == 'G' else 0.75
    segs.append({'id': S['id'], 'img': S.get('img'), 'nome': S.get('nome', ''), 'scena': S['scena'], 's': round(s0, 3), 'e': round(t, 3), 'righe': righe})
json.dump({'dur': round(t, 3), 'segs': segs}, open(os.path.join(out, 'timeline.json'), 'w'), ensure_ascii=False, indent=1)
print('durata', round(t, 1), 's =', f'{int(t // 60)}:{int(t % 60):02d}')
if not stima:
    # voce: ogni battuta al suo tempo
    args = ['ffmpeg', '-y', '-loglevel', 'error']; fl = []
    for k, (tt, txt) in enumerate(parts): args += ['-i', wav(txt)]; fl.append(f'[{k}]adelay={int(tt * 1000)}|{int(tt * 1000)}[a{k}]')
    fl.append(''.join(f'[a{k}]' for k in range(len(parts))) + f'amix=inputs={len(parts)}:normalize=0,apad=whole_dur={t:.3f}[o]')
    args += ['-filter_complex', ';'.join(fl), '-map', '[o]', '-ac', '1', '-ar', '44100', os.path.join(out, 'voce.wav')]
    subprocess.run(args, check=True); print('voce.wav ok')
