"""Costruisce quiz_2026-12-10_0700.json (quiz patente 2026 sul SORPASSO, 30 domande ministeriali)
e controlla testo e V/F sulla banca dati ufficiale dei quiz patente B (repo Ed0ardo/QuizPatenteB, quizPatenteB2023.json).
Uso: python3 quiz_2026-12-10_0700_build.py /tmp/qdb/q.json"""
import json, sys
DB = json.load(open(sys.argv[1]))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici', 'quattordici',
       'quindici', 'sedici', 'diciassette', 'diciotto', 'diciannove', 'venti', 'ventuno', 'ventidue', 'ventitré', 'ventiquattro', 'venticinque',
       'ventisei', 'ventisette', 'ventotto', 'ventinove', 'trenta']
S = lambda v, et=None: {'tipo': 'sorpasso', 'variante': v, **({'etichetta': et} if et else {})}
P, M, V, CV, SP, DS, FD, TR, NG = ('sorpasso/conducente-intende-sorpassare/', 'sorpasso/manovra-sorpasso/', 'sorpasso/sorpasso-vietato/',
    'sorpasso/conducente-veicolo-sorpassare/', 'sorpasso/spazio-necessario-sorpasso/', 'segnali-divieto/divieto-sorpasso/',
    'segnali-divieto/fine-divieto-sorpasso/', 'sorpasso/tram-sorpassi/', 'sorpasso/norme-generiche-sorpasso/')
