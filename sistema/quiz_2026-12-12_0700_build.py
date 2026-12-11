"""Costruisce quiz_2026-12-12_0700.json (auto in panne o incidente: quattro frecce, triangolo, giubbotto, autostrada - 29 domande ministeriali + 5 schede)
e controlla testo e V/F sulla banca dati ufficiale dei quiz patente B (repo Ed0ardo/QuizPatenteB, quizPatenteB2023.json).
Uso: python3 quiz_2026-12-12_0700_build.py /tmp/qdb/q.json"""
import json, sys
DB = json.load(open(sys.argv[1]))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici', 'quattordici',
       'quindici', 'sedici', 'diciassette', 'diciotto', 'diciannove', 'venti', 'ventuno', 'ventidue', 'ventitré', 'ventiquattro', 'venticinque',
       'ventisei', 'ventisette', 'ventotto', 'ventinove', 'trenta']
P = lambda v, et=None: {'tipo': 'panne', 'variante': v, **({'etichetta': et} if et else {})}
SM, PT, GB, GR = ('norme-varie-autostrade-pannelli/segnale-mobile-triangolare/', 'norme-varie-autostrade-pannelli/posizione-triangolo/',
                  'norme-varie-autostrade-pannelli/giubbotto-alta-visibilita/', 'norme-varie-autostrade-pannelli/giubbotto-retroriflettente/')
