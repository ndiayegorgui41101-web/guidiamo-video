# Copione "Autostrada: entrare, stare in corsia, uscire" (24/12/2026)
# L(testo, visivo, pausa, ev): visivo None | ("titolo",parola) | ("num",grande,piccolo) | ("domanda",frase,chiave[,figura])
#   | ("risposta","VERO"/"FALSO") | ("timbro","SBAGLIATO"/"GIUSTO"); ev = nome del momento usato da traffico.py
# Tutte le domande sono della banca dati ministeriale (testo esatto).
R = []
def L(t, v=None, pausa=0.3, ev=None): R.append({"t": t, "v": v, "p": pausa, "ev": ev})

# 1. ENTRARE
L("Guarda la macchina rossa. Sta entrando in autostrada a cinquanta all'ora.", None, .25, "hook")
L("La corsia finisce, lei deve fermarsi, e adesso le tocca ripartire da zero con le altre che arrivano a centotrenta.", ("timbro","SBAGLIATO"), .3, "hook_ferma")
L("Tra poco la vedi entrare bene. Poi tocca a chi sta sempre al centro, a chi taglia per uscire, a chi torna indietro in retromarcia e a chi usa l'emergenza in coda.")
L("Alla fine ci sono cinque domande vere del ministero, e sulla numero quattro ci casca chi è gentile.")

L("Primo momento: entrare.", ("titolo","ENTRARE"), .3, "entra")
L("La corsia di accelerazione serve a prendere velocità. Metti la freccia a sinistra e accelera lì dentro, finché c'è spazio.", None, .3, "entra_freccia")
L("Intanto guarda lo specchietto e poi, con un'occhiata veloce, l'angolo cieco. Scegli il buco dietro a una macchina e davanti a un'altra.", None, .3, "entra_buco")
L("Quando sei veloce come loro, entri nella corsia di destra. Senza frenare e senza tagliare la strada a nessuno.", ("timbro","GIUSTO"), .4, "entra_ok")
L("Chi passa per primo? Prova con il quiz.", ("domanda","Sulle autostrade e sulle strade extraurbane principali il conducente che percorre la corsia di accelerazione deve dare la precedenza ai veicoli in circolazione sulle corsie di marcia","precedenza",40), .2, "q1")
L("Chi è sulla corsia di accelerazione deve dare la precedenza a chi è già sulle corsie di marcia. Vero o falso?", None, 2.6)
L("Vero. Se qualcuno si sposta a sinistra per farti entrare è gentile, ma la precedenza resta sua. Se il buco non c'è, rallenti tu.", ("risposta","VERO"), .5)

# 2. LE CORSIE
L("Secondo momento: sei dentro. In quale corsia stai?", ("titolo","TRE CORSIE"), .3, "corsie")
L("La macchina blu viaggia al centro. A destra non c'è nessuno, e lei resta lì per chilometri.", None, .3, "corsie_blu")
L("Così chi arriva da dietro ha una corsia in meno per superarla.", ("timbro","SBAGLIATO"), .3, "corsie_no")
L("La corsia per viaggiare è quella libera più a destra. Il centro e la sinistra ti servono per sorpassare.", None, .3, "corsie_destra")
L("Hai un camion davanti? Specchietto, freccia, passi al centro, lo superi. E quando lo vedi tutto nello specchietto, freccia a destra e rientri.", None, .3, "sorpasso")
L("E se quello lento è al centro, lo superi da destra?", ("domanda","In autostrada si può sorpassare indifferentemente a destra e a sinistra","indifferentemente"), .2, "q2")
L("In autostrada puoi sorpassare indifferentemente a destra e a sinistra. Vero o falso?", None, 2.6)
L("Falso. Anche in autostrada il sorpasso, di norma, si fa a sinistra.", ("risposta","FALSO"), .5)

# 3. USCIRE
L("Terzo momento: la tua uscita.", ("titolo","USCIRE"), .3, "esci")
L("Questa macchina se ne accorge tardi. È al centro, vede il cartello e taglia davanti al camion.", None, .3, "esci_taglia")
L("Il camion deve frenare per colpa sua.", ("timbro","SBAGLIATO"), .4, "esci_no")
L("Rifacciamolo. Ti sposti per tempo nella corsia di destra. Poi freccia a destra, ed entri nella corsia di decelerazione appena comincia.", None, .3, "esci2")
L("Il piede sul freno lo metti qui dentro. Se rallenti prima, quando sei ancora sulla corsia di marcia, chi ti segue ti arriva addosso.", ("timbro","GIUSTO"), .4, "esci2_ok")
L("Quella corsia però è lunga. Puoi entrarci anche a metà?", ("domanda","Sulle autostrade e sulle strade extraurbane principali, per uscire dalla carreggiata il conducente può immettersi nella corsia di decelerazione anche nel tratto successivo al suo inizio","successivo"), .2, "q3")
L("Per uscire puoi immetterti nella corsia di decelerazione anche nel tratto dopo il suo inizio. Vero o falso?", None, 2.6)
L("Falso. Ci entri dal suo inizio, così hai tutta la lunghezza per frenare con calma.", ("risposta","FALSO"), .5)

