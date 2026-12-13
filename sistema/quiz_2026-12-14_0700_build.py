"""Costruisce quiz_2026-12-14_0700.json (quiz finale del lungo 'Inversione di marcia': 15 domande ministeriali + 3 schede)
e controlla testo e V/F sulla banca dati ufficiale dei quiz patente B (repo Ed0ardo/QuizPatenteB, quizPatenteB2023.json).
Le figure sono fotogrammi della parte animata (python3 lungo_inversione.py x.mp4 --figure DIR).
Uso: python3 quiz_2026-12-14_0700_build.py /tmp/qdb/quiz.json DIR_FIGURE"""
import json, os, sys
DB = json.load(open(sys.argv[1])); FIG = sys.argv[2]; CEN = json.load(open(os.path.join(FIG, 'centri.json')))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici', 'quattordici', 'quindici', 'sedici']
def img(nome, et=None): return {'tipo': 'immagine', 'file': os.path.abspath(os.path.join(FIG, nome + '.png')), 'centro': CEN[nome], 'zoom': 1.0, **({'etichetta': et} if et else {})}
def trova(sub, i):
    hit = [(c, sub) for c in DB if isinstance(DB[c], dict) and sub in DB[c]]
    assert len(hit) == 1, (sub, hit); return f'{hit[0][0]}/{sub}/{i}'
