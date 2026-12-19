# V3.1 | Quanto investire nelle diverse fasi del mercato

**Risultato del 19 dicembre 2026. La V3.1 resta in ricerca.** Nelle 64 settimane più recenti ha superato la V3.0 di 0,43 punti percentuali con un calo massimo minore. Ha però reso meno negli altri due intervalli. Le prove non dimostrano un vantaggio stabile del ritorno alla media.

[Regole fissate prima della raccolta](https://github.com/Zhari97/Trading-bot-System-/blob/2350faf52e56763524fe8d15b861a3faeaef172d/quant_lab/regimes/PROTOCOL.md) · [Motore decisionale](logic.py) · [Esecuzione su GitHub](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50546232155) · [Risultati completi](evidence/summary.json)

## Come decide il bot ogni lunedì

Ogni settimana il modello ricostruisce le dieci coppie USD più liquide tra quelle con storia sufficiente. In tutto ha utilizzato 49 coppie diverse, partendo da 760 serie con prezzi negli archivi. Calcola i pesi con volatilità e correlazioni degli ultimi 60 rendimenti giornalieri. Gli obiettivi sono al massimo il 5% per singola moneta, il 25% complessivo e l'8% di volatilità annualizzata stimata. La volatilità stimata non garantisce un limite alle perdite.

| Fase | Regola | Decisione | Settimane |
| --- | --- | --- | ---: |
| Rialzo | Bitcoin sopra la media a 200 giorni e almeno il 60% del paniere sopra la propria | Usa il budget di rischio intero | 179 |
| Fase mista | Segnali discordanti, senza stress | Dimezza il budget e aumenta leggermente il peso delle monete relativamente deboli | 46 |
| Ribasso | Bitcoin sotto la media e al massimo il 40% del paniere sopra la propria | Punta alla liquidità | 153 |
| Stress | Bitcoin in calo di almeno il 15% in una settimana o volatilità annualizzata a 20 giorni almeno del 100% | Punta alla liquidità con precedenza sulle altre regole | 24 |

La correzione per ritorno alla media si applica solo durante le fasi miste. Usa la distanza standardizzata dalla media dei 20 giorni precedenti. L'esposizione obiettivo totale rimane identica a quella del controllo senza correzione. Si tengono separati i pesi desiderati e gli ordini effettivamente simulabili.

## Confronti alle stesse condizioni

Tre simulazioni indipendenti, ciascuna da 1.000 USD virtuali, senza leva né vendite allo scoperto. Rendimenti netti cumulati con costo ipotizzato dello 0,45% per lato e ordini da almeno 5 USD. Il valore finale include le eventuali posizioni residue. La liquidità non produce interessi. I periodi hanno durate diverse e i rendimenti non vanno sommati.

| Metodo | 7 gen 2019 – 3 gen 2022 | 3 gen 2022 – 30 giu 2025 | 7 lug 2025 – 28 set 2026 |
| --- | ---: | ---: | ---: |
| **V3.1 completa** | **+25,14%** | **+8,32%** | **+2,72%** |
| Stessi regimi senza ritorno alla media | +24,99% | +7,94% | +2,58% |
| Metà rischio costante, controllo principale | +17,47% | +8,84% | −0,32% |
| V3.0 ricalcolata | +29,83% | +11,05% | +2,29% |
| Rischio intero senza filtri | +36,10% | +14,17% | +1,27% |

**Perché la V3.0 mostra l'11,05% nel periodo centrale?** Il [primo esperimento](../README.md) riportava il 19,42% su un paniere fisso e accettava anche ordini inferiori al dollaro. Per confrontare le regole abbiamo rieseguito la V3.0 con lo stesso paniere variabile, il medesimo calcolo del controvalore e gli stessi limiti operativi della V3.1. Più condizioni cambiano insieme, quindi la differenza non è attribuibile ai soli minimi d'ordine.

### Quanta perdita si è registrata dal massimo precedente?

| Calo massimo sul valore giornaliero | 156 settimane iniziali | 182 settimane di sviluppo | 64 settimane recenti |
| --- | ---: | ---: | ---: |
| **V3.1 completa** | **5,91%** | **8,98%** | **4,78%** |
| Stessi regimi senza ritorno alla media | 5,92% | 9,09% | 4,83% |
| Metà rischio costante | 5,40% | 4,40% | 7,28% |
| V3.0 ricalcolata | 5,99% | 7,85% | 6,45% |
| Rischio intero senza filtri | 10,37% | 12,54% | 12,83% |

Nell'intervallo recente la V3.1 ha investito in media il 4,53% del capitale, contro il 6,55% della V3.0. Ha effettuato 91 scambi e pagato 4,32 USD simulati. La V3.0 ne ha effettuati 164 per 8,93 USD. Un rischio inferiore può dipendere anche da una minore esposizione. Nel periodo centrale il calo della V3.1 è stato oltre il doppio rispetto al controllo principale.

## Il ritorno alla media cambia davvero il risultato?

![Scarto tra V3.1 completa e stessi regimi senza ritorno alla media, con due diverse regole di esecuzione](contribution.svg)

Il piccolo vantaggio nello scenario standard si riduce o cambia segno applicando anche le quantità minime e la precisione osservate su Kraken il 19 dicembre 2026. Nel periodo recente le fasi miste sono solo quattro. Lo scarto è calcolato prima degli arrotondamenti e comprende gli effetti delle posizioni rimaste aperte.

**Un esempio del 7 luglio 2025.** Il Bitcoin era circa il 13,29% sopra la sua media, ma solo due monete su dieci superavano la propria. Il modello ha classificato la fase come mista. Su TAO il peso desiderato è passato dallo 0,453% allo 0,537%. Con la sola soglia da 5 USD la correzione ha trasformato un ordine scartato in un acquisto simulato da 5,38 USD. Applicando il minimo osservato a dicembre 2026 di 0,025 TAO, anche la quantità corretta di 0,01644 TAO è troppo piccola. [Decisione e ordini simulati](evidence/order_example.json)

| V3.1 con diverse ipotesi | 156 settimane | 182 settimane | 64 settimane |
| --- | ---: | ---: | ---: |
| 0,45% per lato e minimo interno | +25,14% | +8,32% | +2,72% |
| 0,90% per lato e minimo interno | +23,21% | +6,58% | +2,28% |
| 0,45% e anche minimi e precisione del 19 dicembre 2026 | +22,85% | +8,77% | +3,75% |

Le condizioni attuali sono una simulazione di sensibilità. Non ricostruiscono le regole storiche o quelle di uno specifico conto. Per EOS, FTM, MATIC e RNDR manca la rilevazione attuale e restano le regole interne. Il paniere settimanale viene calcolato senza usare queste informazioni. [Parametri osservati](locked.json) · [Documentazione Kraken](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs)

## Contante, residui e incertezza

- La V3.1 chiude i tre periodi con 1.251,35 USD, 1.083,16 USD e 1.027,20 USD di valore complessivo. Nel periodo centrale 9,61 USD sono ancora in monete, lasciando 1.073,56 USD di contante. I valori sono arrotondati separatamente. Negli altri due casi non ci sono posizioni alla liquidazione finale.
- Nelle 41 settimane recenti con obiettivo tutto liquido, dopo il ribilanciamento sono rimasti fino a 2,26 USD in posizioni troppo piccole per uscire. In questo scenario la V3.1 ha scartato 217 aggiustamenti sotto soglia. Un aggiustamento omesso può ricomparire nelle settimane successive.
- Nello scenario standard non mancano valutazioni giornaliere per la V3.1. Nel controllo a metà rischio, nel periodo di sviluppo, una frazione residua di RNDR ha usato l'ultimo prezzo per sette giorni ed è stata valutata a zero per altri 358 giorni senza quotazione. La prova non ricostruisce migrazioni di token o risarcimenti. Rimangono possibili lacune e distorsioni nell'archivio.
- Rispetto allo stesso modello senza ritorno alla media, gli intervalli centrali al 95% della differenza media settimanale, in punti base, sono da −0,17 a +0,27, da −0,21 a +0,55 e da −0,04 a +0,54. Anche contro il controllo principale tutti gli intervalli includono zero. Si usano 4.999 ricampionamenti appaiati per blocchi di quattro settimane. Queste stime sono descrittive.
- L'intervallo iniziale precede il primo studio V3. Quello centrale era già stato utilizzato per lo sviluppo. Quello recente comprende periodi analizzati con altre strategie. I risultati restano retrospettivi. Le aperture delle barre simulano esecuzioni senza conoscere la profondità reale del book o il prezzo effettivamente ottenibile.

**Decisione.** Le condizioni definite prima della prova non sono soddisfatte. Conserviamo il modello come esperimento. La priorità successiva è verificare se i benefici della gestione dell'esposizione persistono a rischio comparabile e con ordini realmente eseguibili. Il campione non giustifica ancora l'aggiunta di un modello di apprendimento automatico.

## Riproduzione

Dalla radice del ramo di ricerca con le dipendenze del progetto e pytest, usare i seguenti comandi. Il primo comando sui dati rigenera gli archivi pubblici se assenti e richiede diversi gigabyte temporanei. In alternativa estrarre la [raccolta originale](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50545735279) nella cartella regime-inputs. La procedura richiede che l'impronta dello storico coincida e utilizza la copia fissata dei minimi d'ordine.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.regimes.restore_inputs
python -m quant_lab.regimes.study
python -m quant_lab.regimes.audit
```

Per stabilizzare il calcolo dei lotti sui prezzi molto piccoli il simulatore esprime il valore dell'account al milionesimo di USD prima della conversione. Rispetto alla prima esecuzione locale a precisione variabile, nessuna decisione di esecuzione è cambiata in tutti i 45 conti.

[Verifica contabile](evidence/audit.json) · [Impronte dei file prodotti](evidence/SHA256SUMS) · [Rendimenti settimanali iniziali](evidence/earlier.csv) · [Sviluppo](evidence/development.csv) · [Periodo recente](evidence/recent.csv)

I rendimenti nei CSV sono frazioni. Il controllo indipendente ricostruisce la selezione storica, verifica i limiti di rischio, gli ordini e i conti. Si riconciliano anche i valori giornalieri e i rendimenti settimanali di tutti i portafogli dello scenario standard.
