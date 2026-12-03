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

def _nuovo_task(t):
    return _call('POST', '/v1/labs/task', {'input': t, 'voice_id': VOICE, 'model_id': MODEL, 'speed': SPEED,
                                          'stability': 0.75, 'similarity': 0.5, 'style': 0, 'use_speaker_boost': True})['task_id']

def _scarica(tid, wav, testo=None, attesa_max=150):
    # a volte un task Lumenon resta 'processing' per molti minuti: dopo attesa_max secondi lo ricreo (massimo 3 volte)
    t0, tentativi = time.time(), 0
    while (r := _call('GET', f'/v1/labs/task/{tid}'))['status'] != 'completed':
        if r['status'] in ('failed', 'error') and not testo: raise RuntimeError(f'Lumenon task {tid}: {r}')
        if testo and tentativi < 3 and (r['status'] in ('failed', 'error') or time.time() - t0 > attesa_max):
            tid, t0, tentativi = _nuovo_task(testo), time.time(), tentativi + 1
        time.sleep(4)
    mp3 = wav[:-4] + '.mp3'
    open(mp3, 'wb').write(urllib.request.urlopen(urllib.request.Request(r['result'], headers={'User-Agent': 'barbara/1.0'})).read())
    # togli il silenzio iniziale/finale e porta a 44.1 kHz mono
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp3, '-af',
                    'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse',
                    '-ac', '1', '-ar', '44100', wav], check=True)

def tts_molti(testi, gruppo=15):
    """Crea i task a gruppi (Lumenon accetta massimo 20 task non finiti), aspetta, scarica. Ritorna [(path_wav, durata)]."""
    os.makedirs(CACHE, exist_ok=True)
    out, todo = [], []
    for t in testi:
        if not t.strip(): out.append(None); continue      # voce vuota (schede "spiega"): niente task, Lumenon darebbe 400
        k = hashlib.md5(f'{VOICE}|{SPEED}|{t}'.encode()).hexdigest()[:12]
        wav = os.path.join(CACHE, k + '.wav'); out.append(wav)
        if not os.path.exists(wav) and all(w != wav for _, w in todo): todo.append((t, wav))
    for i in range(0, len(todo), gruppo):
        blocco = []
        for t, wav in todo[i:i + gruppo]:
            blocco.append((_nuovo_task(t), wav, t))
        for tid, wav, t in blocco: _scarica(tid, wav, t)
    return [(w, durata(w)) if w else (None, 0.0) for w in out]
