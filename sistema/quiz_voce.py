"""Guidiamo - video quiz CON VOCE (Lumenon). Uso: python3 quiz_voce.py quiz.json out.mp4
quiz.json come quiz_video.py, piu' per ogni domanda "voce_q" (domanda + opzioni lette) e "voce_r" (risposta + spiegazione),
e in cima "voce_intro" e "voce_outro". Numeri e simboli nelle voci scritti come si pronunciano."""
import json, subprocess, sys, wave
import numpy as np
import quiz_video as qv
from voce import tts_molti

SR = qv.SR

def carica_wav(p):
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return a

def main(qpath, out):
    quiz = json.load(open(qpath)); dom = quiz['domande']; n = len(dom)
    testi = [quiz['voce_intro']] + [x for d in dom for x in (d['voce_q'], d['voce_r'])] + [quiz['voce_outro']]
    voci = tts_molti(testi)
    v_intro, v_outro = voci[0], voci[-1]
    v_dom = [(voci[1 + 2 * i], voci[2 + 2 * i]) for i in range(n)]

    # timeline
    T_INTRO = max(2.2, v_intro[1] + 0.4)
    blocchi, t = [], T_INTRO
    for (vq, lq), (vr, lr) in v_dom:
        t_timer = 0.5 + lq + 0.2                  # il timer parte quando la voce ha finito di leggere
        t_riv = t_timer + qv.T_PENSA
        dur = t_riv + 0.3 + lr + 0.9
        blocchi.append({'t0': t, 'dur': dur, 't_timer': t_timer, 't_riv': t_riv, 'vq': vq, 'vr': vr})
        t += dur
    T_OUT = max(3.0, v_outro[1] + 1.0)
    durata = t + T_OUT

    # audio: voce piena, effetti sotto
    a = np.zeros(int(SR * (durata + 1)), dtype=np.float32)
    def metti(t0, s, vol=1.0):
        i = int(t0 * SR); s = s[:len(a) - i]; a[i:i + len(s)] += s * vol
    metti(0.0, qv.whoosh(), 0.6); metti(0.15, carica_wav(v_intro[0]))
    for b in blocchi:
        metti(b['t0'], qv.whoosh(), 0.6)
        metti(b['t0'] + 0.5, carica_wav(b['vq']))
        for s in range(int(qv.T_PENSA)): metti(b['t0'] + b['t_timer'] + s, qv.tick(), 0.8)
        metti(b['t0'] + b['t_riv'], qv.ding(), 0.6)
        metti(b['t0'] + b['t_riv'] + 0.3, carica_wav(b['vr']))
    metti(t, qv.whoosh(), 0.6); metti(t + 0.2, qv.ding(), 0.4); metti(t + 0.5, carica_wav(v_outro[0]))
    a = np.clip(a, -1, 1)
    with wave.open('/tmp/quiz_mix.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype(np.int16).tobytes())
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/quiz_mix.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                    '-ar', '44100', '/tmp/quiz_mix_norm.wav'], check=True)

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{qv.W}x{qv.H}',
                           '-r', str(qv.FPS), '-i', '-', '-i', '/tmp/quiz_mix_norm.wav', '-c:v', 'libx264', '-preset', 'veryfast',
                           '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out],
                          stdin=subprocess.PIPE)
    for f in range(int(durata * qv.FPS)):
        tt = f / qv.FPS
        if tt < T_INTRO: img = qv.frame_intro(tt, quiz)
        elif tt < t:
            i = max(k for k, b in enumerate(blocchi) if b['t0'] <= tt); b = blocchi[i]
            img = qv.frame_domanda(tt - b['t0'], i, dom[i], n, b['t_timer'], b['t_riv'])
        else: img = qv.frame_outro(tt - t)
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait()
    print('ok', out, round(durata, 1), 's')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
