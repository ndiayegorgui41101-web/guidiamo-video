"""Costruisce quiz_2026-12-05_1800.json (quiz finale della rotatoria, 12 domande ministeriali) e controlla V/F sulla banca dati.
Uso: python3 quiz_2026-12-05_1800_build.py /tmp/qdb/q.json"""
import json, sys
DB = json.load(open(sys.argv[1]))
NUM = ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove', 'dieci', 'undici', 'dodici']
ROT = {'tipo': 'rotatoria'}; ROT_D = {'tipo': 'rotatoria', 'variante': 'destra', 'etichetta': 'NESSUN DARE PRECEDENZA'}
Q = [
 ('segnali-obbligo/rotatoria/0', 'rotatoria', "Il segnale raffigurato presegnala un incrocio regolato con circolazione rotatoria", None,
  'ROTATORIA', "Segnale di obbligo: incrocio con circolazione rotatoria.",
  "Vero. È il segnale rotatoria: ti avvisa che stai arrivando a un incrocio con circolazione rotatoria.", None),
 ('segnali-obbligo/rotatoria/14', 'rotatoria', "Il segnale raffigurato prescrive un obbligo di ROTATORIA solo per le autovetture", None,
  'VALE PER TUTTI', "Nessuna eccezione per tipo di veicolo.",
  "Falso. Il segnale vale per tutti i veicoli, non solo per le autovetture.", None),
 ('segnali-obbligo/rotatoria/11', 'rotatoria', "Il segnale raffigurato è collocato sulla colonnina luminosa posta al centro di una rotatoria", None,
  'SI METTE PRIMA DELL\'INGRESSO', "Va prima dello sbocco nella rotatoria.",
  "Falso. Il segnale si trova prima dello sbocco nell'area con circolazione rotatoria, non sulla colonnina al centro.", None),
 ('norme-di-circolazione/obbligo-precedenza/7', 'rotatoria', "È obbligatorio dare la precedenza a destra e a sinistra in presenza del segnale ROTATORIA",
  "È obbligatorio dare la precedenza a destra e a sinistra in presenza del segnale rotatoria",
  'DA SOLO NON BASTA', "La precedenza la decide il dare precedenza, se c'è.",
  "Falso. Il segnale rotatoria, da solo, non impone di dare la precedenza a destra e a sinistra.", None),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/0', 'precedenza', "Giungendo ad un incrocio in cui la circolazione è regolata con rotatoria, bisogna dare la precedenza ai veicoli provenienti da sinistra, solo se vi è il segnale DARE PRECEDENZA",
  "Arrivando a una rotatoria, bisogna dare la precedenza ai veicoli provenienti da sinistra, solo se c'è il segnale dare precedenza",
  'SOLO CON IL DARE PRECEDENZA', "Con il triangolo passa chi è già nell'anello.",
  "Vero. Precedenza a chi arriva da sinistra, cioè a chi è già nell'anello, solo se c'è il segnale dare precedenza.", None),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/1', None, "Negli incroci regolati con circolazione rotatoria, in assenza di specifico segnale, vale la regola generale di dare la precedenza a destra", None,
  'PRECEDENZA A DESTRA', "Senza cartello passa chi entra: arriva da destra.",
  "Vero. Senza un segnale specifico vale la regola generale: precedenza a destra. E per chi è nell'anello, chi entra arriva da destra.", ROT_D),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/8', None, "Per immettersi in un incrocio, regolato con circolazione rotatoria, bisogna dare sempre la precedenza ai veicoli già circolanti all'interno della rotatoria",
  "Per entrare in una rotatoria bisogna dare sempre la precedenza ai veicoli che circolano già all'interno",
  'SEMPRE? NO', "Solo se c'è il segnale dare precedenza.",
  "Falso. È la trappola più famosa. Sempre no: solo se all'ingresso c'è il dare precedenza.", ROT),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/7', None, "Giungendo ad un incrocio in cui la circolazione è regolata con rotatoria, è obbligatorio dare la precedenza ai veicoli provenienti da sinistra",
  "Arrivando a una rotatoria è obbligatorio dare la precedenza ai veicoli provenienti da sinistra",
  'DIPENDE DAL CARTELLO', "Senza dare precedenza vale la destra.",
  "Falso. Detto così è sbagliato: la precedenza a sinistra c'è solo con il segnale dare precedenza.", ROT),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/6', 'precedenza', "In presenza del segnale DARE PRECEDENZA, se occorre arrestarsi, bisogna che ciò avvenga in corrispondenza della striscia trasversale, formata da una serie di triangoli bianchi",
  "Con il segnale dare precedenza, se bisogna fermarsi, ci si ferma sulla striscia trasversale formata da una serie di triangoli bianchi",
  'SULLA STRISCIA A TRIANGOLI', "Non oltre: lì ti fermi se serve.",
  "Vero. Se devi fermarti, lo fai sulla striscia di triangoli bianchi.", None),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/9', None, "In un incrocio regolato con circolazione rotatoria, i veicoli circolanti nell'anello possono effettuare manovre di retromarcia",
  "In una rotatoria, i veicoli che circolano nell'anello possono fare retromarcia",
  'RETROMARCIA: NO', "Uscita mancata? Fai un altro giro.",
  "Falso. Nell'anello niente retromarcia. Se hai mancato l'uscita, fai un altro giro.", ROT),
 ('norme-di-circolazione/incroci-circolazione-rotatoria/4', None, "Giungendo ad un incrocio, regolato con circolazione rotatoria, prima di immettersi è opportuno moderare la velocità ed usare la massima prudenza, controllando nel contempo il comportamento degli altri utenti",
  "Arrivando a una rotatoria, prima di entrare è opportuno moderare la velocità e usare la massima prudenza, controllando il comportamento degli altri",
  'RALLENTA E GUARDA', "Prima di entrare, controlla cosa fanno gli altri.",
  "Vero. Prima di entrare si rallenta e si guarda bene cosa fanno gli altri.", ROT),
 ('luci-dispositivi-acustici/utilizzo-degli-indicatori-direzione/2', None, "Si devono usare gli indicatori di direzione ogni volta che si deve effettuare una manovra di svolta", None,
  'OGNI SVOLTA = FRECCIA', "Anche quando esci dalla rotatoria.",
  "Vero. Ogni svolta si segnala con la freccia. Anche l'uscita dalla rotatoria.", {'tipo': 'rotatoria', 'etichetta': 'FRECCIA A DESTRA PER USCIRE'}),
]
dom = []
for n, (fonte, seg, testo, vq, nome, spiega, vr, fig) in enumerate(Q, 1):
    c, s, i = fonte.split('/'); rec = DB[c][s][int(i)]; giusta = bool(rec['a'])
    assert vr.startswith('Vero' if giusta else 'Falso'), fonte
    nz = lambda t: ''.join(ch for ch in t.lower().replace("e'", 'è') if ch.isalnum())
    assert nz(rec['q']) == nz(testo), (fonte, rec['q'])
    q = {'segnale': seg, 'testo': testo, 'voce_q': f"Domanda {NUM[n]}. Vero o falso? {vq or testo}.", 'giusta': giusta, 'nome': nome,
         'spiega': spiega, 'voce_r': vr, 'confronto': None, 'fonte': fonte}
    if fig: q['figura'] = fig
    dom.append(q)
quiz = {'titolo': 'QUIZ ROTATORIA', 'capitolo_intro': 'Quiz finale: 12 domande ministeriali', 'sottotitolo': '12 domande dei quiz ministeriali', 'segnali_intro': [['rotatoria', None], ['precedenza', None]],
        'intro': "Dodici domande. Quattro secondi per ognuna. Conta i tuoi errori.",
        'outro': "Ricorda: con il dare precedenza passa chi è nell'anello. Senza, precedenza a destra. Freccia a destra per uscire, e mai la retromarcia. "
                 "Quante ne hai indovinate? Scrivilo nei commenti.",
        'domande': dom}
json.dump(quiz, open('quiz_2026-12-05_1800.json', 'w'), ensure_ascii=False, indent=1)
print(len(dom), 'domande ok')
