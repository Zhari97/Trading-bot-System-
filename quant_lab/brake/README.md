# V3.2 | Vale la pena ridurre le posizioni durante la settimana?

**19 dicembre 2026 · La V3.2 resta in ricerca.** Nelle 64 settimane dal 7 luglio 2025 al 28 settembre 2026, il calo massimo è sceso dal 4,78% al 4,06%. A fronte di 0,69 USD di costi risparmiati, su 1.000 USD iniziali il valore finale è passato da 1.027,20 a 1.000,11 USD. Anche a parità di volatilità settimanale il rendimento della V3.2 è rimasto indietro di 1,85 punti percentuali.

[Protocollo fissato prima della prova](https://github.com/Zhari97/Trading-bot-System-/blob/bd8df51562b4aeb8f56271755c6de717de68ebd0/quant_lab/brake/PROTOCOL.md) · [Regole](rules.py) · [Esecuzione verificata](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50547910097) · [Risultati completi](evidence/summary.json) · [Verifica contabile](evidence/audit.json)

## Quattro versioni dello stesso conto

La [V3.1](../regimes/README.md) sceglie ogni lunedì fino a dieci coppie in dollari e stabilisce quanto investire. Abbiamo provato due interventi separatamente e insieme. In ogni periodo le quattro versioni partono da 1.000 USD virtuali con gli stessi prezzi. Le percentuali indicano il rendimento netto cumulato in ciascuna finestra, con costi ipotizzati dello 0,45% su ogni acquisto e vendita. Non sono rendimenti annui.

| Finestra già esaminata | Settimane | V3.1 | Solo avviso | Solo soglia | V3.2 con entrambi |
|---|---:|---:|---:|---:|---:|
| 07/01/2019 – 03/01/2022 | 156 | +25,14% | +22,23% | +21,27% | +16,67% |
| 03/01/2022 – 30/06/2025 · sviluppo | 182 | +8,32% | +7,12% | +9,34% | +9,69% |
| 07/07/2025 – 28/09/2026 | 64 | +2,72% | −0,08% | +1,25% | +0,01% |

- **Avviso giornaliero.** Nelle settimane in cui la V3.1 prevede di investire, si confrontano le ultime 20 chiusure complete. Se Bitcoin è sotto la propria media e al massimo il 30% del paniere è sopra la propria, il lunedì si dimezzano i pesi obiettivo. Negli altri giorni si tenta di vendere metà dei lotti detenuti. Si agisce al primo segnale della settimana e si aspetta il lunedì successivo per rientrare.
- **Soglia di acquisto.** Si saltano gli acquisti inferiori all'1% del valore del conto alla decisione, cioè 10 USD su un conto da 1.000. Rimangono il minimo preesistente di 5 USD e le regole sulle vendite. Un ordine troppo piccolo può lasciare monete in portafoglio.

## Il segnale anticipa i ribassi?

**31 volte su 124 avvisi valutabili**, Bitcoin ha chiuso almeno il 5% sotto il prezzo già noto al momento dell'avviso in uno dei sette giorni successivi. La frequenza è del **25,00%**. Nei giorni senza avviso comparabili è stata del **29,94%**. Il segnale non ha identificato giorni con una frequenza di ribassi superiore.

| Periodo | Avvisi valutabili | Ribassi successivi | Frequenza | Giorni comparabili |
|---|---:|---:|---:|---:|
| Iniziale | 47 | 15 | 31,91% | 35,76% |
| Sviluppo | 62 | 13 | 20,97% | 24,79% |
| Recente | 15 | 3 | 20,00% | 33,00% |

Un ulteriore avviso nella prima finestra è rimasto senza sette chiusure successive. Ogni avviso valutabile ha come riferimento la media dei giorni nella stessa finestra, nello stesso regime e nello stesso giorno della settimana, senza avvisi precedenti nella settimana né quel giorno. La media complessiva pesa ogni avviso allo stesso modo. Il confronto è descrittivo, le finestre di sette giorni possono sovrapporsi e i controlli possono ripetersi. Il 25% misura quanti avvisi sono stati seguiti da un calo, senza misurare quanti ribassi totali siano stati intercettati.

**Quanto costa intervenire quando il calo non arriva?** Per questa verifica aggiuntiva, decisa dopo la prima analisi, abbiamo copiato il conto V3.1 all'inizio di ogni settimana con avviso. Una copia applica il solo taglio, l'altra segue la V3.1. Misuriamo la differenza di valore alla domenica sul capitale di inizio settimana, inclusi i costi della settimana. Ogni confronto riparte dalle medesime posizioni.

| Esito nei 7 giorni successivi | Settimane | Taglio utile | Pari | Taglio dannoso | Differenza media al termine della domenica |
|---|---:|---:|---:|---:|---:|
| Bitcoin non scende del 5% | 93 | 31 | 6 | 56 | −0,123% |
| Bitcoin scende di almeno il 5% | 31 | 21 | 2 | 8 | +0,131% |

Un calo di Bitcoin e una perdita sul paniere sono eventi diversi. Il taglio può aiutare anche durante un falso allarme. La finestra per classificare l'avviso può estendersi oltre la domenica, quando il bot torna a decidere. Le medie isolate escludono gli effetti successivi e non si sommano per ricostruire il rendimento.

## Quanto del risultato dipende dal rischio assunto?

![Differenza fra i rendimenti delle due versioni con il capitale effettivamente investito e a volatilità pareggiata](comparison.svg)

Per confrontare il rischio a posteriori riduciamo l'ampiezza dei rendimenti della serie settimanale più volatile fino alla volatilità dell'altra. Il capitale liberato rimane liquido a rendimento zero. È una misura descrittiva che usa la volatilità dell'intero intervallo. Il simulatore non conosce questa informazione quando decide.

| Finestra | Calo massimo V3.1 → V3.2 | Esposizione media V3.1 → V3.2 | Costi in USD V3.1 → V3.2 | Differenza a volatilità uguale |
|---|---:|---:|---:|---:|
| Iniziale | 5,91% → 4,95% | 6,18% → 4,05% | 17,48 → 14,09 | −1,49 punti |
| Sviluppo | 8,98% → 5,30% | 6,90% → 4,43% | 15,90 → 13,14 | +3,92 punti |
| Recente | 4,78% → 4,06% | 4,53% → 3,68% | 4,32 → 3,64 | −1,85 punti |

Il calo massimo è la maggiore perdita rispetto al precedente picco del valore giornaliero. I costi riportati sono arrotondati dopo il calcolo. Sommando le operazioni delle tre simulazioni distinte, la V3.1 esegue 815 ordini e paga 37,71 USD. Il solo avviso porta a 1.149 esecuzioni e 48,04 USD. La sola soglia scende a 486 e 27,55 USD. Con entrambe le regole si arriva a 614 e 30,86 USD. **Il risparmio viene dalla soglia.** In due finestre su tre gli acquisti evitati hanno anche ridotto il rendimento netto.

### Sensibilità alle ipotesi e incertezza

| Finestra | Netto con costi doppi V3.1 → V3.2 | Netto con minimi Kraken V3.1 → V3.2 | Intervallo al 95% della differenza media settimanale standard |
|---|---:|---:|---:|
| Iniziale | +23,21% → +15,12% | +22,85% → +16,76% | da −11,97 a +2,14 punti base |
| Sviluppo | +6,58% → +8,38% | +8,77% → +9,97% | da −4,80 a +5,49 punti base |
| Recente | +2,28% → −0,35% | +3,75% → +0,80% | da −14,08 a +3,19 punti base |

I costi doppi sono dello 0,90% per lato. La prova separata con i minimi Kraken usa lo 0,45% e le condizioni delle coppie osservate il 19 dicembre 2026 applicate retrospettivamente. Le regole storiche possono essere state diverse. Per gli intervalli si usano 4.999 ricampionamenti appaiati di blocchi circolari di quattro settimane. Un punto base equivale a 0,01 punti percentuali. Tutti e tre gli intervalli includono zero. Le finestre precedenti erano già note, anche se le nuove regole sono state fissate prima del confronto.

## Prova separata dal 28 settembre al 14 dicembre 2026

Nelle 11 settimane successive la V3.1 ha perso il **4,41%** e la V3.2 il **2,74%**. L'avviso da solo ha perso il 3,22% e la soglia da sola il 3,65%. Con la V3.2 il calo massimo è sceso dal 4,61% al 2,94% e l'esposizione media dal 7,11% al 4,64%. A volatilità uguale il vantaggio di 1,67 punti diventa uno scarto di −0,07 punti. L'unico avviso seguito da un calo su sei non ha giorni di confronto idonei. Il valore finale della V3.2 è di 972,63 USD, di cui 959,61 liquidi e 13,02 in monete residue.

La prova è retrospettiva. Ogni lunedì il filtro di idoneità considera solo le dieci coppie selezionate il 28 settembre. La [raccolta Kraken](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/) usa sei barre complete di quattro ore per il giorno e l'apertura delle 04.00 UTC per le esecuzioni successive alla decisione. Nelle tre finestre principali si usa invece la prima apertura di 15 minuti con scambi fra le 00.15 e le 01.00 UTC. Per queste differenze e per la durata ridotta, la prova rimane separata. In tutti i casi l'apertura di una barra è un'approssimazione e non garantisce il prezzo ottenibile, la liquidità o lo scarto fra acquisto e vendita.

## Decisione e prossima ipotesi

La V3.2 riduce costi e calo massimo. In entrambe le finestre storiche esterne allo sviluppo fallisce i criteri sul rendimento netto a costi normali e doppi, sul rendimento a volatilità pareggiata e sul limite inferiore dell'intervallo. **Nessuna promozione della V3.2.** Anche la V3.1 resta un riferimento sperimentale. Nessun cambio al ramo operativo, agli ordini o a Telegram.

Per una prova successiva conviene misurare se la complessità delle scelte settimanali vale il costo rispetto a una semplice allocazione nello stesso paniere con rischio deciso usando solo informazioni già disponibili. Un confronto prospettico dovrà mantenere regole e orari comuni e misurare anche le posizioni residue dovute ai minimi d'ordine.

## Riproduzione e controlli

Il [flusso di verifica](../../.github/workflows/brake-study.yml) ha superato 148 test. Su 13.171 prezzi del lunedì la corrispondenza è completa. Lo storico aggiunge 80.659 aperture utilizzabili negli altri giorni. Le nove repliche storiche della V3.1 riconciliano saldi, costi, volumi, esposizione, calo massimo e conteggi degli esiti degli ordini. Il [controllo contabile](audit.py) ricostruisce i panieri, i segnali e 48 conti per 32.969 proposte di ordine e 8.580 esecuzioni simulate. Verifica inoltre valori giornalieri e rendimenti settimanali per lo scenario standard.

Con Python 3.12, le dipendenze del progetto e pytest, dalla radice del ramo di studio si possono scaricare gli archivi temporanei [regime-inputs](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50545735279) e [brake-inputs](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50547218360) nelle omonime cartelle. In loro assenza i comandi di ripristino ricostruiscono gli archivi dai dati pubblici e dalla copia fissata delle barre recenti. Servono diversi gigabyte temporanei e le fonti originali devono coincidere con le impronte registrate.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.regimes.restore_inputs
python -m quant_lab.brake.restore
python -m quant_lab.brake.study
python -m quant_lab.brake.audit
(cd brake-results && sha256sum -c ../quant_lab/brake/evidence/SHA256SUMS)
```

[Impronte dei 66 file](evidence/SHA256SUMS) · [Rendimenti settimanali iniziali](evidence/earlier.csv) · [Sviluppo](evidence/development.csv) · [Periodo recente](evidence/recent.csv) · [Prova separata](evidence/extension.csv)

I CSV indicano il lunedì della settimana. I rendimenti sono frazioni, con le eventuali liquidazioni finali incluse nell'ultima settimana. Le posizioni invendibili rimangono valorizzate separatamente dalla liquidità.
