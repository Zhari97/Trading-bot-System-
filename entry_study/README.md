# Il bot sceglie un momento migliore per entrare?

**19 dicembre 2026 · Simulazione Kraken a 15 minuti · Gennaio–marzo 2026**

Il test principale non mostra un vantaggio nella scelta del quarto d'ora. Partendo da 1.000 € virtuali, il bot ha chiuso a **965,62 €**, appena 0,71 € sotto il saldo mediano dei portafogli entrati in altri momenti della stessa fascia oraria. Cambiando giorno emerge una differenza favorevole al bot che merita una verifica separata. Il risultato economico resta negativo.

[Protocollo fissato prima di raccogliere i dati](https://github.com/Zhari97/Trading-bot-System-/blob/f2ddbcc157be48cd70c16c8f1536fa979cb9d9a0/entry_study/PROTOCOL.md) · [Risultati completi](summary.json) · [Esecuzione verificata](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50502840625)

![Distribuzioni dei rendimenti netti delle due serie di 4.999 portafogli. La linea arancione è il risultato del bot, pari a meno 3,44 per cento.](returns.svg)

## Cosa cambia tra le due prove

| Risultato sul trimestre | Bot | Stesso giorno e fascia di 4 ore | Stesso mese e ora esatta |
| --- | ---: | ---: | ---: |
| Rendimento netto | −3,44% | −3,37% | −5,57% |
| Saldo finale | 965,62 € | 966,33 € | 944,26 € |
| Operazioni chiuse | 152 | 152 | 148 |
| Rendimento netto medio dell'operazione | −0,459% | −0,451% | −0,777% |
| Profit factor netto | 0,59 | 0,59 | 0,34 |
| Intervallo centrale del 95% dei rendimenti simulati | — | da −4,94% a −1,70% | da −7,29% a −3,72% |
| Portafogli con saldo almeno pari al bot | — | 2.680 su 4.999 | 63 su 4.999 |
| Portafogli in utile | — | 0 su 4.999 | 0 su 4.999 |

Le prime cinque righe riportano la mediana delle singole metriche per i controlli. La quarta riga misura il rendimento sul controvalore di ciascuna operazione chiusa. La prima misura il rendimento sull'intero capitale. Gli intervalli descrivono i portafogli simulati in questo trimestre e non costituiscono previsioni.

**Prova principale.** I segnali sono spostati all'interno dello stesso giorno e della stessa fascia UTC di quattro ore. Il bot è 0,07 punti percentuali sotto la mediana. Con la correzione Monte Carlo la quota di risultati almeno pari a quello del bot è del 53,62%, ben sopra la soglia del 5% fissata in anticipo. Non c'è evidenza che il quarto d'ora scelto dal bot abbia aggiunto valore in questa prova. Il risultato non dimostra l'equivalenza in ogni condizione di mercato.

**Prova di sensibilità.** Mantenendo l'ora e il minuto UTC e cambiando la data nello stesso mese, il bot supera la mediana di 2,14 punti percentuali. La quota corretta scende all'1,28%. Cambiando giorno si modificano anche le condizioni di mercato e la relazione fra la direzione scelta dal bot e il movimento della giornata. Questo test esplorativo lascia aperta l'ipotesi che conti il contesto della giornata. Non identifica da solo una causa o una regola redditizia.

## Dove si perde denaro

- Su 64.051 valutazioni ci sono 253 piani distribuiti su 236 istanti. Per 92 piani il prezzo d'apertura è fuori zona e per 9 l'ingresso è impedito da una posizione già aperta.
- Dei 152 ingressi eseguiti, 113 chiudono allo stop, 20 al target e 19 alla scadenza. Le operazioni positive dopo i costi sono 30. Il calo massimo del saldo realizzato è del 3,72%.
- Le posizioni simulate producono 33,19 € lordi con 67,57 € di costi ipotetici, per una perdita di 34,38 €. Il costo complessivo dello 0,90% include ingresso, uscita, spread e slittamento. Non rappresenta una tariffa personale verificata.
- Dimezzando i costi e ricalcolando le dimensioni delle posizioni, il saldo diventa 999,22 € (−0,08%). Azzerandoli diventa 1.033,96 € (+3,40%). In ogni scenario le posizioni successive dipendono dal saldo via via disponibile.

## Controlli e limiti

Il periodo precede il [test aprile–settembre 2026](../KRAKEN_BACKTEST.md). Le dieci coppie USD sono quelle già scelte a dicembre. Il paniere fisso introduce un possibile errore di selezione. I risultati riguardano il simulatore, senza operazioni reali, leva, cambio valutario o costi di prestito per gli short.

Il campione contiene 83.721 candele degli [archivi pubblici di Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data). HYPE inizia il 28 gennaio e il 4 febbraio manca un intervallo su tutte le coppie. Servono 720 candele consecutive prima di valutare un ingresso, anche dopo un'interruzione. L'ultimo giorno è riservato agli esiti. La copertura varia per coppia.

I gruppi di controllo conservano le 253 intenzioni di ingresso, le coppie, le direzioni, la contemporaneità e il medesimo insieme di mercati valutabili. Gli orari sono estratti senza ripetizioni, compresi quelli originali. Stop e zona d'ingresso vengono ricalcolati sul prezzo e sulla volatilità disponibili alla nuova ora. I portafogli usano la [stessa contabilità](../PAPER_TRADING.md), con il 5% del saldo realizzato entro il limite della liquidità libera. La permutazione che lascia invariati tutti gli orari ha riprodotto esattamente il registro del bot.

Nessun piano del bot ha esito ambiguo o dati mancanti in fase di esecuzione. Come verifica supplementare, escludendo interi portafogli casuali con almeno una lacuna negli esiti, le mediane diventano −3,36% e −5,62%. Eguagliano o superano il bot rispettivamente 2.140 su 3.966 e 19 su 2.183. Le conclusioni principali restano le stesse. Questa selezione a posteriori ha solo funzione diagnostica.

**Decisione.** Restare in simulazione. La verifica successiva utile riguarda il ruolo della direzione e del contesto giornaliero. Si possono confrontare in prospettiva le direzioni scelte dal bot con direzioni riassegnate a parità di orari e coppie. Conservare il trimestre appena esaminato come riferimento e usare dati successivi per confermare eventuali nuove regole.

## Riproducibilità

La [versione del codice verificata](https://github.com/Zhari97/Trading-bot-System-/commit/4a39734474dbf8ef4faabdcd5d03df23d4008ff7) ha superato 90 test. Il [workflow](../.github/workflows/entry-benchmark.yml) ha accesso in sola lettura. Gli artefatti entry-study-inputs ed entry-study-results restano disponibili per 30 giorni. Il secondo contiene i due CSV con tutti i portafogli, un esempio di assegnazione per prova, il registro del bot e il riepilogo. Il protocollo, il codice, il grafico e il riepilogo sono versionati nel repository.

Dalla radice del progetto, con Python 3.12, eseguire i comandi seguenti. Se si dispone dell'artefatto dei prezzi originale, estrarlo in entry-inputs e saltare il comando di raccolta. Il calcolo si interrompe se cambiano le impronte dei prezzi o dell'archivio.

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q tests entry_study
python -m entry_study.capture
python -m entry_study.benchmark
```
