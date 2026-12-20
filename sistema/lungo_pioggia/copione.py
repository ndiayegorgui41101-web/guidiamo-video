# Copione "PIOGGIA" (lungo 21/12/2026) — ogni voce: (testo, visivo)
# visivo: None | ("titolo",parola) | ("num",grande,piccolo) | ("domanda",frase,parola_chiave[,img]) | ("risposta","VERO"/"FALSO")
R = []
def L(t, v=None, pausa=0.35): R.append({"t": t, "v": v, "p": pausa})
def Q(intro, testo, chiave, letta, ris, spieg, img=None, pensa=2.6):
    if intro: L(intro, ("domanda", testo, chiave) + ((img,) if img else ()))
    else: R.append(None)
    if not intro: R.pop(); L(letta, ("domanda", testo, chiave) + ((img,) if img else ()), pensa); L(spieg, ("risposta", ris)); return
    L(letta, None, pensa); L(spieg, ("risposta", ris))

L("Piove forte e sei in autostrada. Il limite è ancora centotrenta?", ("num","130?","in autostrada, con la pioggia"))
L("No. Con la pioggia scende a centodieci. E sulle strade extraurbane principali, da centodieci a novanta.", ("num","110","autostrada con la pioggia"))
L("Oggi ti faccio ventitré domande vere del quiz patente sulla pioggia: limiti, frenata, aquaplaning, luci e cartelli. Conta i tuoi errori, all'esame ne puoi fare al massimo tre.", ("num","23","domande vere del quiz"))

L("Partiamo dai limiti.", ("titolo","LIMITI"))
L("Lo dice l'articolo centoquarantadue del Codice della strada: in caso di precipitazioni di qualsiasi tipo, centodieci in autostrada e novanta sulle extraurbane principali.", ("num","110 · 90","autostrada · extraurbana principale"))
L("In città invece non cambia niente: resta cinquanta.", ("num","50","in città resta uguale"))
Q("Domanda numero uno.", "Salvo diversa segnalazione, il limite massimo di velocità consentito sulle autostrade è di 110 km/h in caso di pioggia", "110",
  "Salvo diversa segnalazione, in autostrada con la pioggia il limite è centodieci. Vero o falso?", "VERO",
  "Vera. Salvo diversa segnalazione vuol dire che un cartello può chiederti anche meno.")
Q("Numero due.", "Il limite massimo di velocità per un'autovettura in caso di precipitazioni atmosferiche su strade extraurbane principali è di 90 km/h", "90",
  "Con la pioggia, sulle extraurbane principali, l'auto non può superare i novanta. Vero o falso?", "VERO",
  "Vera. Precipitazioni atmosferiche vuol dire pioggia, ma anche neve o grandine.")
Q("Numero tre, attento.", "Il limite massimo di velocità sulle autostrade è di 120 km/h per autovettura con carrello appendice in caso di pioggia", "120",
  "Con il carrello appendice, in autostrada, quando piove, puoi andare a centoventi. Vero o falso?", "FALSO",
  "Falso. Con la pioggia i limiti scendono, non salgono. Se l'auto da sola si ferma a centodieci, con il carrello non può certo andare più forte.")
Q("Numero quattro.", "Si deve regolare la velocità in base alle condizioni del fondo stradale (presenza di buche, sconnessioni, fogliame bagnato.)", "fogliame",
  "Devi regolare la velocità in base al fondo stradale, per esempio con le foglie bagnate. Vero o falso?", "VERO",
  "Vera. Il limite è il massimo, non la velocità giusta. Con le foglie bagnate devi andare più piano anche se il cartello ti permette di più.")

L("Adesso la frenata, dove si sbaglia di più.", ("titolo","FRENATA"))
Q("Numero cinque.", "Lo spazio di frenatura aumenta se la strada è bagnata", "aumenta",
  "Lo spazio di frenatura aumenta se la strada è bagnata. Vero o falso?", "VERO",
  "Vera. Sul bagnato le gomme fanno meno presa, e per fermarti ti servono più metri.")
