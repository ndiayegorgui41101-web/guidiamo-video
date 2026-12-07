"""Costruisce quiz_2026-12-08_0700.json (quiz finale di "uscire da un parcheggio stretto", 14 domande ministeriali)
e controlla testo e V/F sulla banca dati ufficiale dei quiz patente B.
Uso: python3 quiz_2026-12-08_0700_build.py /tmp/qdb/q.json <dir figure di lungo_uscita_stretto.py --figure>"""
import json, os, sys
DB = json.load(open(sys.argv[1])); FIG = os.path.abspath(sys.argv[2]); CEN = json.load(open(os.path.join(FIG, 'centri.json')))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici', 'tredici', 'quattordici']
def img(nome, et=None): return {'tipo': 'immagine', 'file': os.path.join(FIG, nome + '.png'), 'centro': CEN[nome], 'zoom': 1.0, **({'etichetta': et} if et else {})}
ES, RP = 'esce_s', 'retro_pettine'
IM = 'norme-di-circolazione/immissione-flusso-della-circolazione/'
Q = [
 (IM + '0', "Il conducente che intende immettersi nel flusso della circolazione deve assicurarsi di poter effettuare la manovra senza creare pericolo o intralcio agli altri utenti della strada",
  "Chi vuole immettersi nel flusso della circolazione deve assicurarsi di poter fare la manovra senza creare pericolo o intralcio agli altri",
  'SENZA PERICOLO NÉ INTRALCIO', "Prima ti assicuri, poi parti.", "Vero. Prima di uscire ti assicuri di non creare pericolo o intralcio a nessuno.", img(ES)),
 (IM + '2', "Il conducente che intende immettersi nel flusso della circolazione deve azionare l'indicatore di direzione per segnalare con sufficiente anticipo l' intenzione di effettuare tale manovra",
  "Chi vuole immettersi nel flusso della circolazione deve azionare la freccia con sufficiente anticipo",
  'FRECCIA IN ANTICIPO', "Prima la freccia, poi la manovra.", "Vero. La freccia si mette con sufficiente anticipo, prima di muoversi.", img(ES, 'FRECCIA A SINISTRA')),
 (IM + '4', "Il conducente che intende immettersi nel flusso della circolazione può evitare di azionare l'indicatore di direzione se non sopraggiungono altri veicoli",
  "Chi vuole immettersi nel flusso della circolazione può non mettere la freccia, se non arriva nessuno",
  'LA FRECCIA SI METTE SEMPRE', "Anche se la strada sembra vuota.", "Falso. La freccia si mette sempre, anche se sembra che non arrivi nessuno.", img(ES)),
 (IM + '3', "Il conducente che intende immettersi nel flusso della circolazione deve dare la precedenza ai veicoli in transito", None,
  'PRECEDENZA A CHI PASSA', "Chi è già in strada passa prima.", "Vero. Chi esce dal parcheggio dà la precedenza a chi sta già passando.", img(ES)),
 (IM + '5', "Il conducente che intende immettersi nel flusso della circolazione deve dare la precedenza ai veicoli in transito solo in presenza di apposito segnale",
  "Chi vuole immettersi nel flusso della circolazione deve dare la precedenza ai veicoli in transito solo se c'è un apposito segnale",
  'SERVE UN CARTELLO? NO', "La precedenza si dà sempre.", "Falso. Non serve nessun cartello: la precedenza a chi passa si dà sempre.", img(ES)),
 (IM + '6', "Il conducente che si immette nel flusso della circolazione deve dare la precedenza ai veicoli in transito ad eccezione delle biciclette",
  "Chi si immette nel flusso della circolazione deve dare la precedenza ai veicoli in transito, tranne alle biciclette",
  'ANCHE ALLE BICI', "La bicicletta è un veicolo.", "Falso. La precedenza si dà anche alle biciclette.", img(ES)),
 ('norme-di-circolazione/partenza-margine-della-carreggiata/3', "Il conducente che parte dal margine della carreggiata e si immette nel flusso della circolazione deve accertarsi che la strada sia libera, guardando anche negli specchietti retrovisori",
  "Chi parte dal margine della carreggiata deve accertarsi che la strada sia libera, guardando anche negli specchietti",
  'GUARDA NEGLI SPECCHIETTI', "Prima di partire, controlla.", "Vero. Prima di partire controlli che la strada sia libera, anche negli specchietti.", img(ES)),
 ('norme-di-circolazione/Posizione-degli-specchi-retrovisori/8', "Prima di immettere il veicolo nel flusso della circolazione, è necessario controllare lo specchio retrovisore laterale sinistro nonché verificare con un controllo visivo diretto che la strada sia sufficientemente libera dietro e a fianco del veicolo",
  "Prima di immettersi nel flusso della circolazione bisogna controllare lo specchietto sinistro e anche guardare direttamente dietro e a fianco",
  "SPECCHIETTO + GIRATI", "Così copri l'angolo cieco.", "Vero. Specchietto sinistro e poi un'occhiata diretta: così vedi anche l'angolo cieco.", img(ES, 'ANGOLO CIECO')),
 ('norme-di-circolazione/partenza-margine-della-carreggiata/4', "Il conducente che parte dal margine della carreggiata e si immette nel flusso della circolazione può allacciare la cintura di sicurezza dopo avere concluso tale manovra",
  "Chi parte dal margine della carreggiata può allacciare la cintura dopo aver finito la manovra",
  'CINTURA PRIMA DI PARTIRE', "Si allaccia prima, non dopo.", "Falso. La cintura si allaccia prima di partire, non a manovra finita.", img(ES)),
 ('norme-di-circolazione/obbligo-precedenza/3', "E' obbligatorio dare la precedenza a tutti i veicoli quando si effettua la retromarcia",
  "È obbligatorio dare la precedenza a tutti i veicoli quando si fa la retromarcia",
  'IN RETRO: PRECEDENZA A TUTTI', "Da destra e da sinistra.", "Vero. In retromarcia dai la precedenza a tutti.", img(RP)),
 ('luci-dispositivi-acustici/necessita-utilizzo-indicatori-direzione/4', "L’uso degli indicatori di direzione è necessario quando si effettuano manovre di retromarcia",
  "L'uso della freccia è necessario quando si fa retromarcia",
  'FRECCIA ANCHE IN RETRO', "Gli altri devono capire cosa fai.", "Vero. La freccia serve anche in retromarcia.", img(RP)),
 ('norme-di-circolazione/utilizzo-specchi-retrovisori/18', "Durante una manovra di parcheggio in retromarcia, non è necessario utilizzare gli specchi retrovisori se il veicolo è dotato di sensori di parcheggio",
  "Durante un parcheggio in retromarcia, gli specchietti non servono se l'auto ha i sensori di parcheggio",
  'I SENSORI NON BASTANO', "Gli specchietti servono sempre.", "Falso. I sensori aiutano, ma gli specchietti si usano sempre.", img(RP)),
 ('norme-di-circolazione/proprieta-privata/5', "Uscendo con un veicolo da una proprietà privata, bisogna procedere lentamente, specie se in retromarcia", None,
  'PIANO, SOPRATTUTTO IN RETRO', "Vedi poco: vai a passo d'uomo.", "Vero. Si esce piano, soprattutto in retromarcia.", img(RP)),
 ('norme-di-circolazione/mancato-rispetto-delle-norme/0', "Il mancato rispetto delle norme prescritte per immettersi nel flusso della circolazione comporta, tra l'altro, la perdita di punti dalla patente",
  "Non rispettare le norme per immettersi nel flusso della circolazione comporta, tra l'altro, la perdita di punti dalla patente",
  'SI PERDONO PUNTI', "Non solo una multa.", "Vero. Oltre alla multa, si perdono punti dalla patente.", img(ES)),
]
dom = []
nz = lambda t: ''.join(ch for ch in t.lower().replace("e'", 'è').replace('’', "'") if ch.isalnum())
for n, (fonte, testo, vq, nome, spiega, vr, fig) in enumerate(Q, 1):
    c, s, i = fonte.split('/'); rec = DB[c][s][int(i)]; giusta = bool(rec['a'])
    assert vr.startswith('Vero' if giusta else 'Falso'), fonte
    assert nz(rec['q']) == nz(testo), (fonte, rec['q'])
    q = {'segnale': None, 'testo': testo, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {vq or testo}.", 'giusta': giusta, 'nome': nome,
         'spiega': spiega, 'voce_r': vr, 'confronto': None, 'fonte': fonte}
    if fig: q['figura'] = fig
    dom.append(q)
quiz = {'titolo': 'QUIZ: USCIRE DAL PARCHEGGIO', 'capitolo_intro': 'Quiz finale: 14 domande ministeriali', 'sottotitolo': '14 domande dei quiz ministeriali', 'segnali_intro': [],
        'intro': "Quattordici domande dei quiz ministeriali. Quattro secondi per ognuna. Conta i tuoi errori.",
        'outro': "Ricorda: freccia sempre, specchietti e angolo cieco, e precedenza a chi passa, anche alle bici. In retromarcia, precedenza a tutti, e piano. "
                 "Quante ne hai indovinate? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-08_0700.json', 'w'), ensure_ascii=False, indent=1)
print(len(dom), 'domande ok')
