# Astra: prezzi di consenso e notizie

Solo osservazione: nessun ordine, nessuna chiave, nessun segnale.
Non modifica V1, V2 o V3.4.

    python -m astra.run          # un ciclo
    python -m astra.run --loop   # ogni 5 minuti, finche' il processo resta acceso

- **Prezzi**: mediana di Kraken, Coinbase (USD) e Binance (USDT). Servono almeno due
  fonti entro lo 0,5% dalla mediana, altrimenti la coppia risulta SOSPESA.
- **Notizie**: feed di Federal Reserve, BCE, SEC, CoinDesk, Cointelegraph.
- **Reazioni**: variazione a 15m, 1h e 4h rispetto al prezzo prima della notizia,
  confrontata con il movimento tipico delle 24 ore precedenti. Non dimostra che la
  notizia sia la causa.

Risultati in `data/astra/`: `status.json`, `news.jsonl`, `reactions.jsonl`.

Limiti: interroga le fonti a intervalli (non usa WebSocket); la soglia dello 0,5%
e' provvisoria; `--loop` non basta per il 24/7 senza un server che lo riavvii.

## Raccolta programmata

Il workflow `astra-collect.yml` parte dopo ogni `Controllo Segnale Crypto` (avviato circa ogni 15
minuti dall'esterno), con l'orario di GitHub come riserva. Esegue un ciclo e salva i file sul
ramo `astra-data`. GitHub puo' ritardare o saltare esecuzioni: non e' tempo reale.
