# Guidiamo — regole apprese (video lunghi)

Questo file è il "cervello" che migliora da solo. Il giro giornaliero lo legge PRIMA di fare qualsiasi cosa e lo aggiorna quando i dati lo giustificano.
Ogni regola ha: data, prova (quali video e numeri), stato (ipotesi / confermata). Una regola diventa "confermata" solo con almeno 3 video a favore.
Non si toccano mai le regole di sicurezza: zero errori sul Codice della Strada, fonti ufficiali, auto nelle corsie, controllo collisioni, niente numeri inventati.

## Regole di partenza (28/11/2026, da ricerca e scelte di Khadim)
- [confermata - Khadim] Miniature delle manovre: vista dall'alto, mai prospettiva 3/4; massimo 2–3 parole in etichetta rossa con testo grande; logo piccolo in basso a sinistra.
- [confermata - Khadim] 2 video lunghi al giorno: 12:00 e 18:00.
- [confermata - Khadim, 30/11] DURATA: minimo assoluto 8:00, obiettivo 8-12 minuti. Misura con ffprobe prima di pubblicare: se un video dura meno di 8:00 NON si pubblica, si allunga il contenuto (più domande, più esempi, più casi), mai rallentando la voce o aggiungendo pause vuote.
- [ipotesi - ricerca 28/11] I video "tutto in uno" (60/100 segnali, simulazione completa d'esame) battono di molto la media dei canali (fino a 58x).
- [ipotesi - ricerca 28/11] Codice della Strada e multe sono il tema più caldo per i patentati (464K in un mese per "multe in rotatoria").
- [ipotesi - ricerca 28/11] Titoli con parola chiave all'inizio e anno 2026 per quiz/esame/codice.

## Dati dei nostri video (aggiornato 29/11)
- 1 solo video lungo online (Parcheggio a S, 29/11 ore 12): troppo presto per i numeri. yt-dlp da qui viene bloccato da YouTube ("Sign in to confirm you're not a bot") per like e commenti: per ora solo le views dalla lista del canale.
- Nessun formato ha ancora 2 video a 7 giorni: pesi_formati restano neutri (1.0).

## Richieste di Khadim da fare (hanno la precedenza sulle idee del giorno)
- [30/11] "Tutti i parcheggi spiegati in 10 minuti" (titolo esatto), slot 18:00 del primo giorno libero, 9:30-10:30 minuti. Dettagli in archivio_lunghi.json -> richieste_khadim. Quando e' pubblicato, segna la richiesta come fatta.

## Esperimenti in corso
- [29/11] 30/11 ore 12 (quiz precedenza): hook "sfida d'esame" (30 domande, max 3 errori) contro hook a domanda generica. Esito a 7 giorni (7/12).
- [29/11] 30/11 ore 18 (limiti di velocità): formato "spiegato" (schede regola + domande dei quiz) contro quiz puro. Esito a 7 giorni (7/12).
- Nota (29/11): Zed Driving School fa successo con tutorial di ~2 minuti, MA Khadim ha deciso che i video lunghi di Guidiamo durano almeno 8 minuti: NON provare video corti. L'esperimento sulla durata si fa solo dentro 8-12 minuti.
- [Khadim, 29/11] Nel pettine in avanti l'auto taglia la curva: in avanti serve un posto libero accanto o partire molto larghi; nel video si dice chiaramente.
(un esperimento per video: una sola variabile cambiata rispetto alla scelta "di base"; esito a 7 giorni rispetto alla mediana dei nostri video dello stesso formato)

## Registro dei miglioramenti al codice
- 30/11/2026: voce.py salta i testi vuoti (le schede "spiega" hanno voce_r vuota e Lumenon rispondeva 400). I video del 30/11 rifatti con la voce (chiave arrivata da Khadim) e pubblicati il pomeriggio stesso: quiz precedenza alle 16:00 invece delle 12:00, limiti alle 18:00.
- 29/11/2026 (giro serale): fonte delle domande = banca dati dei quiz ministeriali patente B (repo pubblico Ed0ardo/QuizPatenteB, quizPatenteB2023.json, 7139 domande con V/F per argomento e figura): niente più domande scritte a mano. lungo_quiz_cartelli.py: testo che si adatta al riquadro (niente più testi fuori dal pannello), schede "spiega" senza timer per i video spiegati, capitoli con --tempi, contatore domande che salta le schede, file audio temporanei legati all'uscita (due render in parallelo si rompevano a vicenda: ffmpeg "broken pipe"). Nuovo descrizione.py (capitoli dai tempi veri, controllo regole YouTube). miniature.py: gruppi 'precedenza' e 'limiti' e scelta del gruppo da riga di comando. titoli.py: "limiti di velocità/autovelox" ora riconosciute come parola chiave. Audio: nuovo normalizza() (guadagno misurato + limitatore): loudnorm restava a -16/-17 LUFS, ora -14,4/-14,5. Intro: il riquadro del titolo si allarga se il titolo è lungo (prima usciva dal giallo).
- 29/11/2026: nuovo generatore lungo_parcheggi_tutti.py (6 manovre: S, pettine retro/avanti, spina di pesce, uscite), con ricerca automatica di traiettorie senza urti; voce.py ora chiede le voci a gruppi di 15 (Lumenon rifiuta oltre 20 task in coda).
- 28/11/2026: prima versione (generatori parcheggio a S e quiz, libreria 21 segnali, miniature, ricerca idee con pesi, controllo titoli).