Q("Numero sei.", "La forza aderente aumenta se l'asfalto è bagnato", "aumenta",
  "La forza aderente aumenta se l'asfalto è bagnato. Vero o falso?", "FALSO",
  "Falso, è il contrario. L'acqua fa da strato tra la gomma e l'asfalto, e l'aderenza diminuisce.")
Q("Numero sette.", "La distanza di sicurezza deve essere di almeno 100 metri, in caso di forte pioggia", "100",
  "Con la pioggia forte, la distanza di sicurezza deve essere di almeno cento metri. Vero o falso?", "FALSO",
  "Falso. Il codice non fissa un numero di metri: la distanza deve essere abbastanza lunga da fermarti in tempo. Con la pioggia la devi aumentare, ma cento metri non c'entrano.")
Q("Numero otto.", "In caso di pioggia occorre frenare energicamente", "energicamente",
  "Quando piove bisogna frenare energicamente. Vero o falso?", "FALSO",
  "Falso. Una frenata brusca sul bagnato può bloccare le ruote e farti sbandare. Frena prima, e con dolcezza.")
Q("Numero nove.", "Su strada sdrucciolevole, per garantire le migliori condizioni di aderenza in frenata, è opportuno premere a fondo il pedale del freno", "fondo",
  "Su strada scivolosa conviene premere il freno a fondo. Vero o falso?", "FALSO",
  "Falso, per lo stesso motivo. Sulla strada scivolosa ogni comando va dato con gradualità.")
Q("Numero dieci.", "L'A.B.S. agisce anche quando l'asfalto è bagnato", "bagnato",
  "L'ABS funziona anche quando l'asfalto è bagnato. Vero o falso?", "VERO",
  "Vera. L'ABS evita che le ruote si blocchino anche sul bagnato. Ma non fa miracoli: la distanza di sicurezza va aumentata lo stesso.")

L("E ora la parola che spaventa tutti: aquaplaning.", ("titolo","AQUAPLANING"))
Q("Numero undici.", "Il fenomeno dell'aquaplaning fa scivolare le ruote sullo strato di acqua", "scivolare",
  "Con l'aquaplaning le ruote scivolano sullo strato d'acqua. Vero o falso?", "VERO",
  "Vera. La gomma non riesce più a spingere via l'acqua, ci sale sopra e perde il contatto con l'asfalto. Sterzo e freno non rispondono più.")
Q("Numero dodici.", "Il fenomeno dell'aquaplaning si verifica più facilmente a bassa velocità", "bassa",
  "L'aquaplaning succede più facilmente a bassa velocità. Vero o falso?", "FALSO",
  "Falso. Più vai forte, meno tempo ha la gomma per scaricare l'acqua. Anche per questo, con la pioggia, si va più piano.")
Q("Numero tredici.", "Il fenomeno dell'aquaplaning inizia a velocità più bassa se il pneumatico è molto consumato", "consumato",
  "Con le gomme molto consumate, l'aquaplaning comincia a una velocità più bassa. Vero o falso?", "VERO",
  "Vera. I solchi del battistrada sono i canali che portano via l'acqua. Se sono consumati, ne portano via di meno.")
Q("Numero quattordici.", "Il fenomeno dell'aquaplaning non dipende dallo spessore e dal disegno del battistrada", "dipende",
  "L'aquaplaning non dipende dallo spessore e dal disegno del battistrada. Vero o falso?", "FALSO",
  "Falso, ed è la stessa regola di prima detta al contrario: il battistrada conta eccome.")
Q("Numero quindici.", "Il fenomeno dell'aquaplaning si verifica più facilmente nei veicoli più leggeri", "leggeri",
  "L'aquaplaning si verifica più facilmente nei veicoli più leggeri. Vero o falso?", "VERO",
  "Vera. Un veicolo leggero schiaccia meno le gomme sull'asfalto, e sale sull'acqua prima.")
Q("Numero sedici.", "In caso di pioggia occorre passare velocemente sulle pozzanghere per evitare di rimanere impantanati", "velocemente",
  "Quando piove conviene passare veloce sulle pozzanghere, così non resti impantanato. Vero o falso?", "FALSO",
  "Falso. Sulle pozzanghere si passa piano, proprio per non finire in aquaplaning.")

