# Il bot sa scegliere tra LONG e SHORT?

**Verdetto del 19 dicembre 2026.** A quattro ore il bot ha indovinato 199 direzioni su 427, il **46,60%**. Mantenendo gli stessi orari e le stesse coppie, la quota attesa dopo aver rimescolato le direzioni era del **50,45%**. Il test non dimostra che il bot sappia anticipare la direzione. Anche invertendo tutti i segnali si perde denaro nel simulatore.

[Protocollo fissato prima della raccolta](https://github.com/Zhari97/Trading-bot-System-/blob/ba7f33884be1b8c05f72fb3d2cd781ada2bf3c86/direction_study/PROTOCOL.md) · [Dati e risultati](summary.json) · [Esecuzione su GitHub](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50511196717)

![Il bot e i controlli casuali a una, quattro e ventiquattro ore. Alle quattro ore il bot è sotto il valore atteso di 3,85 punti percentuali.](accuracy.svg)

## La qualità delle previsioni

I 427 piani ammessi provengono da 115.233 valutazioni su candele di 15 minuti. Per ogni piano abbiamo confrontato l'apertura della prima candela intera dopo la decisione con il prezzo di chiusura a ciascun orizzonte. Un rialzo è corretto per LONG e un ribasso per SHORT. La misura include anche i segnali che non diventano posizioni e ignora l'eventuale uscita anticipata. La redditività viene calcolata a parte.

| Orizzonte | Previsioni corrette | Bot | Valore atteso casuale | Differenza |
| --- | ---: | ---: | ---: | ---: |
| 1 ora | 207 su 425 | 48,71% | 51,40% | −2,69 punti |
| **4 ore, prova principale** | **199 su 427** | **46,60%** | **50,45%** | **−3,85 punti** |
| 24 ore | 190 su 420 | 45,24% | 49,09% | −3,85 punti |

A un'ora due prezzi sono rimasti fermi. A 24 ore sette percorsi hanno lacune. A quattro ore tutte le osservazioni sono complete. I LONG hanno previsto correttamente 115 rialzi su 243 (47,33%) e gli SHORT 84 ribassi su 184 (45,65%). Limitando il conteggio alle 245 posizioni eseguite, 122 avevano il verso giusto a quattro ore (49,80%). È un controllo descrittivo successivo alla prova principale.

### Quanto è solido il risultato?

Abbiamo riassegnato le direzioni 9.999 volte. In ogni mese e per ogni coppia restano fissi il numero di LONG e SHORT e gli istanti dei segnali. Dei 49 gruppi, 46 contengono entrambi i versi e comprendono 420 piani. Le restanti sette direzioni rimangono obbligate. Il riferimento casuale rispecchia questa composizione e può quindi differire dal 50%.

- **9.663 su 9.999** controlli eguagliano o superano le 199 previsioni corrette del bot. La quota di coda unilaterale corretta è 0,9664. Per un risultato favorevole al bot doveva essere al massimo 0,05.
- Il 95% centrale delle accuratezze casuali va dal 46,14% al 55,04%. Un calcolo combinatorio indipendente su ciascun gruppo conferma l'accuratezza attesa del 50,45%.
- Ricampionando le settimane con tutte le coppie insieme, l'intervallo centrale al 95% dello scarto rispetto al caso va da **−8,30 a +0,69 punti**. Include lo zero. La stima tiene conto dei segnali che si muovono insieme nella stessa settimana, con i limiti di 26 blocchi non vuoti. Non dimostra che invertire le direzioni dia un vantaggio stabile.

## Cosa succede ai 1.000 € virtuali

| Direzioni utilizzate | Chiusure | Saldo finale | Rendimento netto |
| --- | ---: | ---: | ---: |
| Bot | 245 | 893,29 € | −10,67% |
| Casuali, mediane delle simulazioni | 243 | 898,51 € | −10,15% |
| Tutte invertite | 242 | 906,32 € | −9,37% |
| Sempre LONG | 238 | 913,93 € | −8,61% |
| Sempre SHORT | 249 | 886,56 € | −11,34% |

I confronti cambiano solo il verso iniziale. Il simulatore ricostruisce stop e obiettivo al nuovo verso, poi ricalcola le uscite, le sovrapposizioni e la dimensione di ogni ingresso. Ecco perché il numero di chiusure varia. Nell'inversione e nel caso sempre LONG resta un esito senza dati sufficienti, escluso dal rendimento. Nel percorso originale non ci sono esiti mancanti né ambigui. Nessuno dei 9.999 conti casuali ha chiuso in utile. Restringendo il confronto ai 8.346 conti casuali senza lacune o esiti ambigui, la mediana è −10,16%.

Su 427 piani del bot, 150 aperture erano fuori zona e 32 ingressi erano incompatibili con una posizione esistente. Delle 245 operazioni chiuse, 198 hanno toccato lo stop, 12 l'obiettivo e 35 sono scadute dopo 24 ore. Solo 35 chiusure sono positive dopo i costi. Il massimo calo del saldo realizzato è dell'11,08%.

Con costi ipotetici complessivi dello 0,90% per operazione, le posizioni simulate hanno perso 1,73 € lordi e sostenuto 104,98 € di costi, per una perdita di 106,71 €. Ricalcolando le dimensioni sul nuovo saldo a ogni ingresso, con costi dimezzati si chiude a 943,94 € e azzerandoli a 997,44 €. I [parametri del simulatore](../PAPER_TRADING.md) non rappresentano le commissioni personali di un conto reale.

## Limiti e decisione

Il periodo dal 1° luglio al 31 dicembre 2025 è distinto dai [tre mesi usati per gli orari](../entry_study/README.md) e dai [sei mesi del primo test operativo](../KRAKEN_BACKTEST.md). È una verifica retrospettiva. La lista delle dieci coppie è stata scelta a dicembre 2026 e può introdurre un errore di selezione. I dati pubblici di [Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) comprendono 157.226 candele su nove coppie. HYPE non ha candele nel semestre. Servono 720 candele consecutive per ogni valutazione e il conteggio riparte dopo ogni interruzione. BNB ha la prima valutazione utile il 14 agosto e ZEC il 6 ottobre. L'ultimo giorno è riservato agli esiti.

**Decisione proposta.** Conservare il motore attuale come riferimento in simulazione. La precisione non supera il controllo e il risultato economico resta negativo anche a costi zero. Prima di ritoccare stop e obiettivi, valutare un'ipotesi alternativa per la direzione, definendo prima i criteri e raccogliendo nuovi segnali in parallelo. Lasciare intatto il registro operativo.

## Riproduzione

La [versione verificata](https://github.com/Zhari97/Trading-bot-System-/commit/e7192d0497707111157fdadec23c015dd1b5ebba) ha superato 97 test. Le esecuzioni in locale e su GitHub hanno prodotto registri e file delle simulazioni identici. Il [workflow](../.github/workflows/direction-study.yml) è in sola lettura. Conserva per 30 giorni i prezzi e gli esiti, incluse le direzioni, le due alternative per piano, le 9.999 simulazioni e il registro delle posizioni. Le impronte dei prezzi e dei file di origine sono nel riepilogo. Se cambia il campione il programma si ferma.

Eseguire dalla radice con Python 3.12. In alternativa alla raccolta dal sito di Kraken si può estrarre l'artefatto direction-study-inputs in direction-inputs e saltare il comando di raccolta.

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q tests entry_study direction_study
python -m direction_study.capture
python -m direction_study.benchmark
```
