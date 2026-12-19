# V2.0 · Confronto con la V1 su dati futuri

[Conti virtuali e ultima scansione](https://github.com/Zhari97/Trading-bot-System-/tree/v2-paper) · [Esecuzioni automatiche](https://github.com/Zhari97/Trading-bot-System-/actions/workflows/paper-v2.yml) · [Protocollo iniziale](https://github.com/Zhari97/Trading-bot-System-/blob/5295390f6112b3e807459afbdfcc0a34a3730f65/shadow_v2/PROTOCOL.md)

La domanda è se una tendenza confermata su più intervalli aiuti a prevedere la direzione e a coprire i costi. Nella [prova precedente](../direction_study/README.md) la V1 ha previsto correttamente 199 movimenti su 427 a quattro ore. Il risultato era inferiore al riferimento casuale del 50,45%. Anche invertendo le direzioni la simulazione perdeva denaro.

**La V2 è un esperimento.** I due conti da 1.000 € sono simulati. La V1 continua ad alimentare la dashboard e conserva il suo [registro paper storico](https://github.com/Zhari97/Trading-bot-System-/tree/paper-history). La V2 non invia notifiche, non riceve credenziali di trading e non può passare da sola agli ordini reali.

## Come decide la V2

| Controllo | Cosa deve osservare | Quando si ferma |
| --- | --- | --- |
| Tendenza a 4 ore | Medie a 8 e 21 periodi ben separate e movimento coerente | Tendenza debole o oscillazioni senza direzione |
| Conferma a 1 ora | Medie, pendenza e ultima chiusura concordi | Direzione contraria o incerta |
| Ingresso a 15 minuti | Chiusura oltre le 8 barre precedenti con volume almeno 1,5 volte la mediana | Rottura debole, volatilità estrema o scambi insufficienti |
| Liquidità al momento del controllo | Spread fino a 5 punti base e almeno 5.000 USD vicini al prezzo migliore per lato | Prezzo fuori zona o book poco profondo |
| Prima apertura successiva | Apertura entro ±0,25% dal segnale | Ingresso mancato se il prezzo si è allontanato |

Il [motore fissato prima della diagnostica](https://github.com/Zhari97/Trading-bot-System-/blob/5295390f6112b3e807459afbdfcc0a34a3730f65/shadow_v2/engine.py) guarda solo candele chiuse e gruppi completi in UTC. Ogni valutazione conserva il primo motivo decisivo. Dati mancanti, tardivi o incoerenti escludono la coppia da entrambe le versioni. Un book valido con spread elevato può invece far astenere la sola V2.

## Cosa misura il confronto

A ogni scansione riuscita della V1 su main, il processo legge il registro originale e richiede nuovamente le [candele](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/) e il [book](https://docs.kraken.com/api/docs/rest-api/get-order-book/) pubblici. Ricostruisce la decisione V1 per la medesima coppia e candela e controlla che corrisponda al registro. L'istante di osservazione comune è successivo alla scansione V1. La prima apertura ammessa è la stessa per entrambe le strategie.

- **Rendimento netto** del saldo realizzato, scarto V2 meno V1 in punti percentuali, costi e calo massimo del saldo. Il simulatore impegna al massimo il 5% per posizione, una posizione per coppia. Il costo dello 0,90% di andata e ritorno è un'ipotesi comune. I risultati aperti e ambigui non contribuiscono al saldo realizzato.
- **Direzione a quattro ore** su tutti i piani accettati, anche senza esecuzione. Si confrontano la prima apertura utilizzabile e la sedicesima chiusura a 15 minuti. Prezzi fermi, esiti in attesa e dati incompleti restano separati.
- **Copertura** delle osservazioni confrontabili sui record ricevuti, scansioni mancanti tra due controlli, motivi di esclusione, piani accettati e operazioni chiuse. La lista di coppie cambia nel tempo. Si continua a cercare l'esito di un piano anche quando la coppia esce dalla lista.

La profondità è una fotografia al momento della lettura. Non garantisce il prezzo futuro né la liquidità all'apertura successiva. Il limite di dieci secondi misura attesa della risposta e tempo trascorso dalla ricezione locale. Non certifica l'età di ogni proposta. Le posizioni short sono ipotetiche. Il modello non misura prestito, finanziamento o conversione EUR/USD.

**Primo riesame solo dopo almeno 30 giorni e 100 chiusure per ciascuna versione.** Per approfondire, il saldo della V2 deve superare il capitale iniziale e quello della V1, con calo massimo non maggiore. Servono anche copertura adeguata e coerenza tra periodi distinti. Una strategia quasi inattiva può perdere meno semplicemente perché assume meno rischio. La soglia di riesame non dimostra un vantaggio statistico.

## Diagnostica storica del filtro

Sui [dati di ricerca già utilizzati](../entry_study/README.md) del primo trimestre 2026, 320 valutazioni su 65.203 arrivano al controllo del book, pari allo 0,49%. Sono 135 candidati LONG e 185 SHORT. Il campione ha un paniere fisso e copertura diversa per coppia. Mancano le proposte del book di allora. Non ricaviamo da questi numeri operazioni, rendimenti o un confronto di redditività. I periodi da luglio 2025 a settembre 2026 restano fuori dalla nuova valutazione.

[Conteggi per coppia e impronta dei dati](diagnostic.json) · [Codice della diagnostica](check_history.py)

## Verifica e riproducibilità

Nel ramo v2-paper, experiment.json contiene configurazione e impronte del codice. I file v1.jsonl, v2.jsonl e directions.jsonl conservano gli eventi in sequenza. I registri giornalieri nella cartella scans includono le caratteristiche misurate, i prezzi migliori, la profondità aggregata, il riferimento alla scansione e il collegamento al blocco precedente. Non archiviano il book integrale. Il file summary.json raccoglie i contatori e gli ultimi risultati.

Lo sviluppo usa conti temporanei. Solo main aggiorna il ramo dei dati. Il processo di pubblicazione confronta i prefissi dei registri prima di aggiungere eventi. Se le regole cambiano o le verifiche di integrità falliscono, la serie si ferma. Per una strategia diversa occorre iniziare una nuova serie su registri separati.

Per una verifica completa dei registri usare `python -m shadow_v2.audit PERCORSO_DATI` dalla radice del progetto, indicando una copia completa del ramo v2-paper. Il comando legge tutte le giornate, verifica i collegamenti tra i registri e confronta i conteggi e i piani con le scansioni originarie. Una scansione eseguita prima dell'apertura dei due conti resta fuori dal campione.

Dalla radice del progetto, con le dipendenze in requirements.txt e pytest installati, si possono eseguire le verifiche locali.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2
python -m shadow_v2.check_history --inputs entry-inputs --output diagnostic-local.json
```

Per la seconda riga serve la cartella con manifest.json e prices.json della [raccolta originale](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50502840625). La diagnostica è facoltativa e non viene eseguita durante le scansioni.
