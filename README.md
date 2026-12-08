# Ricerca ASMR per MichASMR

Ogni giorno, per 90 giorni dall’8 dicembre 2026, questo archivio legge i contatori pubblici di YouTube di 51 canali ASMR e aggiorna la pagina con i risultati, in italiano e spagnolo:
https://mattiadambrosio97-rgb.github.io/michasmr-ricerca-asmr/

- `canali.csv`: i canali, con mercato e gruppo.
- `fotografia.py`: legge views, like e commenti di ogni video e il formato (lunghi, short, live) dalle playlist di YouTube.
- `genera_pagina.py`: crea `docs/index.html` e `docs/dati.json`.
- `dati/`: contatori di ogni giorno, metadati dei video, dati dei canali e registro delle letture.
