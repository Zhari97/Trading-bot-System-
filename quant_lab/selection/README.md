# V3.3 | Conviene comprare solo le monete più forti?

**19 dicembre 2026 · La V3.3 non supera la prova.** Comprare la metà più forte del paniere ha battuto la ripartizione uniforme in una sola delle sette finestre da almeno 64 settimane. Nella finestra favorevole il vantaggio dipende in gran parte da quali ordini vengono eseguiti. La V3.1 resta il riferimento per la ricerca. Tutti i risultati sono simulati.

[Regole fissate prima del confronto](https://github.com/Zhari97/Trading-bot-System-/blob/82fc1a28c4f7d5eb126f351d1707b7c632a1a6cb/quant_lab/selection/PROTOCOL.md) · [Logica](logic.py) · [Esecuzione su GitHub](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50549230592) · [Risultati completi](evidence/summary.json) · [Verifiche aggiuntive](evidence/diagnostic.json)

## Il caso decisivo dei 4,79 dollari

Il 7 luglio 2025 i tre conti puntavano al 4,05% di volatilità annualizzata. Con 1.000 USD virtuali il paniere semplice ha proposto dieci acquisti da circa **4,79 USD** ciascuno. Con il minimo ipotetico di 5 USD nessuno è passato. La V3.3 ha eseguito cinque acquisti da circa **11,90 USD** ciascuno. A fine settimana era avanti di 1,10 punti percentuali. Sull'intero periodo il vantaggio è stato di 1,52 punti.

![Tre confronti fra V3.3 e paniere semplice sulle stesse 64 settimane in dollari](comparison.svg)

Abbiamo ripetuto i calcoli togliendo il minimo di 5 USD a entrambe le versioni. Questa verifica esplorativa mantiene quantità arrotondate, costi e prezzi. Le esecuzioni del paniere semplice salgono da 85 a 265, quelle della V3.3 da 71 a 137. Il vantaggio della selezione si riduce a **0,18 punti**. Applicando invece anche le regole specifiche delle coppie osservate il 19 dicembre, la V3.3 passa **1,51 punti sotto** il paniere. Sono scenari alternativi. Il minimo di 5 USD è un'ipotesi del simulatore e i requisiti osservati a dicembre potrebbero differire da quelli storici.

## Come abbiamo confrontato i portafogli

Il lunedì alle 00.00 UTC la [V3.1](../regimes/README.md) stabilisce il paniere e quando investire. Le tre strategie principali usano le stesse settimane, lo stesso paniere di partenza e lo stesso rischio obiettivo. La domanda riguarda la ripartizione fra le monete.

- **V3.3** ordina le monete per la variazione fra 365 e 30 giorni prima dell'ultima chiusura nota. Distribuisce in parti uguali il capitale investito nella metà più forte. La scelta di saltare il mese più recente si ispira al [metodo pubblico di Kenneth French](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_10_port_form_pr_12_2.html), qui adattato a una decisione settimanale sulle criptovalute.
- **Paniere semplice** investe in parti uguali in tutte le monete idonee.
- **V3.1 a rischio comune** conserva le proporzioni della V3.1 e riduce l'ammontare complessivo quando serve per rendere possibile il confronto.

Si stimano le covarianze con gli ultimi 60 rendimenti giornalieri completi. Il rischio comune è il minore fra la previsione della V3.1 e il livello raggiungibile da tutte e tre le composizioni, con massimi del 5% per moneta, 25% totale e 8% di volatilità prevista. La parte restante rimane liquida. Niente leva o vendite allo scoperto.

Ogni finestra riparte da 1.000 unità della propria valuta. I risultati sono rendimenti cumulati al netto dei costi ipotizzati dello 0,45% per lato. Le posizioni residue rimangono valorizzate separatamente dalla liquidità. Gli scarti sono calcolati prima dell'arrotondamento.

| Finestra | Settimane con scelta / totali | V3.3 | Paniere semplice | V3.1 a rischio comune | V3.3 meno paniere |
|---|---:|---:|---:|---:|---:|
| [USD 2017–2018](evidence/usd_early.csv) | 26 / 104 | +6,54% | +11,56% | +12,10% | −5,03 punti |
| [USD 2019 – inizio 2022](evidence/usd_earlier.csv) | 97 / 156 | +19,80% | +20,96% | +26,26% | −1,16 punti |
| [USD 2022 – giu 2025 · sviluppo](evidence/usd_development.csv) | 105 / 182 | +0,96% | +6,96% | +8,32% | −6,00 punti |
| [USD lug 2025 – set 2026](evidence/usd_recent.csv) | 23 / 64 | +3,62% | +2,10% | +2,72% | +1,52 punti |
| [EUR 2019 – inizio 2022](evidence/eur_earlier.csv) | 100 / 156 | +21,99% | +22,55% | +28,42% | −0,56 punti |
| [EUR 2022 – giu 2025](evidence/eur_development.csv) | 105 / 182 | +4,72% | +10,23% | +10,84% | −5,51 punti |
| [EUR lug 2025 – set 2026](evidence/eur_recent.csv) | 23 / 64 | +1,32% | +3,03% | +2,84% | −1,70 punti |

Le settimane con scelta richiedono un obiettivo positivo e almeno due monete. Nei 104 lunedì del 2017–2018 il bot prevedeva liquidità in 70 casi e disponeva di una sola moneta in altri otto. Le coppie in euro sono scelte sui volumi in euro. Si tratta di prezzi e panieri ricostruiti separatamente, con molte monete e date in comune. Le sette finestre non sono sette repliche indipendenti.

**Prova separata.** [Dal 28 settembre al 14 dicembre 2026](evidence/usd_extension.csv) la V3.3 ha perso il 3,52%, il paniere il 4,25% e la V3.1 il 4,41%. Solo sette settimane su undici consentono di scegliere. Qui si usano le dieci coppie iniziali e l'apertura delle 04.00 UTC della [V3.2](../brake/README.md). La finestra è troppo breve e le condizioni diverse impediscono di sommarla alle altre.

## Rischio effettivo e criteri di verifica

Nei conti principali il rischio **obiettivo** coincide entro la precisione numerica. Dopo gli ordini abbiamo rivalutato i lotti detenuti, inclusi i residui, con le chiusure e il patrimonio disponibili prima degli ordini. La differenza assoluta media fra le due stime di rischio nelle settimane attive è di 0,66 punti nella finestra recente USD, con un massimo di 4,05. La volatilità annualizzata poi osservata sui rendimenti settimanali è stata del 5,02% per la V3.3 e del 5,06% per il paniere.

| Verifiche previste in USD | 2019 – inizio 2022 | Luglio 2025 – settembre 2026 |
|---|---:|---:|
| Calo massimo dal picco giornaliero, V3.3 / paniere | 5,80% / 5,76% | 5,15% / 4,71% |
| Costi standard in USD, V3.3 / paniere | 21,89 / 15,51 | 5,32 / 4,35 |
| Netto a costi doppi, V3.3 / paniere / V3.1 a rischio comune | +17,46% / +19,04% / +24,31% | +3,08% / +1,66% / +2,28% |
| Intervallo al 95% contro il paniere, punti base a settimana | da −6,46 a +6,40 | da −2,52 a +8,71 |
| Intervallo al 95% contro la V3.1 a rischio comune, punti base a settimana | da −10,17 a +3,90 | da −3,72 a +7,58 |

Gli intervalli riguardano il vantaggio medio settimanale netto a costi standard. Sono descrittivi e derivano da 4.999 ricampionamenti appaiati per blocchi circolari di quattro settimane. Un punto base corrisponde a 0,01 punti percentuali. Tutti e quattro gli intervalli includono zero. Il calo massimo è più ampio in entrambe le finestre principali e mancano entrambe le conferme in euro. La V3.3 fallisce quindi i criteri fissati in anticipo.

## Che cosa ci dicono gli ingressi

Nelle 64 settimane recenti USD ci sono state 41 settimane con obiettivo in liquidità, nove senza nuove entrate nella selezione e **14 con nuove entrate**. Confrontando i nuovi ingressi con le monete escluse dal prezzo simulato di un lunedì a quello successivo, la V3.3 ha avuto la meglio otto volte. Il vantaggio medio per settimana di ingresso è di 5,23 punti. In euro si ferma a 0,04 punti con cinque successi su sedici.

Il risultato in dollari dipende molto dal 3 novembre 2025. ZEC era l'unica nuova selezionata e il rendimento teorico settimanale al netto dei costi è stato +49,14%, contro −11,33% per la media delle escluse. In una verifica aggiuntiva senza questa settimana il vantaggio medio scende da 5,23 a 0,98 punti. L'indicatore assume pari importi per moneta e nessuna soglia, perciò descrive il segnale prima del dimensionamento e dei vincoli. I rendimenti dei conti includono tutte le settimane.

Come controllo separato, il paniere continuo punta al 4% di volatilità annualizzata anche quando la V3.1 vuole liquidità. Nelle 64 settimane recenti USD ha reso in media −3,85 punti base settimanali quando il filtro era fuori mercato e +7,39 quando era attivo. Nello sviluppo USD le due medie sono invece +3,48 e +3,32 punti base. Questa distinzione da sola non prova un vantaggio nella scelta del momento di ingresso.

## Cosa conservare per il prossimo esperimento

In un [confronto esplorativo aggiuntivo](evidence/incumbent.json) la V3.1 ridimensionata supera il paniere in sei finestre lunghe su sette. Gli intervalli escludono zero solo nelle due finestre 2019–inizio 2022, che coprono le stesse date. Il prossimo esperimento può verificare se i pesi basati sulla volatilità giustificano il costo rispetto ai pesi uguali, imponendo a entrambi ordini eseguibili prima di fissare il capitale da impiegare. Serve una verifica su dati futuri per valutare la tenuta fuori dai periodi già esaminati. Nessun sistema di trading o invio di messaggi è stato attivato.

## Dati e riproduzione

- I dati provengono dagli [archivi pubblici Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data). Le serie aggiuntive includono 42 coppie selezionate almeno una volta. Si usano le giornate complete precedenti e la prima apertura di 15 minuti con scambi fra le 00.15 e le 01.00 UTC, salvo la prova separata. L'apertura di una barra non garantisce il prezzo realmente ottenibile.
- La prova con [vincoli per coppia](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs) aggiunge ai 5 USD o EUR la quantità minima, il minimo di controvalore e la precisione osservati. Per le coppie prive di metadati si conservano le ipotesi standard. Le eccezioni sono elencate nei [dati USD originari](../regimes/locked.json) e nel [nuovo elenco](locked.json).
- Per un prezzo mancante si riusa l'ultima chiusura fino a sette giorni e poi si valuta la posizione a zero finché non torna un prezzo. Nello scenario standard questa convenzione interessa il solo controllo continuo, con 358 valutazioni a zero nel periodo di sviluppo USD. I risultati restano sensibili alla copertura dell'archivio e alle migrazioni di token.
- I [120 conti verificati](evidence/audit.json) coprono otto finestre, cinque portafogli e tre ipotesi di esecuzione. Si riconciliano 72.531 proposte d'ordine e 20.004 esecuzioni. Le dodici repliche della V3.1 originale sui dati USD già studiati coincidono con il test precedente. I 155 file della prova sono identici fra calcolo locale ed esecuzione GitHub. I CSV riportano rendimenti settimanali e rischi annualizzati in frazioni. Le colonne v33, equal, incumbent, legacy e steady indicano rispettivamente V3.3, paniere semplice, V3.1 a rischio comune, V3.1 originale e controllo continuo.

Dalla radice del ramo di studio con Python 3.12, le dipendenze del progetto e pytest, si possono estrarre [regime-inputs](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50545735279), [brake-inputs](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50547218360) e [selection-inputs](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50548756917) nelle cartelle omonime. Se gli archivi temporanei sono scaduti, i comandi di ripristino richiedono diversi gigabyte temporanei e ricostruiscono i dati quando le fonti coincidono con le impronte fissate.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.regimes.restore_inputs
python -m quant_lab.brake.restore
python -m quant_lab.selection.restore
python -m quant_lab.selection.study
python -m quant_lab.selection.audit
python -m quant_lab.selection.diagnostic
(cd selection-results && sha256sum -c ../quant_lab/selection/evidence/SHA256SUMS)
python -m quant_lab.selection.evidence.compare_incumbent
```

[Flusso di verifica](../../.github/workflows/selection-study.yml) · [Impronte dei risultati](evidence/SHA256SUMS) · [Confronto aggiuntivo della V3.1](evidence/compare_incumbent.py)
