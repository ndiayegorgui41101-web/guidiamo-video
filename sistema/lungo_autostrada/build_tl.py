"""Voce (cache_voce) + copione -> timeline.json (battute, schede, scene 3D) e voce_raw.wav. --stima: tempi stimati senza voce."""
import json, hashlib, os, subprocess, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(QUI), QUI]
import voce, traffico
exec(open(os.path.join(QUI, 'copione.py')).read())
STIMA = '--stima' in sys.argv; OUT = sys.argv[1]
KEYS = sorted({'vero','falso','accelera','freccia','specchietto','cieco','precedenza','destra','sinistra','vietato','revoca','emergenza','retromarcia','centotrenta','cinquanta','cinquecento','punti','cento','inizio','frenare','sorpassare','dritto','prossima','velocità'})
t = .3; lines = []; files = []
for x in R:
    w = os.path.join(voce.CACHE, hashlib.md5(f'{voce.VOICE}|{voce.SPEED}|{x["t"]}'.encode()).hexdigest()[:12]+'.wav')
    d = voce.durata(w) if os.path.exists(w) else (len(x['t'])/16.5 if STIMA else sys.exit('manca voce: '+x['t']))
    files.append((w, t)); lines.append({'s': round(t, 3), 'd': round(d, 3), 'text': x['t'], 'key': KEYS}); x['s'], x['d'] = t, d; t += d+x['p']
dur = round(t+.8, 2); vis = []
for i, x in enumerate(R):
    v = x['v']
    if not v: continue
    if v[0] == 'risposta':
        c = [y for y in vis if y['type'] == 'domanda'][-1]; c['ans'] = v[1]; c['ansT'] = round(x['s']+.05, 3); c['e'] = round(x['s']+x['d']+x['p']-.1, 3); continue
    o = {'s': round(x['s'], 3), 'type': v[0], 'seed': i, 'e': round(x['s']+x['d']+x['p']*.5, 3)}
    if v[0] == 'domanda':
        o.update(q=v[1], key=v[2]); q = R[i+1]; o['think'] = [round(q['s']+q['d'], 3), round(q['s']+q['d']+q['p'], 3)]
        if len(v) > 3: o['img'] = f's{v[3]}.png'
    else: o['txt'] = v[1]
    if v[0] == 'timbro': o['s'] = round(x['s']+x['d']*.35, 3)
    vis.append(o)
T = {x['ev']: x['s'] for x in R if x['ev']}
ip = next(i for i, x in enumerate(R) if x['ev'] == 'prova')
T['prova_q'] = [x['s'] for x in R[ip:] if x['v'] and x['v'][0] == 'domanda']
sc = traffico.scene(T, dur)
json.dump({'dur': dur, 'lines': lines, 'visuals': vis, 'scene': sc}, open(OUT+'/timeline.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('durata', dur, 'scene', len(sc)); print({k: v for k, v in T.items() if k in ('entra', 'corsie', 'esci', 'persa', 'coda', 'prova', 'ripasso')})
if not STIMA:
    inp, flt = [], []
    for j, (w, s) in enumerate(files): inp += ['-i', w]; flt.append(f'[{j}]adelay={int(s*1000)}[a{j}]')
    flt.append(''.join(f'[a{j}]' for j in range(len(files)))+f'amix=inputs={len(files)}:normalize=0,apad,atrim=0:{dur}[o]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *inp, '-filter_complex', ';'.join(flt), '-map', '[o]', '-ac', '1', '-ar', '44100', OUT+'/voce_raw.wav'], check=True)
