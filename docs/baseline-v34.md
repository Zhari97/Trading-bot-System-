# Baseline V3.4

La V3.4 **non e' su `main`**. Vive in rami dedicati e non va modificata.

| Cosa | Riferimento |
| --- | --- |
| Risultati storici e ultimo studio | `study/kraken-portfolio` @ `4279a03` (copia: `baseline/v3.4-results`) |
| Prova prospettica | `study/kraken-v34-forward` @ `548296d` (copia: `baseline/v3.4-forward`) |
| Sviluppo V3.5 | `dev/v35` |

I rami `baseline/` non hanno protezioni di GitHub: proteggerli nelle impostazioni del repository.

## Regole originali
Portafoglio spot solo acquisti, senza leva. Decisione il lunedi' 00:00 UTC su giornate chiuse.
Fino a 10 monete per controvalore mediano a 30 giorni (minimo 1 milione), con 366 chiusure.
Regime: stress (BTC <= -15% in 7 giorni o volatilita' a 20 giorni >= 100%), rialzo (BTC sopra la
media a 200 giorni e >= 60% del paniere sopra la propria), ribasso (BTC sotto e <= 40%), misto.
Rischio intero in rialzo, dimezzato in misto, zero in ribasso e stress. Pesi inversi alla
volatilita' a 60 giorni; massimo 5% per moneta, 25% totale, 8% di volatilita' annua.
Ordine minimo 5; se non eseguibile si toglie la moneta meno liquida. Uscite solo al
ribilanciamento, nessuno stop o target. Costi 0,45% per lato (stress 0,90%). Capitali 100/250/1.000.

## Risultati (conto da 1.000, costi standard, simulazione retrospettiva)
| Finestra | Netto cumulato | Calo max giornaliero | Sharpe | Sortino | PF sett. | Settimane positive | Attesa/sett. | Esecuzioni | Costi |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USD 2019-01-07 / 2022-01-03 | +27,10% | 5,46% | 1,23 | 2,58 | 1,89 | 50,8% | 15,8 bp | 314 | 17,68 |
| USD 2025-07-07 / 2026-09-28 | +2,62% | 4,75% | 0,46 | 0,77 | 1,28 | 35,9% | 4,3 bp | 76 | 4,19 |
| EUR 2019-01-07 / 2022-01-03 | +25,48% | 5,11% | 1,19 | 2,20 | 1,81 | 57,6% | 15,0 bp | 304 | 17,47 |
| EUR 2025-07-07 / 2026-09-28 | +1,86% | 4,76% | 0,36 | 0,56 | 1,22 | 50,0% | 3,1 bp | 79 | 4,66 |

Netto, calo, esecuzioni e costi: `quant_lab/sizing/evidence/accounts.csv`. Sharpe, Sortino, PF,
percentuale e attesa: ricalcolati il 26/12 sui rendimenti settimanali (tasso zero; la percentuale
esclude le settimane a rendimento nullo).

**Verdetto registrato:** criteri prefissati non superati; la V3.4 non sostituisce la V3.1.

## Riproduzione
Il workflow `v35-reproduce.yml` su `dev/v35` ricalcola `quant_lab.sizing` e confronta le impronte
SHA256: superato il 26/12. Gli archivi di ingresso sono artefatti di GitHub a scadenza.
`quant_lab.rebalance` non e' stato rieseguito.

## Prova prospettica
EUR, dieci coppie fisse, 14 controlli del lunedi' dal 21/12/2026 al 22/03/2027. Il 21/12 ha aperto
la prova (zero settimane concluse, nessuna operazione). Ogni controllo cambia solo
`quant_lab/sizing/forward_date.txt` e va fatto dopo le 08:00 UTC, **una sola volta**.
