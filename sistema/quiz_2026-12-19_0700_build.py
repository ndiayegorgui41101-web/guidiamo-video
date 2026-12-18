"""Costruisce quiz_2026-12-19_0700.json: 'Tutti i segnali di precedenza spiegati' (richiesta di Khadim 18/12).
14 segnali di precedenza (tutti i sottoargomenti di 'segnali-precedenza' della banca dati ufficiale dei quiz patente B):
per ognuno una scheda spiegata + 2 domande ministeriali vere (una vera, una falsa), con testo e V/F controllati sulla banca dati.
Uso: python3 quiz_2026-12-19_0700_build.py /tmp/qdb/q.json   (repo Ed0ardo/QuizPatenteB, quizPatenteB2023.json)"""
import json, sys
DB = json.load(open(sys.argv[1]))['segnali-precedenza']
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici',
       'quattordici', 'quindici', 'sedici', 'diciassette', 'diciotto', 'diciannove', 'venti', 'ventuno', 'ventidue', 'ventitré',
       'ventiquattro', 'venticinque', 'ventisei', 'ventisette', 'ventotto']
IMG = {'dare-precedenza': 40, 'segnale-stop': 41, 'preavviso-precedenza': 42, 'preavviso-stop': 43, 'incrocio-precedenza-destra': 44,
       'sensi-unici-alternati': 45, 'fine-diritto-precedenza': 46, 'incrocio-con-precedenza': 47, 'intersezione-T-destra': 48,
       'intersezione-T-sinistra': 49, 'confluenza-destra': 50, 'confluenza-sinistra': 51, 'strada-diritto-precedenza': 52,
       'diritto-precedenza-sensi-unici': 53}
