# Guidiamo — regole apprese (video lunghi)

Questo file è il "cervello" che migliora da solo. Il giro giornaliero lo legge PRIMA di fare qualsiasi cosa e lo aggiorna quando i dati lo giustificano.
Ogni regola ha: data, prova (quali video e numeri), stato (ipotesi / confermata). Una regola diventa "confermata" solo con almeno 3 video a favore.
Non si toccano mai le regole di sicurezza: zero errori sul Codice della Strada, fonti ufficiali, auto nelle corsie, controllo collisioni, niente numeri inventati.

## Regole di partenza (28/11/2026, da ricerca e scelte di Khadim)
- [confermata - Khadim] Miniature delle manovre: vista dall'alto, mai prospettiva 3/4; massimo 2–3 parole in etichetta rossa con testo grande; logo piccolo in basso a sinistra.
- [confermata - Khadim] 2 video lunghi al giorno: 12:00 e 18:00. Durata 8–12 minuti.
- [ipotesi - ricerca 28/11] I video "tutto in uno" (60/100 segnali, simulazione completa d'esame) battono di molto la media dei canali (fino a 58x).
- [ipotesi - ricerca 28/11] Codice della Strada e multe sono il tema più caldo per i patentati (464K in un mese per "multe in rotatoria").
- [ipotesi - ricerca 28/11] Titoli con parola chiave all'inizio e anno 2026 per quiz/esame/codice.

## Esperimenti in corso
- Lezione da Zed Driving School (analisi 29/11): i successi sono tutorial orizzontali di ~2 minuti su UNA manovra; i video lunghi rendono meno. Da provare: manovre brevi 2-4 min contro video lunghi 6-10 min.
- [Khadim, 29/11] Nel pettine in avanti l'auto taglia la curva: in avanti serve un posto libero accanto o partire molto larghi; nel video si dice chiaramente.
(un esperimento per video: una sola variabile cambiata rispetto alla scelta "di base"; esito a 7 giorni rispetto alla mediana dei nostri video dello stesso formato)

## Registro dei miglioramenti al codice
- 29/11/2026: nuovo generatore lungo_parcheggi_tutti.py (6 manovre: S, pettine retro/avanti, spina di pesce, uscite), con ricerca automatica di traiettorie senza urti; voce.py ora chiede le voci a gruppi di 15 (Lumenon rifiuta oltre 20 task in coda).
- 28/11/2026: prima versione (generatori parcheggio a S e quiz, libreria 21 segnali, miniature, ricerca idee con pesi, controllo titoli).
