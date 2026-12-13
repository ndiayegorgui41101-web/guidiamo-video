"""Guidiamo - controllo automatico dei titoli dei video lunghi (regole della skill titolo-per-video + profilo Guidiamo).
Uso: python3 titoli.py "titolo 1" "titolo 2" ... [--miniatura "TESTO MINIATURA"] [--archivio archivio_lunghi.json]
Stampa per ogni titolo: caratteri, problemi, punteggio. Il giro giornaliero scrive 3 titoli con leve diverse e tiene il migliore.

PROFILO GUIDIAMO (titoli dei video lunghi)
- Pubblico: chi studia per la patente B (18-30) e patentati che vogliono aggiornarsi (multe, nuovo codice). Tono diretto e pratico.
- Il traffico dei video lunghi arriva soprattutto dalla ricerca: parola chiave all'inizio (quiz patente, esame di guida,
  parcheggio a S, rotatoria, codice della strada, segnali), 40-65 caratteri.
- Leve migliori: principianti/prima volta; errore che fa bocciare (dramma vero); tempi ("in 10 minuti"); scarsita'
  ("l'unico video che ti serve"); FOMO ("che l'istruttore non ti dice"); togliere la scusa ("anche se hai paura");
  anno 2026 per esame/quiz/codice (l'esame e' cambiato: 30 domande, 20 minuti, max 3 errori).
- Dati con fonte che si possono usare: 40% bocciati alla teoria nel 2025 (MIT, 919.868 esami); solo l'8% dei patentati
  da oltre 5 anni ripasserebbe il quiz (AutoScout24-Egaf 2026). Qualsiasi altro numero solo con fonte verificata.
- Da evitare: percentuali inventate, promesse assolute ("garantito", "100%"), domande nel titolo (meglio affermazioni),
  aperture "Come fare..." quando il video non e' un tutorial cercato, ripetere le parole della miniatura, titoli quasi uguali a
  video gia' pubblicati.
"""
import argparse, difflib, json, re, sys

PAROLE_CHIAVE = r'quiz|patente|esame|parcheggio|rotatori|rotond|incroc|precedenz|codice della strada|segnal|cartell|multe|multa|' \
                r'neopatentat|autostrad|retromarcia|manovr|guida|sorpass|semafor|spie|cruscott|limiti di velocit|velocit|autovelox|' \
                r'distanza di sicurezza|frenata|spazio di arresto|fermata|sosta|inversione di marcia|inversione a u|inversione'
DATI_OK = ['40%', '8%', '919.868', '30 domande', '20 minuti', '3 errori']

def controlla(t, miniatura='', usati=()):
    prob, p = [], 10
    n = len(t)
    if n < 38: prob.append(f'corto ({n}): aggiungi contesto'); p -= 1
    if n > 65: prob.append(f'lungo ({n}): su telefono si taglia dopo ~60'); p -= 2
    m = re.search(PAROLE_CHIAVE, t, re.I)
    if not m: prob.append('manca la parola chiave dell\'argomento'); p -= 3
    elif m.start() > 28: prob.append('parola chiave troppo in fondo'); p -= 1
    for perc in re.findall(r'\d+[.,]?\d*\s?%', t):
        if perc.replace(' ', '') not in DATI_OK: prob.append(f'numero {perc} senza fonte nota'); p -= 3
    if re.search(r'garantit|100 ?%|sicuro al|infallibil', t, re.I): prob.append('promessa assoluta'); p -= 2
    if t.strip().endswith('?'): prob.append('domanda: meglio un\'affermazione'); p -= 1
    if re.search(r"\b(e'|perche'|piu'|cosi'|puo')", t, re.I) or re.search(r'\bpiu\b|\bperche\b', t, re.I): prob.append('accenti'); p -= 1
    if re.search(r'quiz|esame|codice', t, re.I) and not re.search(r'202\d', t) and re.search(r'quiz|esame di teoria|codice della strada', t, re.I):
        prob.append('valuta l\'anno 2026 (esame/codice aggiornati)')
    if miniatura:
        comuni = {w for w in re.findall(r'\w{4,}', t.lower())} & {w for w in re.findall(r'\w{4,}', miniatura.lower())}
        comuni = {w for w in comuni if not re.fullmatch(PAROLE_CHIAVE, w, re.I) and not re.match(PAROLE_CHIAVE, w, re.I)}   # la parola chiave di ricerca puo' stare in entrambi
        if comuni: prob.append(f'ripete la miniatura: {", ".join(sorted(comuni))}'); p -= 1
    for u in usati:
        if difflib.SequenceMatcher(None, t.lower(), u.lower()).ratio() > 0.8: prob.append(f'troppo simile a: {u}'); p -= 4; break
    return {'titolo': t, 'caratteri': n, 'punteggio': max(0, p), 'problemi': prob}

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('titoli', nargs='+'); ap.add_argument('--miniatura', default='')
    ap.add_argument('--archivio'); a = ap.parse_args()
    usati = []
    if a.archivio:
        try: usati = [v['titolo'] for v in json.load(open(a.archivio)).get('video_pubblicati', [])]
        except FileNotFoundError: pass
    for r in sorted((controlla(t, a.miniatura, usati) for t in a.titoli), key=lambda r: -r['punteggio']):
        print(f"{r['punteggio']:>2}/10 · {r['caratteri']} car · {r['titolo']}" + (f"\n        -> {'; '.join(r['problemi'])}" if r['problemi'] else ''))
