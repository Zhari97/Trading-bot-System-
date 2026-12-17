# BTCUSDT 1h | simulazione offline

Eseguire dalla radice del progetto con un replay già generato:

```sh
python -m unittest discover -s paper -v
python -m paper.report --input backtest_results.json --output paper_1h.json --initial 10000
```

Il punteggio storico indica la direzione. La forza è il punteggio per i LONG
e 100 meno il punteggio per gli SHORT. Confrontiamo le fasce fisse [70,80)
e [80,100] per lato e regime. Il report mostra quanti obiettivi sono stati
raggiunti sul totale chiuso. Una fascia vuota rende il confronto indisponibile.
Nessun filtro viene selezionato sui risultati fuori campione.

Ogni periodo riparte da 10.000 USDT virtuali. Una posizione alla volta, massimo
5% del saldo, nessuna leva. Il saldo e il drawdown includono solo chiusure.
Le posizioni aperte sono elencate a parte. Gli SHORT sono sintetici.
I costi sono percentuali del nozionale iniziale per l'intera operazione:

| Scenario | Commissioni | Spread | Slippage | Totale |
|---|---:|---:|---:|---:|
| Lordo | 0 | 0 | 0 | 0 |
| Base | 0,20% | 0,02% | 0,04% | 0,26% |
| Stress | 0,20% | 0,04% | 0,16% | 0,40% |

Riferimento per le commissioni: [Binance Spot](https://www.binance.com/en/fee/trading),
0,10% per lato. Spread e slippage sono ipotesi. Prestito, funding, gap e
liquidità non sono modellati. Il replay usa le uscite registrate. Per prove
candela per candela, PaperAccount.enter riceve il piano alla chiusura e
on_closed_candle riceve le barre successive. In caso di doppio tocco prevale lo stop.
Nessun collegamento a broker o ordini. La simulazione storica richiede ancora
una verifica prospettica su nuovi segnali.
