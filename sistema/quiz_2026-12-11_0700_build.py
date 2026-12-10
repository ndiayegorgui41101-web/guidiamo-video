"""Costruisce quiz_2026-12-11_0700.json (guidare d'inverno: neve, ghiaccio, nebbia - 23 domande ministeriali + 3 schede spiegate)
e controlla testo e V/F sulla banca dati ufficiale dei quiz patente B (repo Ed0ardo/QuizPatenteB, quizPatenteB2023.json).
Uso: python3 quiz_2026-12-11_0700_build.py /tmp/qdb/q.json"""
import json, sys
DB = json.load(open(sys.argv[1]))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici', 'quattordici',
       'quindici', 'sedici', 'diciassette', 'diciotto', 'diciannove', 'venti', 'ventuno', 'ventidue', 'ventitré', 'ventiquattro', 'venticinque']
M = lambda v, et=None: {'tipo': 'meteo', 'variante': v, **({'etichetta': et} if et else {})}
NE, GH, NB = ('incidenti-stradali-comportamenti/strade-coperte-neve/', 'incidenti-stradali-comportamenti/tratti-strada-ghiacciati/',
              'incidenti-stradali-comportamenti/nebbia-fitta/')
PN, IF = 'elementi-veicolo-manutenzione-comportamenti/pneumatici-neve/', 'incidenti-stradali-comportamenti/infossamento/'
# scheda: ('SCHEDA', titolo, testo a schermo, voce, figura, capitolo)
# domanda: (fonte, voce_q semplificata o None, nome, spiega, voce_r, figura, capitolo)
Q = [
 ('SCHEDA', 'NEVE: GOMME O CATENE', "Su strade coperte di neve: pneumatici invernali su tutte le ruote, oppure catene sulle ruote motrici. Velocità bassa, distanza lunga, niente manovre brusche.",
  "Partiamo dalla neve. Su una strada coperta di neve servono gli pneumatici invernali su tutte le ruote, oppure le catene sulle ruote motrici. E poi tre cose: velocità bassa, distanza lunga, e niente manovre brusche. Vediamo se le hai capite.", M('neve'), 'Neve: gomme, catene e frenata'),
 (NE + '0', "Su strade coperte di neve servono pneumatici invernali su tutte le ruote, oppure catene sulle ruote motrici", 'INVERNALI SU TUTTE O CATENE', "Le catene vanno sulle ruote motrici.",
  "Vero. Pneumatici invernali su tutte e quattro le ruote, oppure catene sulle ruote motrici, quelle che spingono l'auto.", M('neve'), None),
 (NE + '2', None, 'DISTANZA PIÙ LUNGA', "Sulla neve ti fermi in più metri.",
  "Vero. Sulla neve l'aderenza è bassa e la frenata si allunga: la distanza da chi ti precede deve aumentare.", M('neve'), None),
 (NE + '5', None, 'FRENA DOLCE', "Una frenata forte blocca le ruote.",
  "Falso. Sulla neve si frena con dolcezza e con anticipo, non con più forza. Una frenata forte fa perdere aderenza.", M('neve'), None),
 (NE + '6', "Su strade coperte di neve, alla partenza bisogna accelerare al massimo", 'PARTI PIANO', "Accelerando forte le ruote slittano.",
  "Falso. Se acceleri al massimo le ruote girano a vuoto. Sulla neve si parte piano e si evitano le accelerazioni brusche.", M('neve'), None),
 (NE + '8', None, 'SE SBANDI, NON FRENARE A FONDO', "Peggiori lo slittamento.",
  "Falso. Se l'auto sbanda, frenare a fondo peggiora le cose. Sulla neve le manovre e le frenate brusche vanno evitate.", M('neve'), None),
 (PN + '6', None, 'I LIMITI SONO GLI STESSI', "Nessun limite più basso per gli invernali.",
  "Falso. Con gli pneumatici invernali non ci sono limiti di velocità più bassi. Valgono i limiti normali, e la velocità va sempre adeguata alla strada.", M('neve'), None),
 (PN + '2', None, 'CATENE NON OMOLOGATE = SENZA CATENE', "La multa è la stessa.",
  "Vero. Se usi catene non omologate, per la legge è come se non le avessi.", M('neve'), None),
 (PN + '4', "Sulle auto a quattro ruote motrici, le catene vanno montate sulle ruote posteriori", 'NON PER FORZA DIETRO', "La regola non dice posteriori.",
  "Falso. Non esiste l'obbligo di montarle sulle ruote posteriori nelle quattro per quattro. La regola generale è: catene sulle ruote motrici.", M('neve'), None),
 (IF + '1', "Se resti bloccato nella neve e con la prima non riesci a partire, conviene inserire una marcia superiore", 'PROVA LA SECONDA', "Meno forza alle ruote, meno slittamento.",
  "Vero. Se con la prima le ruote slittano, con una marcia superiore arriva meno forza alle ruote e slittano meno.", M('neve'), None),
 ('SCHEDA', 'GHIACCIO: PIANO E MARCE BASSE', "Velocità moderata e distanza lunga. In discesa marce basse. Niente frenate e accelerate brusche. Attenzione alle zone in ombra.",
  "Ora il ghiaccio, il più pericoloso. Velocità moderata e distanza lunga. In discesa, marce basse. Niente frenate né accelerate brusche. E attenzione alle zone in ombra: lì il ghiaccio resta più a lungo.", M('ghiaccio'), 'Ghiaccio: il più pericoloso'),
 (GH + '3', "Sul ghiaccio, in discesa, è opportuno procedere con marce basse", 'IN DISCESA, MARCE BASSE', "Il motore ti aiuta a frenare.",
  "Vero. In discesa sul ghiaccio usi le marce basse: il motore trattiene l'auto e freni di meno.", M('ghiaccio'), None),
 (GH + '10', "Sul ghiaccio è opportuno procedere con il cambio in folle", 'MAI IN FOLLE', "Perdi il freno motore.",
  "Falso. In folle perdi il freno motore e controlli peggio l'auto. Sul ghiaccio mai in folle.", M('ghiaccio'), None),
 (GH + '5', "Sul ghiaccio bisogna fare più attenzione nelle zone in ombra", 'ATTENTO ALL\'OMBRA', "Lì il ghiaccio si scioglie più tardi.",
  "Vero. Nelle zone in ombra il ghiaccio resta più a lungo. Anche se il resto della strada è asciutto, lì rallenti.", M('ghiaccio'), None),
 (GH + '9', "Sul ghiaccio bisogna frenare con forza ogni volta che si incrocia un altro veicolo", 'NIENTE FRENATE FORTI', "Sul ghiaccio fanno slittare.",
  "Falso. Frenate forti sul ghiaccio fanno slittare. Quando incroci un veicolo, ti tieni lontano dalla sua traiettoria, senza frenare di colpo.", M('ghiaccio'), None),
 (IF + '2', "Su una strada innevata l'auto ha meno aderenza che su una strada ghiacciata", 'IL GHIACCIO È PEGGIO', "Sul ghiaccio l'aderenza è ancora più bassa.",
  "Falso. È il contrario: sul ghiaccio l'aderenza è ancora più bassa che sulla neve.", M('ghiaccio'), None),
 ('elementi-veicolo-manutenzione-comportamenti/coefficiente-aderenza/3', "Se l'aderenza diminuisce, lo spazio di frenata si riduce", 'MENO ADERENZA, PIÙ METRI', "La frenata si allunga.",
  "Falso. Con meno aderenza lo spazio di frenata aumenta. Per questo su neve e ghiaccio la distanza deve crescere.", M('ghiaccio'), None),
 ('SCHEDA', 'NEBBIA: TI DEVONO VEDERE', "Anabbaglianti o fendinebbia. Retronebbia se vedi a meno di 50 metri. Velocità adatta a quello che vedi. Mai attaccato a chi ti precede.",
  "Ultimo nemico dell'inverno: la nebbia. Accendi gli anabbaglianti o i fendinebbia. Se vedi a meno di cinquanta metri, accendi anche la luce posteriore per nebbia. Vai a una velocità adatta a quello che vedi, e non attaccarti a chi ti precede.", M('nebbia'), 'Nebbia: vedere ed essere visti'),
 (NB + '11', "Con la nebbia fitta è opportuno stare il più vicino possibile al veicolo che precede", 'MAI ATTACCATO', "Se frena, non hai spazio.",
  "Falso. Seguire da vicino le luci di chi ti precede sembra comodo, ma se frena non hai spazio per fermarti. Distanza lunga, sempre.", M('nebbia'), None),
 (NB + '5', "Con la nebbia fitta è opportuno accendere i fendinebbia o, se non ci sono, gli anabbaglianti", 'FENDINEBBIA O ANABBAGLIANTI', "Per vedere e farti vedere.",
  "Vero. Con la nebbia fitta accendi i fendinebbia, oppure gli anabbaglianti.", M('nebbia'), None),
 ('luci-dispositivi-acustici/dispositivi-utilizzare-durante-marcia/2', "Con la nebbia, se vedi a meno di 50 metri, bisogna usare la luce posteriore per nebbia, se l'auto ce l'ha", 'RETRONEBBIA SOTTO I 50 METRI', "Così chi arriva dietro ti vede.",
  "Vero. Sotto i cinquanta metri di visibilità si accende la luce posteriore per nebbia, se l'auto ne è dotata.", M('nebbia'), None),
 ('luci-dispositivi-acustici/uso-abbaglianti/4', "Gli abbaglianti sono di norma consentiti in città, in caso di nebbia fitta", 'ABBAGLIANTI NO', "Nella nebbia ti abbagliano.",
  "Falso. Con la nebbia gli abbaglianti si riflettono nelle goccioline e vedi ancora peggio. E in città, di norma, non si usano.", M('nebbia'), None),
 (NB + '0', "Con la nebbia fitta è opportuno lasciarsi guidare dalla segnaletica orizzontale", 'SEGUI LE STRISCE', "Le linee per terra ti tengono in corsia.",
  "Vero. Con la nebbia le strisce sull'asfalto ti aiutano a restare nella tua corsia.", M('nebbia'), None),
 (NB + '3', "Con la nebbia fitta, se sei costretto a fermarti sulla carreggiata, è opportuno accendere le quattro frecce", 'FERMO? QUATTRO FRECCE', "Chi arriva dietro deve vederti.",
  "Vero. Se con la nebbia devi fermarti sulla carreggiata, accendi le quattro frecce. Ma se puoi, fermati fuori dalla carreggiata.", M('nebbia'), None),
 (NB + '12', "Con la nebbia fitta è opportuno suonare il clacson di continuo", 'NIENTE CLACSON CONTINUO', "Servono le luci, non il clacson.",
  "Falso. Il clacson continuo non serve. Per farti vedere usi le luci giuste.", M('nebbia'), None),
 ('distanza-di-sicurezza/condizioni-sicurezza/9', "La distanza di sicurezza da tenere da uno sgombraneve al lavoro è di 20 metri", '20 METRI DALLO SGOMBRANEVE', "Lo dice il quiz: venti metri.",
  "Vero. Da una macchina sgombraneve al lavoro tieni una distanza di venti metri.", M('sgombraneve'), 'Sgombraneve: la distanza'),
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
    q = {'segnale': None, 'testo': testo, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {(vq or testo).rstrip('.')}.", 'giusta': giusta, 'nome': nome,
         'spiega': spiega, 'voce_r': vr, 'confronto': None, 'fonte': fonte, 'figura': fig}
    if cap: q['capitolo'] = cap
    dom.append(q)
assert n == 23, n
quiz = {'titolo': 'QUIZ PATENTE 2026', 'sottotitolo': 'Neve, ghiaccio e nebbia: 23 domande', 'capitolo_intro': 'La domanda del ghiaccio e la sfida', 'segnali_intro': [],
        'etichetta_spiega': 'LA REGOLA',
        'intro': "Strada ghiacciata, in discesa. Metti la folle o una marcia bassa? Solo una delle due è giusta, e lo scopri in questo video. "
                 "Ventitré domande dei quiz ministeriali su neve, ghiaccio e nebbia, con le regole spiegate. Come all'esame, puoi sbagliarne al massimo tre. Conta i tuoi errori.",
        'outro': "Ricapitoliamo. Neve: invernali su tutte le ruote o catene sulle motrici, e frenate dolci. Ghiaccio: marce basse in discesa, mai in folle, attento all'ombra. "
                 "Nebbia: fendinebbia o anabbaglianti, retronebbia sotto i cinquanta metri, e mai attaccato a chi ti precede. Quanti errori hai fatto? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-11_0700.json', 'w'), ensure_ascii=False, indent=1)
print(n, 'domande +', len(dom) - n, 'schede ok')