# scheda: ('SCHEDA', titolo, testo a schermo, voce, figura, capitolo)
# domanda: ((sottoargomento, indice), testo a schermo semplificato o None, nome, spiega, voce_r, figura, segnale, capitolo)
Q = [
 ('SCHEDA', 'PRIMA DI INIZIARE', "Freccia a sinistra per tutta la manovra. Precedenza a tutti i veicoli. Con traffico intenso o scarsa visibilità: rinuncia.",
  "Prima di iniziare, tre regole. La freccia a sinistra resta accesa per tutta la manovra. Dai la precedenza a tutti i veicoli. E se il traffico è intenso, o vedi poco, rinunci.",
  img('inv_aspetta', 'ASPETTA'), 'Quiz: prima di iniziare'),
 (('svolte-cambi-direzioni', 3), None, 'FRECCIA SEMPRE ACCESA', "Per tutta la manovra.",
  "Vero. La freccia resta accesa dall'inizio alla fine, anche quando fai retromarcia.", img('inv_avanti'), None, None),
 (('inversione-marcia-conducente', 5), None, 'NON LE QUATTRO FRECCE', "Serve la freccia a sinistra.",
  "Falso. Le quattro frecce non c'entrano: serve l'indicatore di direzione, la freccia a sinistra.", img('inv_aspetta'), None, None),
 (('obbligo-precedenza', 2), None, 'PRECEDENZA A TUTTI', "Chi fa l'inversione cede il passo.",
  "Vero. Quando fai l'inversione di marcia, dai la precedenza a tutti i veicoli.", img('inv_aspetta'), None, None),
 (('inversione-marcia-conducente', 1), None, 'TRAFFICO INTENSO: RINUNCIA', "Meglio fare un altro giro.",
  "Vero. Se il traffico è intenso e continuo, rinunci. Trovi un altro posto per girare.", img('inv_aspetta'), None, None),
 (('inversione-marcia-conducente', 9), None, 'ANCHE IN PIÙ MANOVRE', "Avanti e indietro va bene.",
  "Falso. Non serve una strada larga: l'inversione si può fare anche in più manovre, avanti e indietro, come hai visto.", img('inv_retro'), None, None),
 ('SCHEDA', 'DOVE È VIETATA', "In vicinanza o in corrispondenza di incroci, curve e dossi. Con scarsa visibilità. Con la striscia continua. In autostrada.",
  "Ora i posti dove l'inversione è vietata. Vicino, o in corrispondenza, di incroci, curve e dossi. Quando la visibilità è scarsa. Dove c'è la striscia continua. E in autostrada.",
  img('inv_continua', 'STRISCIA CONTINUA: NO'), 'Quiz: dove è vietata'),
 (('manovre-consentite', 1), None, 'INCROCI: NO', "Né vicino né sopra.",
  "Vero. Vicino o in corrispondenza degli incroci l'inversione non è consentita.", None, None, None),
 (('inversione-marcia-conducente', 6), None, 'IN CURVA: MAI', "Anche se dai la precedenza.",
  "Falso. In curva l'inversione è vietata, anche se dai la precedenza a tutti. Chi arriva non ti vede.", None, None, None),
 (('manovre-consentite', 3), None, 'DOSSI: NO', "Oltre il dosso non vedi chi arriva.",
  "Vero. Vicino o in corrispondenza dei dossi l'inversione non è consentita.", None, None, None),
 (('striscia-discontinua', 4), "La striscia bianca discontinua consente l'inversione di marcia, in condizioni di sicurezza, se la strada è a doppio senso",
  'DISCONTINUA: SÌ', "Su strada a doppio senso, in sicurezza.",
  "Vero. Con la striscia discontinua, su una strada a doppio senso, l'inversione si può fare. Sempre in sicurezza.", img('inv_avanti'), None, None),
 (('striscia-bianca-continua', 9), "La striscia bianca continua di mezzo consente l'inversione di marcia nelle strade a doppio senso",
  'CONTINUA: NO', "La striscia continua non si supera.",
  "Falso. La striscia continua non si può oltrepassare, quindi niente inversione.", img('inv_continua'), None, None),
 (('senso-unico', 3), None, 'SENSO UNICO', "Dopo la svolta non si torna indietro.",
  "Vero. È il segnale di senso unico. Una volta svoltato nel senso della freccia, l'inversione è vietata.", None, 'senso_unico', None),
 (('manovre-consentite', 6), None, 'FUORI CITTÀ SI PUÒ', "Con le regole di sempre.",
  "Falso. Fuori dai centri abitati non è vietata in generale. Valgono le stesse regole: niente incroci, curve, dossi, e buona visibilità.", img('inv_avanti'), None, None),
 ('SCHEDA', 'E IN RETROMARCIA?', "Precedenza a tutti, anche ai pedoni. Freccia accesa. Vietata sulle carreggiate, rampe e svincoli delle autostrade, e nelle corsie di emergenza.",
  "E la retromarcia? Anche qui precedenza a tutti, pedoni compresi, e freccia accesa. In autostrada è vietata: sulle carreggiate, sulle rampe, sugli svincoli, e anche nella corsia di emergenza.",
  img('inv_retro', 'GUARDA DIETRO'), 'Quiz: la retromarcia'),
 (('obbligo-precedenza', 3), None, 'PRECEDENZA A TUTTI', "Anche in retromarcia.",
  "Vero. Quando fai retromarcia, dai la precedenza a tutti i veicoli.", img('inv_retro'), None, None),
 (('manovra-retromarcia', 2), "Chi si muove in retromarcia per immettersi nella circolazione deve fare attenzione ai pedoni in transito dietro di sé e dar loro la precedenza",
  'ATTENTO AI PEDONI', "Girati a guardare dietro.",
  "Vero. Dietro di te può passare un pedone: fai attenzione e dagli la precedenza.", img('inv_retro'), None, None),
 (('retromarcia-inversione-marcia', 4), None, 'CORSIA DI EMERGENZA: NO', "In autostrada niente retromarcia.",
  "Vero. Anche nella corsia di emergenza dell'autostrada la retromarcia è vietata.", None, None, None),
]
nz = lambda t: ''.join(ch for ch in t.lower() if ch.isalnum())
dom, n = [], 0
for item in Q:
    if item[0] == 'SCHEDA':
        _, nome, testo, voce, fig, cap = item
        dom.append({'tipo': 'spiega', 'segnale': None, 'nome': nome, 'spiega': testo, 'voce_q': voce, 'voce_r': '', 'giusta': True, 'testo': '', 'figura': fig, 'capitolo': cap})
        continue
    (sub, i), vq, nome, spiega, vr, fig, seg, cap = item; n += 1
    fonte = trova(sub, i); c, s, ii = fonte.rsplit('/', 2); rec = DB[c][s][int(ii)]
    giusta = bool(rec['a']); testo = rec['q'].strip()
    assert vr.startswith('Vero' if giusta else 'Falso'), (fonte, giusta)
    if vq: testo = vq                         # testo ufficiale che cita una figura del ministero: riscritto senza la figura, stesso significato
    if seg: testo = testo.replace('Il segnale raffigurato', 'Questo segnale')
    q = {'segnale': seg, 'testo': testo, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {testo.rstrip('.')}.", 'giusta': giusta, 'nome': nome,
         'spiega': spiega, 'voce_r': vr, 'confronto': None, 'fonte': fonte, 'testo_ufficiale': rec['q'].strip()}
    if fig: q['figura'] = fig
    if cap: q['capitolo'] = cap
    dom.append(q)
assert n == 15, n
quiz = {'titolo': 'QUIZ PATENTE 2026', 'sottotitolo': 'Inversione di marcia: 15 domande', 'capitolo_intro': 'Il quiz', 'segnali_intro': [],
        'etichetta_spiega': 'LA REGOLA',
        'intro': "Adesso il quiz. Quindici domande vere dei quiz ministeriali su inversione di marcia e retromarcia. Rispondi vero o falso prima che finisca il tempo, e conta i tuoi errori.",
        'outro': "Ricapitoliamo. Freccia a sinistra per tutta la manovra, precedenza a tutti, e in più manovre se la strada è stretta. "
                 "Mai vicino a incroci, curve e dossi, mai con la striscia continua, e mai in autostrada. Quanti errori hai fatto? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-14_0700.json', 'w'), ensure_ascii=False, indent=1)
print(n, 'domande +', len(dom) - n, 'schede ok')