L("Passiamo a luci e visibilità.", ("titolo","LUCI"))
Q("Numero diciassette.", "Durante la marcia, in caso di scarsa visibilità per condizioni atmosferiche (neve, pioggia, nebbia), è obbligatorio tenere accese le luci di posizione e quelle anabbaglianti", "anabbaglianti",
  "Con scarsa visibilità per pioggia, neve o nebbia, è obbligatorio tenere accesi posizione e anabbaglianti. Vero o falso?", "VERO",
  "Vera. E vale anche in città, di giorno, se piove e si vede poco.")
Q("Numero diciotto.", "Durante la marcia, in caso di pioggia intensa, oltre alle luci anabbaglianti bisogna tenere accesa la luce posteriore per nebbia, se il veicolo ne è dotato", "nebbia",
  "Con la pioggia intensa, oltre agli anabbaglianti, devi accendere la luce posteriore per nebbia, se ce l'hai. Vero o falso?", "VERO",
  "Vera, e questa sorprende molti. Il retronebbia non serve solo con la nebbia: con la pioggia intensa ti fa vedere da chi sta dietro.")
Q("Numero diciannove.", "In caso di pioggia occorre utilizzare, durante la marcia, la segnalazione luminosa di pericolo (quattro frecce lampeggianti simultaneamente)", "frecce",
  "Quando piove devi viaggiare con le quattro frecce accese. Vero o falso?", "FALSO",
  "Falso. Le quattro frecce sono per il veicolo fermo o per segnalare un pericolo, non per viaggiare sotto la pioggia.")
Q("Numero venti.", "Quando la strada è bagnata, se il veicolo che mi precede solleva dell'acqua che mi sporca il parabrezza, devo sorpassarlo immediatamente", "immediatamente",
  "Se chi ti precede ti schizza acqua sul parabrezza, devi sorpassarlo subito. Vero o falso?", "FALSO",
  "Falso. Lo sorpassi solo se puoi farlo in sicurezza. Altrimenti aumenti la distanza, e l'acqua smette di arrivarti addosso.")

L("Ultima parte: i cartelli.", ("titolo","CARTELLI"))
Q("Guarda questo cartello.", "In presenza del segnale raffigurato è necessario moderare la velocità ed evitare brusche frenate in caso di pioggia", "brusche",
  "È il cartello di strada sdrucciolevole. Quando piove devi rallentare ed evitare frenate brusche. Vero o falso?", "VERO",
  "Vera. La macchina che sbanda nel triangolo ti dice proprio questo: qui si scivola, e con la pioggia ancora di più.", img="img/24.png")
Q("Stesso cartello, altra domanda.", "In presenza del segnale raffigurato è necessario diminuire la distanza dal veicolo che ci precede, in caso di pioggia", "diminuire",
  "Con questo cartello, quando piove, devi diminuire la distanza da chi ti precede. Vero o falso?", "FALSO",
  "Falso. La distanza si aumenta, mai si diminuisce, quando la strada scivola.", img="img/24.png")
Q("E l'ultima. Questo è un pannello integrativo, quello che sta sotto al cartello.", "Il pannello raffigurato indica una zona dove piove spesso", "spesso",
  "Il pannello con la nuvola e la pioggia indica una zona dove piove spesso. Vero o falso?", "FALSO",
  "Falso. Ti dice che quel pericolo vale in caso di pioggia: per esempio, la strada diventa scivolosa quando piove.", img="img/139.png")

L("Ricapitolando, quando piove.", ("titolo","RIPASSO"))
L("Centodieci in autostrada, novanta sulle extraurbane principali, e in città resta cinquanta.", ("num","110 · 90 · 50","i limiti con la pioggia"))
L("Più distanza, frenate dolci, piano sulle pozzanghere, anabbaglianti accesi, e retronebbia con la pioggia intensa.")
L("Quante ne hai sbagliate su ventitré? Scrivilo nei commenti. E se vuoi il prossimo quiz su neve e ghiaccio, ce l'hai già: lo trovi sul canale. Iscriviti a Guidiamo.", None, 0.8)
