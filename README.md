# Ricerca ASMR per MichASMR

Ogni giorno, per 90 giorni dall’8 dicembre 2026, questo archivio legge i contatori pubblici di YouTube di 51 canali ASMR e aggiorna la pagina con i risultati, in italiano e spagnolo:
https://mattiadambrosio97-rgb.github.io/michasmr-ricerca-asmr/

- `canali.csv`: i canali, con mercato e gruppo.
- `fotografia.py`: legge views, like e commenti di ogni video e il formato (lunghi, short, live) dalle playlist di YouTube.
- `analisi.py`: analisi dei video degli ultimi 12 mesi (formati, giorni e ore di uscita, views mediane, like e commenti, titoli, tag, descrizioni, temi e roleplay); scrive `dati/analisi.json`.
- `genera_pagina.py`: crea `docs/index.html` e `docs/dati.json`.
- `fattori-durata.csv`: fattori per fascia di durata dei video lunghi, usati nella stima dei guadagni.
- `rpm.csv`: RPM in euro per mercato in tre scenari (basso, medio, alto), con fonte e affidabilità in italiano e spagnolo; senza questo file la pagina non mostra le stime dei guadagni.
- `dati/`: contatori di ogni giorno, metadati dei video, dati dei canali e registro delle letture.
