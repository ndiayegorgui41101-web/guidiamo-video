"""Pre-genera nella cache_voce tutte le battute di un quiz (lungo_quiz_cartelli), rispettando i limiti Lumenon: max 15 task aperti, 1 richiesta ogni 1,15 s.
Uso: python3 voce_pregen.py quiz.json   (poi lancia il render: trova le voci gia' pronte)"""
import sys, json, os, time, hashlib, threading, urllib.request, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voce
QZ = json.load(open(sys.argv[1]))
testi = [QZ['intro']] + [x for q in QZ['domande'] for x in (q['voce_q'], q['voce_r'])] + [QZ['outro']]
todo = []
for t in testi:
    if not t.strip(): continue
    k = hashlib.md5(f'{voce.VOICE}|{voce.SPEED}|{t}'.encode()).hexdigest()[:12]
    wav = os.path.join(voce.CACHE, k + '.wav')
    if not os.path.exists(wav) and wav not in [w for _, w in todo]: todo.append((t, wav))
print('da fare', len(todo), flush=True)
last = [0.0]
def call(m, p, b=None):
    while True:
        dt = time.time() - last[0]
        if dt < 1.15: time.sleep(1.15 - dt)
        last[0] = time.time()
        try: return voce._call(m, p, b)
        except Exception as e:
            print('err', p[:30], str(e)[:60], flush=True); time.sleep(5 if '429' in str(e) else 15)
            if '400' in str(e) and m == 'POST': return None
attivi = {}   # tid -> (t, wav, t0, tentativi)
coda = list(todo)
while coda or attivi:
    while coda and len(attivi) < 15:
        t, wav = coda[0]
        r = call('POST', '/v1/labs/task', {'input': t, 'voice_id': voce.VOICE, 'model_id': voce.MODEL, 'speed': voce.SPEED,
                 'stability': 0.75, 'similarity': 0.5, 'style': 0, 'use_speaker_boost': True})
        if not r: break
        coda.pop(0); attivi[r['task_id']] = (t, wav, time.time(), 0)
    for tid in list(attivi):
        t, wav, t0, ten = attivi[tid]
        r = call('GET', f'/v1/labs/task/{tid}')
        if r['status'] == 'completed':
            mp3 = wav[:-4] + '.mp3'
            open(mp3, 'wb').write(urllib.request.urlopen(urllib.request.Request(r['result'], headers={'User-Agent': 'barbara/1.0'})).read())
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp3, '-af',
                'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                '-ac', '1', '-ar', '44100', wav], check=True)
            del attivi[tid]; print('ok', len(coda), len(attivi), flush=True)
        elif r['status'] in ('failed', 'error') or time.time() - t0 > 240:
            del attivi[tid]; coda.append((t, wav)); print('rifaccio', r['status'], flush=True)
    time.sleep(2)
print('FINITO', flush=True)
