"""Voce di Guidiamo con Lumenon (Chris Basetta, v4, 1.05). La chiave arriva da LUMENON_API_KEY."""
import hashlib, json, os, subprocess, time, urllib.request

VOICE, MODEL, SPEED = 't3hJ92dgZhDVtsff084B', 'v4', 1.05
BASE = 'https://lumenon.ai/api'
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache_voce')

def _call(m, p, b=None):
    h = {'Authorization': f"Bearer {os.environ['LUMENON_API_KEY']}", 'User-Agent': 'barbara/1.0', 'Content-Type': 'application/json'}
    r = urllib.request.Request(BASE + p, method=m, headers=h, data=json.dumps(b).encode() if b else None)
    return json.load(urllib.request.urlopen(r, timeout=60))

def durata(path):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                                capture_output=True, text=True).stdout)

def tts_molti(testi):
    """Crea tutti i task insieme, aspetta, scarica. Ritorna [(path_wav, durata)]."""
    os.makedirs(CACHE, exist_ok=True)
    out, todo = [], {}
    for t in testi:
        k = hashlib.md5(f'{VOICE}|{SPEED}|{t}'.encode()).hexdigest()[:12]
        wav = os.path.join(CACHE, k + '.wav')
        out.append(wav)
        if not os.path.exists(wav) and wav not in todo.values():
            tid = _call('POST', '/v1/labs/task', {'input': t, 'voice_id': VOICE, 'model_id': MODEL, 'speed': SPEED,
                                                  'stability': 0.75, 'similarity': 0.5, 'style': 0, 'use_speaker_boost': True})['task_id']
            todo[tid] = wav
    for tid, wav in todo.items():
        while (r := _call('GET', f'/v1/labs/task/{tid}'))['status'] != 'completed':
            if r['status'] in ('failed', 'error'): raise RuntimeError(f'Lumenon task {tid}: {r}')
            time.sleep(4)
        mp3 = wav[:-4] + '.mp3'
        open(mp3, 'wb').write(urllib.request.urlopen(urllib.request.Request(r['result'], headers={'User-Agent': 'barbara/1.0'})).read())
        # togli il silenzio iniziale/finale e porta a 44.1 kHz mono
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp3, '-af',
                        'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                        '-ac', '1', '-ar', '44100', wav], check=True)
    return [(w, durata(w)) for w in out]