# (segnale libreria, sottoargomento, NOME, testo scheda, voce scheda, capitolo,
#   [(indice domanda, NOME risposta, spiega breve, voce risposta, confronto o None), x2])
S = [
 ('precedenza', 'dare-precedenza', 'DARE PRECEDENZA', "Precedenza a destra e a sinistra ai veicoli della strada che incroci. Fermarsi non è obbligatorio, se nessuno arriva.",
  "Il primo è il più famoso. Il triangolo rovesciato: dare precedenza. Lo trovi sulla strada secondaria, prima di un incrocio o di un'immissione. "
  "Devi dare la precedenza ai veicoli che arrivano sia da destra che da sinistra. Ma non sei obbligato a fermarti: se rallentando vedi che non arriva nessuno, passi.",
  'Dare precedenza e STOP',
  [(7, 'NON SEMPRE TI FERMI', "Rallenti, guardi, e se è libero passi.", "Vero. Con il dare precedenza non devi fermarti per forza. Se rallentando vedi che non arriva nessuno, né da destra né da sinistra, puoi passare.", None),
   (17, 'FERMARSI? NO', "Fermarsi sempre è l'obbligo dello STOP.", "Falso. L'obbligo di fermarsi sempre è dello STOP. Il dare precedenza ti chiede solo di cedere il passo.", ('stop', 'STOP'))]),
 ('stop', 'segnale-stop', 'FERMARSI E DARE PRECEDENZA', "Ti fermi sempre alla striscia di arresto, poi dai la precedenza a destra e a sinistra.",
  "Lo STOP invece non perdona. Ti fermi sempre, alla striscia di arresto, anche se la strada è vuota. Poi dai la precedenza a destra e a sinistra. "
  "Lo trovi di solito negli incroci con poca visibilità o particolarmente pericolosi.",
  None,
  [(3, 'ANCHE COL GIALLO LAMPEGGIANTE', "Il giallo lampeggiante non toglie lo STOP.", "Vero. Se il semaforo lampeggia giallo vale il segnale: con lo STOP ti fermi comunque.", None),
   (17, 'SEMPRE, NON SOLO SE ARRIVA QUALCUNO', "Ti fermi anche a strada vuota.", "Falso. Allo STOP ti fermi sempre, anche se non arriva nessuno.", None)]),
 ('preavviso_precedenza', 'preavviso-precedenza', 'PREAVVISO DI DARE PRECEDENZA', "Il pannello dice tra quanti metri c'è l'incrocio in cui dovrai dare precedenza.",
  "Fuori città, il dare precedenza arriva spesso con un avviso prima. È lo stesso triangolo con un pannello sopra: trecentoventi metri. "
  "Ti dice a che distanza c'è l'incrocio in cui dovrai dare la precedenza. Intanto cominci a rallentare.",
  None,
  [(3, 'DISTANZA DALL\'INCROCIO', "Il pannello indica i metri.", "Vero. Il pannello indica la distanza dall'incrocio in cui dovrai dare la precedenza.", None),
   (7, 'NON È LO STOP', "Il preavviso dello STOP ha scritto STOP.", "Falso. Questo è il preavviso di dare precedenza. Quello dello STOP ha scritto STOP sul pannello.", ('preavviso_stop', 'PREAVVISO DI STOP'))]),
 ('preavviso_stop', 'preavviso-stop', 'PREAVVISO DI STOP', "Sul pannello c'è scritto STOP e la distanza: tra 320 metri dovrai fermarti.",
  "E qui la differenza è una parola. Se sul pannello c'è scritto STOP, il segnale ti avvisa che tra trecentoventi metri c'è uno STOP. "
  "Lì dovrai fermarti e dare la precedenza a destra e a sinistra.",
  None,
  [(1, 'STOP TRA 320 METRI', "Il pannello lo dice chiaro.", "Vero. Preannuncia un segnale di STOP a trecentoventi metri.", None),
   (6, 'NON SOLO RALLENTARE', "Lì ti dovrai fermare.", "Falso. Non basta rallentare: all'incrocio c'è lo STOP, quindi dovrai fermarti.", ('preavviso_precedenza', 'PREAVVISO DARE PRECEDENZA'))]),
 ('diritto_precedenza', 'strada-diritto-precedenza', 'DIRITTO DI PRECEDENZA', "Inizia una strada con diritto di precedenza. Chi arriva dalle laterali trova il dare precedenza o lo STOP.",
  "Ora i segnali che ti danno la precedenza. Il rombo giallo dice che inizia una strada con diritto di precedenza. "
  "Chi arriva dalle strade laterali trova il dare precedenza o lo STOP. Ma attenzione: devi comunque assicurarti che te la diano, e moderare la velocità vicino agli incroci.",
  'Quando hai la precedenza tu',
  [(4, 'CONTROLLA CHE TE LA DIANO', "Avere la precedenza non è una garanzia.", "Vero. Anche con il diritto di precedenza, ti assicuri che chi arriva dalle laterali te la dia.", None),
   (20, 'LA PRUDENZA SERVE SEMPRE', "Rallenti vicino agli incroci.", "Falso. Servono comunque cautele: vicino agli incroci si modera la velocità.", None)]),
 ('fine_diritto_precedenza', 'fine-diritto-precedenza', 'FINE DEL DIRITTO DI PRECEDENZA', "Finisce la strada con diritto di precedenza: torna la regola generale, precedenza a destra.",
  "Lo stesso rombo, barrato da una banda nera, dice che il diritto di precedenza è finito. Da qui torna la regola generale: agli incroci, di norma, dai la precedenza a destra. "
  "E dopo può arrivare anche uno STOP.",
  None,
  [(8, 'DI NORMA PRECEDENZA A DESTRA', "Torna la regola generale.", "Vero. Dopo questo segnale, di norma, dai la precedenza a chi arriva da destra.", None),
   (10, 'NON È DI INDICAZIONE', "È un segnale di precedenza.", "Falso. Non è un segnale di indicazione: è un segnale di precedenza.", ('diritto_precedenza', 'DIRITTO DI PRECEDENZA'))]),
 ('intersezione_diritto', 'incrocio-con-precedenza', 'INTERSEZIONE CON DIRITTO DI PRECEDENZA', "Incrocio con strade meno importanti: hai la precedenza su chi arriva da destra e da sinistra.",
  "Il triangolo con la croce nera, una linea grossa e una sottile, annuncia un incrocio con strade di minore importanza. "
  "Hai la precedenza su chi arriva sia da destra che da sinistra. Se c'è un agente che dirige il traffico, però, vale quello che dice lui.",
  None,
  [(3, 'PRECEDENZA A TE', "Su destra e sinistra.", "Vero. All'incrocio hai la precedenza sui veicoli che arrivano sia da destra che da sinistra.", None),
   (13, 'NON DEVI DARLA TU', "La danno le strade laterali.", "Falso. In questo incrocio la precedenza ce l'hai tu: la danno quelli delle strade laterali.", ('incrocio_destra', 'PRECEDENZA A DESTRA'))]),
 ('intersezione_t_destra', 'intersezione-T-destra', 'INTERSEZIONE A T A DESTRA', "Da destra arriva una strada meno importante: tu hai la precedenza.",
  "Se la linea sottile c'è solo da un lato, l'incrocio è a T. Qui la strada secondaria arriva da destra. "
  "Tu sei sulla strada principale e hai la precedenza su chi arriva da destra.",
  None,
  [(0, 'STRADA MINORE A DESTRA', "La linea sottile è a destra.", "Vero. Preannuncia che a destra si incrocia una strada di minore importanza.", None),
   (7, 'NON VIETA NIENTE', "Puoi svoltare a destra.", "Falso. Non vieta la svolta: è un segnale di precedenza, non di divieto.", None)]),
 ('intersezione_t_sinistra', 'intersezione-T-sinistra', 'INTERSEZIONE A T A SINISTRA', "Da sinistra arriva una strada meno importante: tu hai la precedenza.",
  "Lo stesso, a specchio. La linea sottile è a sinistra: la strada secondaria arriva da sinistra, e tu hai la precedenza su chi arriva da lì.",
  None,
  [(5, 'PRECEDENZA SU CHI VIENE DA SINISTRA', "Tu sei sulla principale.", "Vero. Preannuncia un incrocio in cui hai la precedenza sui veicoli che arrivano da sinistra.", None),
   (6, 'NON È UNA STRADA SENZA USCITA', "È un incrocio.", "Falso. Non annuncia una strada senza uscita: annuncia un incrocio con una strada secondaria a sinistra.", None)]),
 ('confluenza_destra', 'confluenza-destra', 'CONFLUENZA A DESTRA', "Da destra si immettono veicoli con una corsia di accelerazione: tu hai la precedenza.",
  "Qui la linea sottile è obliqua: è una confluenza. Da destra si immettono altri veicoli, con una corsia di accelerazione. "
  "Tu hai la precedenza: sulla loro rampa c'è il dare precedenza. Lo trovi anche in autostrada. Usa comunque prudenza.",
  'Confluenze',
  [(4, 'PRECEDENZA A TE', "Chi si immette la deve dare.", "Vero. Hai la precedenza sui veicoli che si immettono da destra.", None),
   (7, 'NON DAI TU LA PRECEDENZA', "Sei sulla strada principale.", "Falso. Non devi dare tu la precedenza: la dà chi si immette.", ('intersezione_t_destra', 'INTERSEZIONE A T'))]),
 ('confluenza_sinistra', 'confluenza-sinistra', 'CONFLUENZA A SINISTRA', "Da sinistra si immettono veicoli con una corsia di accelerazione: tu hai la precedenza.",
  "E la confluenza a sinistra. Si trova sulle carreggiate a senso unico: l'immissione arriva da sinistra, con la sua corsia di accelerazione. "
  "Anche qui chi si immette trova il dare precedenza.",
  None,
  [(5, 'LORO HANNO IL DARE PRECEDENZA', "Sulla strada che si immette.", "Vero. Sulla strada di immissione laterale c'è il segnale dare precedenza.", None),
   (7, 'NON DAI TU LA PRECEDENZA', "Sei sulla strada principale.", "Falso. Non devi dare la precedenza a chi arriva da sinistra: sono loro che si immettono.", None)]),
 ('incrocio_destra', 'incrocio-precedenza-destra', 'INCROCIO CON PRECEDENZA A DESTRA', "Incrocio senza altri segnali: vale la regola generale, precedenza a chi arriva da destra.",
  "Attenzione a non confonderlo. Il triangolo con la X nera annuncia un incrocio in cui vale la regola generale: dai la precedenza a chi arriva da destra. "
  "Non lo trovi su una strada con diritto di precedenza.",
  'Precedenza a destra',
  [(0, 'REGOLA GENERALE', "Precedenza a destra.", "Vero. Preannuncia un incrocio in cui vale la regola generale: precedenza a destra.", None),
   (7, 'NON ANNUNCIA LO STOP', "All'incrocio non c'è un altro cartello.", "Falso. Non precede lo STOP: all'incrocio vale semplicemente la precedenza a destra.", ('intersezione_diritto', 'INTERSEZIONE CON DIRITTO'))]),
 ('alternato_dare', 'sensi-unici-alternati', 'DARE PRECEDENZA NEL SENSO UNICO ALTERNATO', "Strettoia dove passa una sola fila: dai la precedenza a chi arriva di fronte.",
  "Ultimi due, le strettoie. Il cerchio rosso con due frecce: la tua è rossa, quella di fronte è nera. "
  "Dove passa una sola fila di veicoli, devi dare la precedenza a chi arriva dal senso opposto. Lo trovi anche nei lavori stradali.",
  'Strettoie e sensi unici alternati',
  [(0, 'PRECEDENZA A CHI VIENE DI FRONTE', "Nella strettoia aspetti tu.", "Vero. Nelle strettoie devi dare la precedenza ai veicoli che arrivano dal senso opposto.", None),
   (18, 'NON HAI TU IL DIRITTO', "Il diritto è il quadrato blu.", "Falso. Questo segnale ti obbliga a dare la precedenza. Il diritto di precedenza è il quadrato blu.", ('alternato_diritto', 'DIRITTO NELLA STRETTOIA'))]),
 ('alternato_diritto', 'diritto-precedenza-sensi-unici', 'DIRITTO DI PRECEDENZA NEL SENSO UNICO ALTERNATO', "Nella strettoia passi prima tu, dopo esserti assicurato che chi arriva di fronte ti dia la precedenza.",
  "Il quadrato blu è il contrario: la tua freccia è bianca, quella di fronte è rossa. Nella strettoia hai tu la precedenza. "
  "Ma passi solo dopo esserti assicurato che chi arriva di fronte te l'abbia data.",
  None,
  [(1, 'PASSI, MA CONTROLLA', "Prima ti assicuri di averla.", "Vero. Puoi percorrere la strettoia dopo esserti assicurato di avere la precedenza.", None),
   (9, 'LA PRECEDENZA È TUA', "Sono gli altri che aspettano.", "Falso. Qui la precedenza ce l'hai tu: sono quelli di fronte che devono darla.", ('alternato_dare', 'DARE PRECEDENZA NELLA STRETTOIA'))]),
]
dom, n = [], 0
for seg, sub, nome, testo, voce, cap, qs in S:
    assert all(DB[sub][i]['img'] == f'/img_sign/{IMG[sub]}.png' for i, *_ in qs), sub
    sch = {'tipo': 'spiega', 'segnale': seg, 'nome': nome, 'spiega': testo, 'voce_q': voce, 'voce_r': '', 'giusta': True, 'testo': ''}
    if cap: sch['capitolo'] = cap
    dom.append(sch)
    for i, nr, sp, vr, conf in qs:
        n += 1; rec = DB[sub][i]; giusta = bool(rec['a']); testo_q = rec['q'].strip().replace('Il segnale raffigurato', 'Questo segnale')
        assert vr.startswith('Vero' if giusta else 'Falso'), (sub, i, giusta)
        dom.append({'segnale': seg, 'testo': testo_q, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {testo_q.rstrip('.')}.", 'giusta': giusta, 'nome': nr,
                    'spiega': sp, 'voce_r': vr, 'confronto': list(conf) if conf else None, 'fonte': f'segnali-precedenza/{sub}/{i}', 'testo_ufficiale': rec['q'].strip()})
assert n == 28, n
quiz = {'titolo': 'SEGNALI DI PRECEDENZA', 'sottotitolo': '14 segnali spiegati + 28 domande del quiz', 'capitolo_intro': 'Il dilemma',
        'segnali_intro': [['precedenza', None], ['stop', None], ['diritto_precedenza', None]], 'etichetta_spiega': 'IL SEGNALE',
        'intro': "Arrivi a un incrocio. C'è il triangolo rovesciato, il dare precedenza, e non arriva nessuno. Devi fermarti lo stesso? "
                 "Tanti all'esame sbagliano. Oggi vediamo tutti e quattordici i segnali di precedenza del quiz patente, uno per uno, e dopo ognuno due domande vere del quiz ministeriale.",
        'outro': "Questi erano tutti i segnali di precedenza. Il triangolo rovesciato e lo STOP ti fanno dare la precedenza, il rombo giallo e i triangoli con la linea grossa te la danno, "
                 "e nelle strettoie decide il colore della tua freccia. Quante domande hai sbagliato? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-19_0700.json', 'w'), ensure_ascii=False, indent=1)
print(n, 'domande +', len(dom) - n, 'schede ok')
