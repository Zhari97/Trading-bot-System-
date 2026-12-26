# Stato del progetto V3.4 → V3.5 (26 dicembre 2026)

Documento di continuita' per chi riprende il lavoro (Codex o altro).

## Dove si trova la V3.4
| Cosa | Riferimento |
| --- | --- |
| Risultati storici e ultimo studio (20/12) | `study/kraken-portfolio` @ 4279a03, copia in `baseline/v3.4-results` |
| Prova prospettica (21/12) | `study/kraken-v34-forward` @ 548296d, copia in `baseline/v3.4-forward` |
| Sviluppo V3.5 | `dev/v35`, partito da 4279a03 |

La V3.4 non e' su `main`. I rami `baseline/` non sono protetti: non scriverci sopra.

## Architettura
`quant_lab/regimes` (filtro di mercato V3.1) → `quant_lab/selection` (paniere, covarianze) →
`quant_lab/sizing` (pesi V3.4, controllo ordini, motore, audit, prova prospettica) →
`quant_lab/rebalance` (confronto ridurre il paniere / attendere). `quant_lab/v35`: nuovo lavoro.

## Parametri originali
- Portafoglio settimanale, solo acquisti (spot), senza leva. Decisione lunedi' 00:00 UTC su giornate chiuse.
- Paniere: fino a 10 monete per controvalore mediano a 30 giorni (minimo 1 milione), 366 chiusure richieste; stablecoin, valute e duplicati esclusi.
- Regime: stress se BTC <= -15% in 7 giorni o volatilita' a 20 giorni >= 100%; rialzo se BTC sopra la media a 200 giorni e >= 60% del paniere sopra la propria; ribasso se BTC sotto e <= 40%; altrimenti misto.
- Budget: rischio intero in rialzo, dimezzato in misto, zero in ribasso e stress.
- Pesi V3.4: inversi alla volatilita' a 60 giorni. Massimi: 5% per moneta, 25% totale, 8% volatilita' annua.
- Ordini: minimo 5; se il paniere non e' eseguibile si toglie la moneta meno liquida.
- Uscite: solo al ribilanciamento. Nessuno stop loss o take profit.
- Costi: 0,45% per lato (stress 0,90%). Nessun modello separato di slippage.
- Capitali: 100, 250, 1.000. Fonte: Kraken.
- Finestre: 2019-01-07/2022-01-03, 2022-01-03/2025-06-30 (sviluppo), 2025-07-07/2026-09-28.
- Prospettica: EUR, dieci coppie fisse, 13 settimane dal 21/12/2026 al 22/03/2027.

## Risultati, conto da 1.000, costi standard
| Finestra | Netto | Calo max | Sharpe | Sortino | PF | Settimane positive | Attesa/sett. | Eseguiti | Costi | Esposizione |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USD 2019-22 | +27,10% | 5,46% | 1,23 | 2,58 | 1,89 | 50,8% | 15,8 bp | 314 | 17,68 | 5,9% |
| USD 2025-26 | +2,62% | 4,75% | 0,46 | 0,77 | 1,28 | 35,9% | 4,3 bp | 76 | 4,19 | 4,5% |
| EUR 2019-22 | +25,48% | 5,11% | 1,19 | 2,20 | 1,81 | 57,6% | 15,0 bp | 304 | 17,47 | 6,0% |
| EUR 2025-26 | +1,86% | 4,76% | 0,36 | 0,56 | 1,22 | 50,0% | 3,1 bp | 79 | 4,66 | 4,7% |

Sharpe, Sortino, PF, settimane positive e attesa sono calcolati ora sui rendimenti settimanali
(tasso zero, PF settimanale e non per operazione, percentuale sulle settimane con rendimento non nullo).

## Stato dei test
180 test superati. Il 26/12 il workflow `v35-reproduce` ha ricalcolato su GitHub i risultati di
`sizing` con impronte identiche agli originali. Lo studio `rebalance` non e' stato rieseguito.

## Prospettica
21/12: apertura, zero settimane concluse, nessuna operazione. Prossimo controllo: lunedi' 28/12,
dopo la chiusura della barra delle 04:00 UTC (quindi dalle 08:00 UTC), cambiando solo
`quant_lab/sizing/forward_date.txt` sul ramo prospettico.

## Problemi aperti
1. Nessun vantaggio dimostrato: i criteri fissati non sono superati e la V3.4 non sostituisce la V3.1.
2. Conto da 100 sempre fermo; a 250 il rischio non e' confrontabile.
3. Residui sotto il minimo restano in portafoglio anche quando l'obiettivo e' liquidita'.
4. 13 settimane sono troppo poche per concludere qualcosa.
5. Dashboard `chatgpt.site`: sorgenti non trovati nel repository, sito non raggiungibile.
6. Su `dev/v35` il workflow Score Stability fallisce per un import gia' corretto in `astra/dati-e-notizie`.

## Prossimo intervento
Scrivere in `PROTOCOL.md` una sola ipotesi V3.5 prima di programmarla.
