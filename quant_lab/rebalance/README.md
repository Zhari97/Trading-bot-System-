# Ordini piccoli | Aspettare o ridurre il paniere?

**20 dicembre 2026 · Conserviamo la V3.4 come prova in simulazione.** Ridurre il numero di monete ha reso più dell'attesa in sette degli otto confronti principali. Lo stesso conteggio vale a costi doppi e nel test con i vincoli specifici delle coppie. Tutti gli intervalli al 95% della differenza media settimanale includono però lo zero. Con 250 euro o dollari le strategie hanno assunto rischi troppo diversi per attribuire il risultato alla sola politica sugli ordini.

[Protocollo fissato prima del confronto](https://github.com/Zhari97/Trading-bot-System-/blob/866366bbcb3e502351b852b5e8ae9b44803ca446/quant_lab/rebalance/PROTOCOL.md) · [Esecuzione verificata](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50609626950) · [288 conti simulati](evidence/accounts.csv) · [Criteri e confronti](evidence/summary.json)

## Il caso dei 250 euro

Nelle 64 settimane dal 7 luglio 2025 al 28 settembre 2026, la V3.4 ha chiuso con **258,52 EUR**, interamente liquidi. La variante che aspetta ha chiuso con **245,22 EUR**, di cui circa 5,96 in monete residue. Entrambe hanno eseguito 14 operazioni. L'attesa ha risparmiato 0,21 EUR sui costi simulati ma ha subito un calo massimo del 5,65% contro l'1,55% della V3.4.

![Andamento del conto da 250 EUR e monete residue quando il bot puntava alla liquidità](evidence/eur250.svg)

Il 10 novembre 2025, nel conto che aspetta, solo la vendita di Litecoin superava il minimo ipotizzato. I quattro ordini rimanenti erano ciascuno sotto 5 EUR. Insieme valevano **16,12 EUR** ai prezzi noti alla decisione. La dimensione minima si applicava a ogni coppia separatamente. Nelle 41 settimane in cui il segnale chiedeva di uscire, il portafoglio che aspettava conservava sempre qualche moneta. Il paniere ridotto riusciva a uscire tutte le volte. Il grafico usa i [valori settimanali](evidence/eur250.csv) e separa il saldo di fine settimana dai residui stimati subito dopo gli ordini del lunedì.

La soglia di 5 EUR è un'ipotesi del simulatore. Nello scenario con anche le [quantità e precisioni per coppia](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs) osservate il 19 dicembre 2026, il vantaggio della V3.4 scende da 5,32 a 1,93 punti. In questo scenario la V3.4 rende il 2,86% e l'attesa lo 0,93%. I requisiti rilevati a dicembre potrebbero differire da quelli applicati durante il periodo simulato.

## Cosa cambia tra le due strategie

Il confronto principale mantiene lo stesso controllo del rischio prima degli acquisti. La V3.4 restringe il paniere, partendo dalle monete meno liquide, finché le posizioni teoriche sono ammissibili. La variante di attesa conserva l'intero paniere tra gli obiettivi e salta i singoli ordini troppo piccoli. La settimana dopo riparte dalle posizioni effettive e dai nuovi obiettivi. Gli ordini vecchi scadono.

Abbiamo ripetuto entrambe le versioni anche senza la verifica aggiuntiva sul rischio degli acquisti, mantenendo i vincoli sugli importi e sul denaro disponibile. Con 250 EUR nel periodo recente il controllo ha migliorato il risultato del paniere ridotto di 2,28 punti. Con 1.000 EUR nello stesso periodo lo ha ridotto di 0,81 punti. Le quattro combinazioni permettono di separare l'effetto di questo controllo dalla scelta del paniere.

## Otto confronti principali

Rendimenti cumulati al netto del costo ipotizzato dello 0,45% per lato. Ogni finestra riparte dal capitale indicato. Lo scarto di rischio è la media assoluta delle differenze di volatilità annualizzata stimate sui lotti dopo gli ordini, in punti percentuali, nelle settimane a budget positivo. L'ultima colonna misura la differenza di rendimento medio settimanale dell'attesa rispetto alla V3.4 in punti base.

| Finestra | Saldo | V3.4 | Attesa | Scarto di rischio | Intervallo al 95% |
|---|---:|---:|---:|---:|---:|
| [2019 – inizio 2022](evidence/eur_earlier.csv) | 250 EUR | +21,00% | +20,15% | 2,48 | da −8,23 a +7,84 |
| 2019 – inizio 2022 | 1.000 EUR | +25,48% | +23,46% | 0,18 | da −2,56 a +0,20 |
| [Luglio 2025 – settembre 2026](evidence/eur_recent.csv) | 250 EUR | +3,41% | −1,91% | 2,89 | da −18,22 a +0,92 |
| Luglio 2025 – settembre 2026 | 1.000 EUR | +1,86% | +1,78% | 0,21 | da −1,23 a +0,96 |
| [2019 – inizio 2022](evidence/usd_earlier.csv) | 250 USD | +21,90% | +26,41% | 2,21 | da −4,38 a +8,84 |
| 2019 – inizio 2022 | 1.000 USD | +27,10% | +25,70% | 0,17 | da −2,52 a +0,77 |
| [Luglio 2025 – settembre 2026](evidence/usd_recent.csv) | 250 USD | +2,04% | +0,33% | 3,61 | da −11,09 a +3,71 |
| Luglio 2025 – settembre 2026 | 1.000 USD | +2,62% | +2,43% | 0,40 | da −1,69 a +1,08 |

Tutti e quattro i conti da 1.000 rispettano la soglia per lo scarto di rischio di 0,50 punti. Tutti e quattro quelli da 250 la superano. Con 100 EUR entrambe le strategie hanno effettuato zero operazioni nelle tre finestre per un totale di 402 settimane. I risultati riguardano simulazioni retrospettive già esaminate e correlate. La cifra di 1.000 è una dimensione di prova. Il test non stabilisce un importo adatto da investire.

## Verifica e riproduzione

I dati di [sviluppo EUR](evidence/eur_development.csv), [sviluppo USD](evidence/usd_development.csv), [2017–2018 USD](evidence/usd_early.csv) e le [11 settimane separate](evidence/usd_extension.csv) restano controlli secondari. Nel periodo di sviluppo EUR, due conti da 250 con riduzione del paniere senza verifica incrementale hanno 13 osservazioni ciascuno con rischio non stimabile per una posizione residua MATIC/EUR. Il [verificatore](evidence/audit.json) le elenca separatamente. Un prezzo contabile azzerato dopo sette giorni senza quotazioni non implica rischio nullo. Le simulazioni non ricostruiscono conversioni o migrazioni di token.

Tutti i 144 conti di riferimento coincidono con la [V3.4](../sizing/README.md) per saldi, volumi, costi e altre misure salvate. Sono stati controllati anche i rendimenti settimanali dello scenario standard. Sono state riconciliate 109.242 proposte d'ordine e 21.743 esecuzioni. Il calcolo locale coincide con i 299 file prodotti su GitHub.

Con le dipendenze e gli archivi della V3.4 già ripristinati, eseguire dalla radice del progetto i comandi seguenti.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.rebalance.study
python -m quant_lab.rebalance.audit
(cd rebalance-results && sha256sum -c ../quant_lab/rebalance/evidence/SHA256SUMS)
python quant_lab/rebalance/evidence/figure.py rebalance-results quant_lab/rebalance/evidence
```

Nei CSV i rendimenti e i rischi settimanali registrati sono frazioni, con il rischio espresso su base annualizzata. Le colonne trim e wait corrispondono al paniere ridotto e all'attesa con controllo. Le colonne trim_only e full sono i due casi senza verifica aggiuntiva. Le stime al 95% usano 4.999 ricampionamenti appaiati per blocchi di quattro settimane. Nessuna regola della prova prospettica in EUR è stata modificata.