# (fonte, voce_q semplificata o None, nome, spiega, voce_r, figura o segnale, capitolo)
Q = [
 (P + '0', None, 'PRIMA DI TUTTO: VISIBILITÀ', "Se non vedi abbastanza strada, non sorpassi.",
  "Vero. Prima di sorpassare devi vedere abbastanza strada libera per finire la manovra.", S('frontale'), 'Prima di sorpassare'),
 (P + '10', None, 'NON BASTA GUARDARE DAVANTI', "Controlli anche dietro, chi ti precede e i cartelli.",
  "Falso. Quel semplicemente è la trappola. Non basta che non arrivi nessuno di fronte: controlli anche chi ti segue, chi ti precede e i segnali.", S('frontale'), None),
 (P + '11', "Chi vuole sorpassare ha come unico obbligo quello di mettere la freccia", 'LA FRECCIA NON BASTA', "Freccia sì, ma prima tutti i controlli.",
  "Falso. La freccia è obbligatoria, ma non è l'unico obbligo. Prima devi assicurarti che il sorpasso si possa fare in sicurezza.", S('sinistra'), None),
 (P + '2', "Chi vuole sorpassare deve accertarsi che chi lo precede nella stessa corsia non abbia segnalato di voler fare la stessa manovra",
  'CHI È DAVANTI STA GIÀ SORPASSANDO?', "Se ha messo la freccia a sinistra, aspetti.",
  "Vero. Se chi ti sta davanti ha già messo la freccia per sorpassare, aspetti il tuo turno.", S('sinistra'), None),
 (P + '3', "Chi vuole sorpassare deve accertarsi che chi lo segue non abbia già iniziato il sorpasso",
  'GUARDA ANCHE DIETRO', "Specchietti: qualcuno ti sta già superando?",
  "Vero. Prima di spostarti guardi negli specchietti: se qualcuno dietro di te ha già iniziato a sorpassare, aspetti.", S('sinistra'), None),
 (M + '1', None, 'DI NORMA A SINISTRA', "La regola è sinistra: la destra è un'eccezione.",
  "Vero. Di norma il sorpasso si fa a sinistra. A destra solo in casi precisi, che vediamo più avanti.", S('sinistra'), 'La manovra'),
 (M + '0', "Prima di iniziare un sorpasso bisogna mettere la freccia", 'FRECCIA PRIMA DI PARTIRE', "Gli altri devono capire cosa fai.",
  "Vero. La freccia a sinistra si mette prima di iniziare il sorpasso.", S('sinistra'), None),
 (M + '8', "Chi vuole sorpassare ha l'obbligo di suonare il clacson", 'IL CLACSON NON È OBBLIGATORIO', "Obbligatoria è la freccia, non il clacson.",
  "Falso. Non c'è nessun obbligo di suonare. L'obbligo è la freccia.", S('sinistra'), None),
 (V + '2', "Per sorpassare in città si possono superare per un momento i limiti di velocità", 'I LIMITI VALGONO SEMPRE', "Anche durante il sorpasso.",
  "Falso. Il limite di velocità vale anche mentre sorpassi. Se per sorpassare devi superarlo, non sorpassi.", S('sinistra'), None),
 (SP + '23', None, 'POCA DIFFERENZA = PIÙ STRADA', "Se vai poco più veloce, ti serve molto più spazio.",
  "Vero. Se vai solo un po' più veloce di chi sorpassi, resti affiancato più a lungo e ti serve molta più strada.", S('sinistra'), None),
 (SP + '20', None, 'SE LUI ACCELERA, SERVE PIÙ SPAZIO', "La manovra si allunga.",
  "Vero. Se il veicolo che stai sorpassando accelera, ti serve più strada per superarlo.", S('sinistra'), None),
 (M + '10', "Dopo il sorpasso ci si può spostare subito a destra anche se si taglia la strada a chi è stato sorpassato",
  'RIENTRA SENZA TAGLIARE', "Torni a destra solo con spazio sufficiente.",
  "Falso. Rientri a destra appena possibile, ma senza tagliare la strada a chi hai sorpassato. Prima controlli nello specchietto.", S('rientro'), None),
 (M + '4', "Chi viene sorpassato deve agevolare il sorpasso e non accelerare", 'CHI È SORPASSATO NON ACCELERA', "Gli rendi la manovra più facile.",
  "Vero. Se qualcuno ti sorpassa, non acceleri e gli lasci fare la manovra.", S('sinistra'), 'Chi viene sorpassato'),
 (CV + '6', "Chi viene sorpassato ha l'obbligo di ridurre sempre la velocità", 'NON SEMPRE RALLENTARE', "L'obbligo è non accelerare.",
  "Falso. Quel sempre lo rende falso. L'obbligo è non accelerare, non rallentare in ogni caso.", S('sinistra'), None),
 (CV + '4', "Chi viene sorpassato deve portarsi al centro della carreggiata per evitare sorpassi in scia", 'RESTA A DESTRA', "Al centro chiudi la strada a chi sorpassa.",
  "Falso. Chi viene sorpassato resta il più possibile vicino al margine destro, non al centro.", S('sinistra'), None),
 (SP + '0', "Il sorpasso è vietato vicino alle curve, sulle strade a due corsie a doppio senso", 'IN CURVA NO', "Non vedi chi arriva di fronte.",
  "Vero. Su una strada a due corsie a doppio senso, vicino alle curve non si sorpassa.", S('frontale'), 'Quando è vietato'),
 (SP + '3', "Il sorpasso in curva è consentito se la strada ha due carreggiate separate con almeno due corsie per senso", 'CARREGGIATE SEPARATE: SÌ', "Nessuno arriva di fronte.",
  "Vero. Con due carreggiate separate e almeno due corsie per senso, nessuno arriva di fronte: in curva si può sorpassare.", S('autostrada'), None),
 (SP + '19', "È vietato sorpassare se bisogna oltrepassare la striscia bianca continua, semplice o doppia", 'LA CONTINUA NON SI SUPERA', "Mai, né semplice né doppia.",
  "Vero. La striscia continua non si oltrepassa. Se per sorpassare devi superarla, non sorpassi.", S('continua'), None),
 (SP + '47', "Il sorpasso è vietato se si deve superare la linea tratteggiata", 'LA TRATTEGGIATA SI PUÒ SUPERARE', "È quella che lo permette.",
  "Falso. La linea tratteggiata si può superare. È proprio la linea che permette il sorpasso, se ci sono le condizioni.", S('sinistra'), None),
 (SP + '16', "È vietato sorpassare un veicolo fermo alle strisce pedonali per far attraversare i pedoni", 'FERMO PER I PEDONI: NO', "Dietro di lui c'è qualcuno che attraversa.",
  "Vero. Se un veicolo si è fermato alle strisce per far passare i pedoni, non lo sorpassi.", S('continua'), None),
 (SP + '39', None, 'NEI SENSI UNICI SI PUÒ', "Nessuno arriva di fronte.",
  "Falso. Nelle strade a senso unico il sorpasso non è vietato.", S('autostrada'), None),
 (V + '6', None, "L'AUTOBUS SI PUÒ SORPASSARE", "Non esiste un divieto per gli autobus di linea.",
  "Falso. Non c'è un divieto di sorpassare gli autobus di linea. Valgono le regole normali del sorpasso.", S('sinistra'), None),
 (SP + '40', None, 'LA POLIZIA SI PUÒ SORPASSARE', "Se non è in servizio di emergenza.",
  "Falso. Un'auto della polizia si può sorpassare, se non è in servizio di emergenza.", S('sinistra'), None),
 (TR + '1', "Il sorpasso si deve fare a destra se chi ci precede ha segnalato che vuole svoltare a sinistra", 'A DESTRA SE LUI GIRA A SINISTRA', "Si è spostato a sinistra: passi a destra.",
  "Vero. Se chi ti precede ha messo la freccia a sinistra per svoltare, lo superi a destra.", S('destra', 'FRECCIA A SINISTRA'), 'A destra: quando sì'),
 (TR + '7', None, 'A DESTRA, A VOLTE, SÌ', "Quel sempre è la trappola.",
  "Falso. Di norma si sorpassa a sinistra, ma ci sono casi in cui si deve sorpassare a destra, come quello di prima.", S('destra'), None),
 (TR + '8', "In autostrada, di norma, si può sorpassare a destra", 'IN AUTOSTRADA A SINISTRA', "La regola resta la sinistra.",
  "Falso. Anche in autostrada di norma si sorpassa a sinistra.", S('autostrada'), None),
 (DS + '3', "Questo segnale vieta di sorpassare gli autocarri", 'DIVIETO DI SORPASSO', "Vieta di sorpassare i veicoli a motore.",
  "Vero. Con il divieto di sorpasso non superi i veicoli a motore, e un autocarro è un veicolo a motore.", 'divieto_sorpasso', 'Il cartello del divieto'),
 (DS + '25', "Con questo segnale è vietato sorpassare qualsiasi veicolo", 'NON TUTTI I VEICOLI', "Bici, moto e ciclomotori a due ruote sì.",
  "Falso. Non vale per qualsiasi veicolo. Le biciclette, per esempio, si possono sorpassare.", 'divieto_sorpasso', None),
 (DS + '0', "Questo segnale permette a un'autovettura di sorpassare una moto", 'LA MOTO SI PUÒ SUPERARE', "Il divieto non vale per motocicli e ciclomotori a due ruote.",
  "Vero. Ecco la risposta all'inizio del video. Con il divieto di sorpasso puoi superare una moto, perché il divieto non vale per motocicli e ciclomotori a due ruote. Sempre senza superare la linea continua.", 'divieto_sorpasso', None),
 (FD + '1', "Dopo questo segnale, è vietato sorpassare se si deve oltrepassare la striscia continua", 'FINE DIVIETO, MA LA CONTINUA RESTA', "Il divieto finisce, la linea continua no.",
  "Vero. È la fine del divieto di sorpasso. Ma se c'è la striscia continua, non la puoi superare lo stesso.", 'fine_divieto_sorpasso', None),
]
nz = lambda t: ''.join(ch for ch in t.lower().replace("e'", 'è').replace('’', "'") if ch.isalnum())
dom = []
for n, (fonte, vq, nome, spiega, vr, fig, cap) in enumerate(Q, 1):
    c, s, i = fonte.rsplit('/', 2)[0], fonte.rsplit('/', 2)[1], fonte.rsplit('/', 2)[2]
    rec = DB[c][s][int(i)]; giusta = bool(rec['a']); testo = rec['q'].strip()
    assert vr.startswith('Vero' if giusta else 'Falso'), (fonte, giusta)
    testo_v = testo.replace('Il segnale raffigurato', 'Questo segnale').replace('In presenza del segnale raffigurato', 'Con questo segnale')
    q = {'segnale': fig if isinstance(fig, str) else None, 'testo': testo_v, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {(vq or testo_v).rstrip('.')}.",
         'giusta': giusta, 'nome': nome, 'spiega': spiega, 'voce_r': vr,
         'confronto': ['divieto_sorpasso', 'DIVIETO DI SORPASSO'] if fig == 'fine_divieto_sorpasso' else None, 'fonte': fonte, 'testo_ufficiale': testo}
    if isinstance(fig, dict): q['figura'] = fig
    if cap: q['capitolo'] = cap
    dom.append(q)
assert len(dom) == 30, len(dom)
quiz = {'titolo': 'QUIZ PATENTE 2026', 'sottotitolo': '30 domande sul sorpasso', 'capitolo_intro': 'La domanda della moto e la sfida', 'segnali_intro': [['divieto_sorpasso', None]],
        'intro': "C'è il divieto di sorpasso, e davanti a te c'è una moto. La puoi superare? Tieni a mente la tua risposta: la scopri in questo video. "
                 "Trenta domande sul sorpasso, prese dai quiz ministeriali della patente. Come all'esame, puoi sbagliarne al massimo tre. Conta i tuoi errori.",
        'outro': "Ricapitoliamo. Prima di sorpassare controlli davanti, dietro e chi arriva di fronte. Si sorpassa a sinistra, con la freccia, e si rientra senza tagliare la strada. "
                 "La linea continua non si supera mai. E con il divieto di sorpasso, la moto la puoi superare. Quanti errori hai fatto? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-10_0700.json', 'w'), ensure_ascii=False, indent=1)
print(len(dom), 'domande ok')