# 4. USCITA PERSA
L("Quarto momento: l'uscita l'hai persa.", ("titolo","USCITA PERSA"), .3, "persa")
L("La rossa si ferma sull'emergenza e torna indietro in retromarcia. Sono solo cinquanta metri, pensa.", None, .3, "persa_retro")
L("È vietato, anche sulla corsia di emergenza. E chi in autostrada inverte la marcia o va contromano rischia la revoca della patente.", ("timbro","SBAGLIATO"), .4, "persa_no")
L("Cosa fai allora? Tiri dritto, esci alla prossima e torni indietro da lì. Perdi qualche minuto.", ("timbro","GIUSTO"), .4, "persa_ok")
L("Vediamo se il quiz ti lascia una scappatoia.", ("domanda","Sulle carreggiate, sulle rampe e sugli svincoli di autostrade e strade extraurbane principali il conducente può invertire il senso di marcia in casi di particolare emergenza","emergenza"), .2, "q4")
L("In casi di particolare emergenza puoi invertire il senso di marcia, anche su rampe e svincoli. Vero o falso?", None, 2.6)
L("Falso. La parola emergenza ti fa venire voglia di dire vero, ma qui non c'è nessuna eccezione per te.", ("risposta","FALSO"), .5)

# 5. CODA
L("Quinto momento: la coda.", ("titolo","LA CODA"), .3, "coda")
L("Tutti fermi, e uno passa sulla corsia di emergenza per arrivare prima.", None, .3, "coda_furbo")
L("Quella corsia deve restare libera per ambulanze e soccorsi. Se la usi senza motivo perdi punti, e possono sospenderti la patente.", ("timbro","SBAGLIATO"), .4, "coda_no")
L("Un caso in cui puoi usarla con la coda c'è, e in pochi lo sanno.", ("domanda","In caso di ingorgo il conducente può transitare sulla corsia per la sosta di emergenza solo per uscire dall'autostrada, a partire dal cartello di preavviso di uscita posto a 500 metri dallo svincolo","500"), .2, "q5")
L("Con l'ingorgo puoi passare sull'emergenza solo per uscire, a partire dal cartello dei cinquecento metri. Vero o falso?", None, 2.8)
L("Vero. Dal cartello dei cinquecento metri in poi, e solo se esci davvero lì.", ("risposta","VERO"), .5)

# PROVA
L("Adesso tocca a te: cinque domande, rispondi prima del timbro.", ("titolo","PROVA"), .3, "prova")
L("Numero uno.", ("domanda","La corsia di accelerazione può essere utilizzata per il sorpasso","sorpasso"), .15)
L("La corsia di accelerazione si può usare per sorpassare. Vero o falso?", None, 2.8)
L("Falso. Serve per entrare, e sorpassare lì è vietato.", ("risposta","FALSO"), .4)
L("Numero due.", ("domanda","Il limite di velocità sulle autostrade per coloro che hanno conseguito la patente da meno di 3 anni è di 100 km/h","100"), .15)
L("Hai la patente da meno di tre anni: in autostrada il tuo limite è cento. Vero o falso?", None, 2.8)
L("Vero. Cento all'ora, anche dove gli altri possono fare centotrenta.", ("risposta","VERO"), .4)
L("Numero tre.", ("domanda","Sulle autostrade e sulle strade extraurbane principali se il traffico non è intenso il conducente non ha l'obbligo di servirsi degli indicatori di direzione per segnalare il cambiamento di corsia","non"), .15)
L("Se c'è poco traffico puoi cambiare corsia senza freccia. Vero o falso?", None, 2.8)
L("Falso. La freccia la metti sempre, anche se dietro non vedi nessuno.", ("risposta","FALSO"), .4)
L("Numero quattro, quella dei gentili.", ("domanda","Qualora il conducente veda un automobilista fermo per avaria del veicolo in autostrada, se lo ha superato può retrocedere con prudenza per soccorrerlo","retrocedere"), .15)
L("Vedi uno in panne, ma l'hai già superato: puoi tornare indietro con prudenza per aiutarlo. Vero o falso?", None, 2.8)
L("Falso. La retromarcia è vietata anche se la fai per aiutare qualcuno.", ("risposta","FALSO"), .4)
L("Ultima.", ("domanda","La fermata è vietata lungo le autostrade, anche in caso di emergenza","emergenza"), .15)
L("Fermarsi in autostrada è vietato anche in caso di emergenza. Vero o falso?", None, 2.8)
L("Falso. Se la macchina si guasta o qualcuno sta male, ti puoi fermare sulla corsia di emergenza.", ("risposta","FALSO"), .5)

L("Ripassiamo mentre la rossa torna a casa.", ("titolo","RIPASSO"), .3, "ripasso")
L("Prendi velocità nella corsia di accelerazione e dai la precedenza. Viaggia a destra e sorpassa a sinistra. Per uscire spostati prima, e frena nella corsia di decelerazione. Se perdi l'uscita, vai alla prossima.")
L("Quante ne hai prese su cinque? Scrivilo nei commenti, e dimmi qual è il momento dell'autostrada che ti fa più paura: il prossimo video può partire da lì.", None, 1.0)