IA, CC = 'norme-varie-autostrade-pannelli/ingombro-avaria/', 'norme-varie-autostrade-pannelli/ingombro-carreggiata-caduta-carico/'
AF, TR = 'norme-varie-autostrade-pannelli/automobilista-fermo-autostrada/', 'norme-varie-autostrade-pannelli/traino-veicoli-avaria/'
QF, SE, OB = 'luci-dispositivi-acustici/simbolo-quattro-frecce/', 'fermata-sosta-arresto/sosta-emergenza/', 'incidenti-stradali-comportamenti/obblighi-dopo-incidente-stradale/'
# scheda: ('SCHEDA', titolo, testo a schermo, voce, figura, capitolo)
# domanda: (fonte, voce_q semplificata o None, nome, spiega, voce_r, figura, capitolo)
Q = [
 ('SCHEDA', "SI FERMA L'AUTO: QUATTRO FRECCE", "Accendi le quattro frecce. Se puoi, porta l'auto fuori dalla carreggiata. Se non puoi, mettila sul margine destro.",
  "Primo passo, appena l'auto si ferma: accendi le quattro frecce. Poi, se puoi, porti l'auto fuori dalla carreggiata. Se non ci riesci, la metti sul margine destro. Vediamo le domande.",
  P('fuori', 'FUORI DALLA CARREGGIATA'), "Quattro frecce e auto fuori strada"),
 (QF + '0', "Il simbolo raffigurato indica il comando per azionare la segnalazione luminosa di pericolo", 'QUATTRO FRECCE', "È il comando delle quattro frecce.",
  "Vero. Due triangoli uno dentro l'altro: è il comando delle quattro frecce, la segnalazione luminosa di pericolo.", P('simbolo'), None),
 (QF + '4', "Questo simbolo indica il comando che aziona il segnale mobile di pericolo", 'NON È IL TRIANGOLO', "Il triangolo lo metti tu, a mano.",
  "Falso. Il pulsante accende le quattro frecce. Il segnale mobile, cioè il triangolo, non si aziona da nessun comando: lo metti tu sulla strada.", P('simbolo'), None),
 (QF + '6', "Le quattro frecce si accendono da sole a ogni incidente", 'NON SI ACCENDONO DA SOLE', "Le accendi tu.",
  "Falso. Non si accendono da sole a ogni incidente. Il pulsante lo premi tu.", P('simbolo'), None),
 (SE + '0', "La sosta di emergenza è l'interruzione della marcia quando il veicolo è inutilizzabile per un guasto", 'SOSTA DI EMERGENZA', "Auto ferma per un guasto.",
  "Vero. Quando l'auto non può ripartire per un guasto, è una sosta di emergenza.", P('fuori'), None),
 (IA + '1', "Se l'auto si guasta e ingombra la carreggiata, il conducente deve spingerla fuori dalla carreggiata o, se non è possibile, metterla sul margine destro", 'FUORI, O SUL MARGINE DESTRO', "Così liberi la strada.",
  "Vero. Prima fuori dalla carreggiata. Se proprio non si può, sul margine destro.", P('fuori'), None),
 (IA + '4', "Se l'auto si guasta e ingombra la carreggiata, non sei tenuto a spostarla se il traffico è scarso", 'VA SPOSTATA SEMPRE', "Anche con poco traffico.",
  "Falso. Anche se passano poche auto, devi liberare la strada appena possibile.", P('fuori'), None),
 (CC + '1', "Su strada extraurbana, se ti cade il carico sulla carreggiata, devi presegnalarlo con il triangolo", 'CARICO CADUTO: TRIANGOLO', "Anche un carico caduto va segnalato.",
  "Vero. Fuori città, anche un carico caduto sulla strada si segnala con il triangolo. E se puoi, lo togli.", P('carico'), None),
 ('SCHEDA', 'IL TRIANGOLO: DOVE E QUANDO', "Fuori dei centri abitati. Dietro l'auto, ad almeno 50 metri, sulla sua corsia. Visibile da almeno 100 metri.",
  "Ora il triangolo. Serve fuori dei centri abitati. Va dietro l'auto, ad almeno cinquanta metri, sulla stessa corsia dell'auto ferma. E chi arriva deve vederlo da almeno cento metri.",
  P('triangolo'), 'Il triangolo: dove e quando'),
 (SM + '4', "Il triangolo fa parte dell'equipaggiamento obbligatorio delle auto", 'OBBLIGATORIO A BORDO', "Deve sempre esserci.",
  "Vero. Il triangolo deve sempre essere in macchina: fa parte dell'equipaggiamento obbligatorio.", P('triangolo'), None),
 (SM + '5', "Il triangolo va messo dietro al veicolo da segnalare, ad almeno 50 metri", 'ALMENO 50 METRI', "Dietro, non davanti.",
  "Vero. Il triangolo va dietro l'auto ferma, ad almeno cinquanta metri.", P('triangolo'), None),
 (SM + '14', "Il triangolo deve essere visibile ad almeno 50 metri dai veicoli che arrivano", 'VISIBILE DA 100 METRI', "50 è la distanza dall'auto, 100 la visibilità.",
  "Falso. Cinquanta metri è la distanza dall'auto. Chi arriva lo deve vedere da almeno cento metri. Non confondere i due numeri.", P('visibile'), None),
 (SM + '7', "Il triangolo va messo sulla carreggiata in modo che sia visibile ad almeno 100 metri dai veicoli che arrivano", '100 METRI', "Chi arriva deve avere il tempo di rallentare.",
  "Vero. Chi arriva deve vedere il triangolo da almeno cento metri, così ha il tempo di rallentare.", P('visibile'), None),
 (PT + '0', "Il triangolo va messo sulla corsia occupata dal veicolo fermo", 'SULLA SUA CORSIA', "Proprio dove c'è l'ostacolo.",
  "Vero. Il triangolo va sulla corsia dove c'è l'auto ferma, o il carico caduto.", P('triangolo'), None),
 (PT + '2', "Se la carreggiata ha più corsie, il triangolo va messo sulla corsia a sinistra del veicolo fermo", 'NON SULLA CORSIA ACCANTO', "Va sulla corsia dell'auto ferma.",
  "Falso. Anche con più corsie, il triangolo va sulla corsia dell'auto ferma, non su quella accanto.", P('triangolo'), None),
 (PT + '1', "Il triangolo va messo sulla carreggiata ad almeno un metro dal bordo esterno", 'UN METRO DAL BORDO', "Così si vede e resta sulla strada.",
  "Vero. Va messo sulla carreggiata, ad almeno un metro dal bordo esterno.", P('triangolo'), None),
 (SM + '2', "Fuori dei centri abitati, anche di giorno, il triangolo è obbligatorio se l'auto ferma non si vede bene a 100 metri", 'ANCHE DI GIORNO', "Conta se si vede, non l'ora.",
  "Vero. Anche di giorno: se l'auto ferma non si vede bene a cento metri, per esempio dopo una curva, il triangolo è obbligatorio.", P('visibile'), None),
 (SM + '8', "Fuori dei centri abitati, di notte, senza le luci posteriori, è solo consigliabile presegnalare l'auto ferma con il triangolo", 'OBBLIGATORIO, NON CONSIGLIATO', "Di notte, senza luci dietro, è un obbligo.",
  "Falso. Non è un consiglio: di notte, fuori città, se mancano le luci posteriori il triangolo è obbligatorio.", P('triangolo'), None),
 (SM + '11', "Di notte, senza le luci posteriori, il triangolo è obbligatorio anche nei centri abitati", 'IN CITTÀ NO', "L'obbligo è fuori dei centri abitati.",
  "Falso. Questo obbligo vale fuori dei centri abitati, non in città.", P('triangolo'), None),
 ('SCHEDA', 'GIUBBOTTO PRIMA DI SCENDERE', "Per mettere il triangolo scendi con il giubbotto o le bretelle ad alta visibilità, di tipo approvato. Anche in corsia di emergenza e in piazzola.",
  "Ma prima di scendere a mettere il triangolo, c'è una cosa da fare. Indossi il giubbotto, o le bretelle, ad alta visibilità, di tipo approvato. Anche se sei in corsia di emergenza o in una piazzola.",
  P('giubbotto'), 'Il giubbotto ad alta visibilità'),
 (GB + '0', "Mentre metti il triangolo, devi indossare il giubbotto o le bretelle ad alta visibilità", 'GIUBBOTTO ADDOSSO', "Ti devono vedere.",
  "Vero. Mentre metti il triangolo devi farti vedere: giubbotto o bretelle ad alta visibilità.", P('giubbotto'), None),
 (GB + '5', "Se sei in corsia di emergenza o in una piazzola, mentre metti il triangolo non devi indossare il giubbotto", 'ANCHE IN CORSIA DI EMERGENZA', "Il giubbotto serve anche lì.",
  "Falso. Lo indossi anche in corsia di emergenza e nelle piazzole di sosta.", P('emergenza'), None),
 (GB + '4', "Mentre metti il triangolo, il giubbotto è facoltativo", 'NON È FACOLTATIVO', "È obbligatorio.",
  "Falso. Non è facoltativo: è vietato scendere a mettere il triangolo senza il giubbotto.", P('giubbotto'), None),
 (GR + '0', "Il giubbotto ad alta visibilità può sostituire in ogni caso il triangolo", 'NON SOSTITUISCE IL TRIANGOLO', "Servono tutti e due.",
  "Falso. Il giubbotto non sostituisce il triangolo. Il giubbotto fa vedere te, il triangolo fa vedere l'auto ferma.", P('giubbotto'), None),
 (GR + '1', "Il giubbotto ad alta visibilità può essere solo di colore giallo", 'NON SOLO GIALLO', "Conta che sia di tipo approvato.",
  "Falso. Non deve essere per forza giallo. Deve essere di tipo approvato.", P('giubbotto'), None),
 ('SCHEDA', 'IN AUTOSTRADA', "A piedi solo per raggiungere le colonnine di soccorso. Niente passaggi a chi è in panne. Il traino lo fanno solo i mezzi di soccorso autorizzati.",
  "E in autostrada? Lungo la corsia di emergenza, a piedi, puoi camminare solo per raggiungere i punti di richiesta di soccorso. Non si danno passaggi a chi è fermo in panne. E il traino lo fanno solo i mezzi di soccorso autorizzati.",
  P('emergenza'), 'In autostrada'),
 (AF + '0', "In autostrada è vietato dare un passaggio a un automobilista fermo per un guasto sulla corsia di emergenza", 'NIENTE PASSAGGI', "Fermarsi lì è pericoloso.",
  "Vero. In autostrada non dai un passaggio a chi è fermo in corsia di emergenza.", P('autostrada'), None),
 (AF + '3', "In autostrada, se hai superato un automobilista fermo per un guasto, puoi fare retromarcia con prudenza per soccorrerlo", 'MAI RETROMARCIA', "In autostrada è vietata.",
  "Falso. In autostrada la retromarcia non si fa, nemmeno per aiutare qualcuno.", P('autostrada'), None),
 (TR + '2', "Lungo le corsie di emergenza delle autostrade i pedoni possono camminare solo per raggiungere i punti di richiesta di soccorso", 'A PIEDI SOLO PER IL SOCCORSO', "Per chiedere aiuto, e basta.",
  "Vero. A piedi in corsia di emergenza solo per raggiungere i punti di richiesta di soccorso.", P('emergenza'), None),
 ('SCHEDA', "DOPO UN INCIDENTE", "Fermati e aiuta i feriti. Dai le tue generalità, la patente, la targa e l'assicurazione. Non cambiare le tracce se servono a ricostruire l'incidente.",
  "Ultima situazione: un incidente. Ti fermi e aiuti i feriti. Dai le tue generalità, la patente, la targa e l'assicurazione a chi ha avuto danni. E non cambi le tracce, se servono a ricostruire cosa è successo.",
  P('incidente'), "Dopo un incidente"),
 (OB + '0', "Il conducente coinvolto in un incidente ha l'obbligo di fermarsi e di prestare assistenza agli eventuali feriti", 'FERMATI E AIUTA', "È un obbligo.",
  "Vero. Se sei coinvolto in un incidente, devi fermarti e aiutare chi è ferito.", P('incidente'), None),
 (OB + '2', None, 'NON TOCCARE LE TRACCE', "Servono per capire cosa è successo.",
  "Vero. Le tracce servono a ricostruire l'incidente: non vanno cambiate.", P('incidente'), None),
 (OB + '4', "Dopo un incidente è obbligatorio mettere il triangolo sul lunotto posteriore prima di andare via", 'NON SUL LUNOTTO', "Il triangolo va sulla strada.",
  "Falso. Il triangolo non va sul lunotto. Si mette sulla strada, dietro l'auto, ad almeno cinquanta metri.", P('triangolo'), None),
 (IA + '3', "Su strada extraurbana, se dopo un incidente le auto danneggiate non si possono spostare, il conducente o i passeggeri devono presegnalare la zona con il triangolo", 'TRIANGOLO ANCHE QUI', "Chi arriva deve sapere.",
  "Vero. Fuori città, se le auto dell'incidente restano sulla strada, la zona si presegnala con il triangolo. Lo può fare il conducente o un passeggero.", P('incidente'), None),
]
nz = lambda t: ''.join(ch for ch in t.lower() if ch.isalnum())
dom, n = [], 0
for item in Q:
    if item[0] == 'SCHEDA':
        _, nome, testo, voce, fig, cap = item
        dom.append({'tipo': 'spiega', 'segnale': None, 'nome': nome, 'spiega': testo, 'voce_q': voce, 'voce_r': '', 'giusta': True, 'testo': '', 'figura': fig, 'capitolo': cap})
        continue
    fonte, vq, nome, spiega, vr, fig, cap = item; n += 1
    c, s, i = fonte.rsplit('/', 2); rec = DB[c][s][int(i)]; giusta = bool(rec['a']); testo = rec['q'].strip()
    assert vr.startswith('Vero' if giusta else 'Falso'), (fonte, giusta)
    if len(testo) > 240 and vq: testo = vq + '.'      # testo ufficiale troppo lungo per il riquadro: a schermo la versione semplificata (stesso significato)
    q = {'segnale': None, 'testo': testo, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {(vq or testo).rstrip('.')}.", 'giusta': giusta, 'nome': nome,
         'spiega': spiega, 'voce_r': vr, 'confronto': None, 'fonte': fonte, 'figura': fig}
    if cap: q['capitolo'] = cap
    dom.append(q)
assert n == 29, n
quiz = {'titolo': 'QUIZ PATENTE 2026', 'sottotitolo': 'Auto in panne: 29 domande', 'capitolo_intro': 'La domanda del triangolo e la sfida', 'segnali_intro': [],
        'etichetta_spiega': 'COSA FARE',
        'intro': "Sei fuori città, di notte, e l'auto si ferma. Il triangolo: a quanti metri lo metti? Dieci, cinquanta o cento? "
                 "Alla fine di questo video lo saprai, insieme a tutto quello che chiede il quiz: quattro frecce, triangolo, giubbotto, autostrada e incidente. "
                 "Ventinove domande dei quiz ministeriali. Come all'esame, puoi sbagliarne al massimo tre. Conta i tuoi errori.",
        'outro': "Ricapitoliamo. Quattro frecce, e auto fuori dalla carreggiata se puoi. Giubbotto addosso prima di scendere. Triangolo dietro l'auto, ad almeno cinquanta metri, "
                 "sulla sua corsia, visibile da cento metri. In autostrada niente passaggi e niente retromarcia. Quanti errori hai fatto? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-12_0700.json', 'w'), ensure_ascii=False, indent=1)
print(n, 'domande +', len(dom) - n, 'schede ok')
