# Verifica del bot Kraken a 15 minuti

**19 dicembre 2026 · Solo simulazione.** La versione verificata perde il 12,76% del capitale virtuale sul periodo osservato con i costi del simulatore. Anche dimezzando quei costi perde il 4,93%. La strategia resta in osservazione.

Il [risultato più recente](kraken_backtest_results.json) identifica la versione del codice, la raccolta prezzi e il registro usato per il confronto. Il [workflow Historical Backtest](https://github.com/Zhari97/Trading-bot-System-/actions/workflows/historical-backtest.yml) conserva le singole simulazioni. I valori qui sotto descrivono il primo esperimento del 19 dicembre.

## Due verifiche con obiettivi diversi

**Corrispondenza con il bot.** Il registro [50452488835](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50452488835) copre 810 valutazioni successive all'avvio del portafoglio, dal 18 dicembre alle 10:01 UTC al rilevamento del 19 dicembre alle 06:07 UTC. Il ricalcolo riproduce le 810 valutazioni e i due piani ammessi. Su HYPE lo stop realizza −0,62 €, su Bitcoin il piano è ancora aperto a quell'ora. Il saldo realizzato è di 999,38 € virtuali. Questo controllo verifica le decisioni e la contabilità. Una sola chiusura non misura la redditività.

Alle 12:21 italiane il [registro aggiornato](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50481175261) contiene 1.006 valutazioni, che includono le 810 iniziali. Le 102 candele di riferimento comprendono 100 scansioni da dieci coppie e due da tre. Una limitazione di CoinGecko ha ridotto la copertura alle tre coppie di riserva. Il terzo piano, su Monero, è rimasto senza ingresso perché l'apertura era fuori zona. Saldo invariato. Il confronto aggiornato non presenta discrepanze.

Le verifiche successive registrano le coppie osservate per ogni candela in pairs_by_candle e il numero di candele per ampiezza della scansione in candles_by_pair_count. La cache oraria conserva solo classifiche complete. Se il servizio non risponde e la classifica è scaduta, restano le tre coppie di riserva per quel controllo e il sistema riprova al controllo successivo.

**Risultato storico.** Per il periodo 1 aprile – 30 settembre 2026 ho usato le dieci coppie USD del registro di dicembre, mantenute fisse. I dati comprendono 175.674 candele e 163.200 valutazioni utilizzabili dopo il riscaldamento e il taglio finale. Dei 609 piani, 184 hanno trovato un'apertura fuori zona e 43 erano incompatibili con una posizione già presente. Rimangono 382 chiusure, di cui 68 positive dopo i costi.

| Costo ipotizzato per ingresso e uscita insieme | Saldo finale su 1.000 € | Rendimento |
| --- | ---: | ---: |
| 0,00% | 1.036,03 € | +3,60% |
| 0,45% | 950,72 € | −4,93% |
| 0,90% del simulatore | 872,39 € | −12,76% |

Ogni riga ricalcola la dimensione delle posizioni sul saldo via via disponibile. Nello scenario allo 0,90%, le posizioni effettivamente simulate generano **31,17 € lordi** e **158,78 € di costi**, con una perdita netta di **127,61 €**. Il lordo differisce dalla prima riga perché, a costi zero, il capitale disponibile per i nuovi ingressi è diverso.

| Causa di uscita | Chiusure | Contributo al saldo netto |
| --- | ---: | ---: |
| Stop loss | 281 | −186,25 € |
| Obiettivo raggiunto | 24 | +44,65 € |
| Scadenza a 24 ore | 77 | +13,99 € |

Il profit factor netto è 0,35 e il calo massimo del saldo realizzato è il 13,14%. Tutte le dieci coppie hanno un contributo netto negativo. Le operazioni long perdono 67,00 € e le short 60,61 €. Il test separato dal 1° agosto al 30 settembre, con il saldo riportato a 1.000 €, perde il 3,03% su 137 chiusure. Questi 61 giorni sono già inclusi nei sei mesi.

**Dopo lo stop.** La mediana del tempo tra l'ingresso e la chiusura della candela di stop è di tre ore. Solo 33 delle 281 posizioni fermate hanno poi toccato il proprio obiettivo nelle candele successive entro 24 ore dall'ingresso. Il conteggio esclude la candela dello stop per evitare ambiguità. In questo campione tutte le 281 finestre successive sono complete. È un controllo descrittivo. Con uno stop diverso cambierebbero anche perdite, durata e posizioni disponibili.

## Metodo e limiti

- I dati provengono dagli [archivi pubblici di Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) del secondo e terzo trimestre 2026 e dal [servizio OHLC](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/) per il confronto recente. Il programma registra le impronte SHA-256 degli archivi, scarta l'ultima candela in formazione e verifica ordine, orari e prezzi.
- Il bot sceglie dinamicamente le coppie. Mancano le classifiche dell'epoca. Usare il paniere osservato a dicembre può introdurre un errore di selezione. I risultati storici riguardano solo questo paniere. Non ricostruiscono una storia di negoziazioni reali.
- La simulazione storica richiede 720 candele chiuse consecutive e riparte dopo ogni lacuna. Mancano quattro intervalli per BNB, uno per XMR e uno per ZEC. Il codice non crea prezzi sintetici. Nella verifica del registro recente usa solo lo storico già disponibile a ciascuna decisione, a partire da 60 candele. Le osservazioni più vecchie possono avere meno di 720 candele precedenti. Il confronto controlla i campi decisionali, senza pretendere che ogni valore intermedio degli indicatori sia identico.
- Bot e simulatore condividono classificazione, punteggi, filtro RSI, creazione del piano, controlli degli avvisi, regole di esecuzione e contabilità. Il confronto considera prezzo, direzione, livello, score, confluenza, tre categorie, controtrend, ammissibilità e intero piano. Le tolleranze numeriche sono 1e-8 relativa e 1e-9 assoluta. Per i registri precedenti alla memorizzazione dell'avviso precedente si assume che non ci fosse un avviso da sopprimere.
- Il controllo recente usa l'ora effettiva di registrazione e rivaluta gli esiti alla stessa ora del registro. Gli esiti già consolidati prima della finestra vengono mantenuti. La parte storica simula una scansione un secondo dopo ogni chiusura, con Telegram disattivato. Non simula interruzioni dello scheduler o ritardi superiori a un intervallo.
- Si valuta l'apertura della prima candela intera successiva solo se in zona. Si chiude al primo livello raggiunto o dopo 24 ore. I tocchi ambigui e i buchi irrisolti sono esclusi dal rendimento. L'ultimo giorno è riservato agli esiti. Il portafoglio impegna al massimo il 5% del saldo per ingresso, con una posizione per coppia e senza leva. La [specifica del simulatore](PAPER_TRADING.md) descrive i costi ipotetici, l'assenza di cambio USD/EUR e gli short teorici.
- La sezione 1H della dashboard e il file backtest_results.json descrivono ancora lo studio separato su BTCUSDT di Binance. Non usare quei dati per giudicare questo portafoglio Kraken a 15 minuti.

## Come ripetere la verifica

Dalla stessa esecuzione GitHub scaricare l'artefatto kraken-replay-inputs ed estrarlo in replay-inputs. Usare la versione del codice indicata in commit. Con Python 3.12 eseguire i comandi seguenti.

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q tests
python kraken_backtest.py --inputs replay-inputs --output replay-output
```

Per una nuova raccolta usare Historical Backtest. Il workflow recupera il registro e il saldo dalla stessa esecuzione di Signal Outcome Tracker, scarica i prezzi e conserva gli artefatti per 30 giorni. L'artefatto kraken-backtest-results contiene comparison.json, trades.jsonl e kraken_backtest_results.json. Un disallineamento o un archivio mancante impedisce la pubblicazione. Il riepilogo verificato viene salvato su main solo se la versione analizzata è ancora quella corrente.

Il prossimo esperimento utile è confrontare gli ingressi del bot con ingressi di controllo sulla stessa coppia e nella stessa direzione a parità di fascia oraria, regole di uscita e costi, su un periodo distinto. Questo servirà a misurare il valore informativo del segnale. Lasciare invariate le regole operative durante il confronto.
