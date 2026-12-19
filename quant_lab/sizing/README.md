# V3.4 | Quali ordini riesce a eseguire un conto piccolo?

**19 dicembre 2026 · La V3.4 resta in simulazione.** Con 100 EUR il conto è rimasto fermo in tutte le 402 settimane analizzate. Con 250 EUR è riuscito a investire ma il confronto con i pesi uguali è stato condizionato da differenze di rischio. Con 1.000 EUR il rischio è stato più simile e la V3.4 ha reso meno della V3.1 in tutte e tre le finestre in euro. Questi importi servono a collaudare il modello. Nessun risultato stabilisce quanto investire.

[Protocollo fissato prima del test](https://github.com/Zhari97/Trading-bot-System-/blob/8d440998470a76a68c5c544ff4ec950fa6744d64/quant_lab/sizing/PROTOCOL.md) · [Logica](logic.py) · [Test storico su GitHub](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50550556718) · [Risultati dei 360 conti](evidence/accounts.csv) · [Criteri e intervalli](evidence/checks.json)

## Come decide il bot

1. Il lunedì alle 00.00 UTC riparte dal paniere per liquidità e dal filtro di mercato della [V3.1](../regimes/README.md). Il rischio obiettivo si dimezza nelle fasi miste e va a zero durante ribassi o stress.
2. Assegna meno capitale alle monete con maggiore volatilità negli ultimi 60 giorni. Calcola il livello di rischio raggiungibile anche con pesi uguali. Rispetta gli obiettivi massimi del 5% per moneta, 25% complessivo e 8% di volatilità annualizzata prevista.
3. Prova a costruire da zero entrambe le allocazioni con il saldo del singolo conto. Se, dopo l'arrotondamento per difetto, un ordine è troppo piccolo, rimuove la moneta meno liquida e ripete il calcolo. Quando nessun paniere è ammissibile punta alla liquidità.
4. Tiene conto delle monete già possedute. Ogni acquisto deve rispettare i limiti anche se una vendita precedente è saltata. Una posizione non valutabile per mancanza di storico blocca gli acquisti. Il controllo non forza la vendita di residui sotto i minimi.

I conti sono indipendenti. Il saldo cambia nel tempo e può portare a panieri diversi. Il controllo uniforme applica la stessa logica sugli ordini, dividendo in parti uguali il capitale investito. La variante senza controllo usa il paniere intero e scarta i singoli ordini non ammissibili. Ne confrontiamo sia la versione con pesi inversi alla volatilità sia quella a pesi uguali.

## Gli ultimi 64 lunedì confrontabili

Dal 7 luglio 2025 al 28 settembre 2026. Rendimenti netti cumulati con costo ipotizzato dello 0,45% su ogni acquisto e vendita e minimo simulato di 5 unità della valuta di quotazione. La liquidità non rende interessi. Le due serie di prezzi hanno molte date e monete in comune.

| Saldo virtuale | V3.4 | Pesi uguali con controllo | Volatilità senza controllo | V3.1 originale | Calo massimo V3.4 | Esecuzioni V3.4 |
|---|---:|---:|---:|---:|---:|---:|
| 100 EUR | 0,00% | 0,00% | 0,00% | 0,00% | 0,00% | 0 |
| 250 EUR | +3,41% | +3,08% | −1,27% | −1,95% | 1,55% | 14 |
| 1.000 EUR | +1,86% | +2,39% | +2,69% | +2,91% | 4,76% | 79 |
| 100 USD | 0,00% | 0,00% | 0,00% | 0,00% | 0,00% | 0 |
| 250 USD | +2,04% | +3,40% | +0,33% | +0,41% | 2,38% | 18 |
| 1.000 USD | +2,62% | +2,80% | +2,28% | +2,72% | 4,75% | 76 |

**Perché 100 restano quasi sempre fermi.** Il 5% di 100 è esattamente 5. Con un peso obiettivo inferiore al massimo o un solo arrotondamento per difetto, il controvalore può scendere sotto la soglia. Nella finestra USD del 2017–2018 una sola entrata da 5 USD e la successiva vendita hanno prodotto il +4,42%. Un unico episodio dà pochissima informazione.

**Il risultato a 250 EUR è fragile.** L'utile teorico è di 8,52 EUR. Applicando anche i requisiti per coppia osservati in dicembre, il rendimento scende al 2,86% mentre il paniere uniforme sale al 3,48%. A 1.000 EUR in questo scenario la V3.4 rende il 2,62% e la V3.1 il 3,52%. I minimi specifici dell'epoca possono essere diversi. Il minimo di 5 è una scelta prudenziale del simulatore, non una tariffa universale di Kraken.

## Il confronto a rischio simile

![Differenze tra i rischi stimati dopo gli ordini per i conti da 250 e 1.000](comparison.svg)

Stimiamo la volatilità delle quantità effettive dopo gli ordini con i prezzi e il patrimonio disponibili alla decisione. Nelle settimane a budget positivo misuriamo lo scarto assoluto medio tra le stime della V3.4 e del controllo uniforme. La soglia di 0,50 punti annui era stata stabilita come criterio per le verifiche USD. La mostriamo anche in EUR come riferimento. Ridurre lo scarto tra due stime non garantisce perdite minori.

I minimi possono anche impedire di azzerare il rischio. Nel test recente da 1.000 USD, in tutte le 41 settimane con obiettivo di liquidità la V3.4 deteneva ancora piccoli residui, fino a 2,57 USD alla decisione. La simulazione termina con 0,74 USD in monete inclusi nel valore finale.

## Verdetto sui criteri fissati

Nelle 156 settimane USD 2019–inizio 2022 la V3.4 da 1.000 ha reso il 27,10% contro il 22,43% del paniere uniforme e il 25,14% della V3.1. Il suo calo massimo del 5,46% è però maggiore del 5,29% del controllo. Il vantaggio medio settimanale rispetto ai pesi inversi senza controllo resta incerto, con un intervallo al 95% da −0,78 a +3,00 punti base.

Nelle 64 settimane recenti USD da 1.000 il vantaggio medio settimanale sul controllo uniforme ha un intervallo da −3,09 a +2,24 punti base. Raddoppiando i costi la V3.4 rende il 2,19% contro il 2,41% del controllo e il 2,28% della V3.1. Le verifiche USD da 250 falliscono anche il criterio sulla comparabilità del rischio. Nelle conferme EUR passano i due confronti da 250, falliscono entrambi quelli da 1.000. Gli intervalli utilizzano 4.999 ricampionamenti appaiati per blocchi di quattro settimane e sono descrittivi.

**La V3.4 non sostituisce la V3.1.** La parte da conservare è la misurazione di quanto rimane investito dopo gli ordini. La domanda ancora aperta riguarda il costo di ridurre il paniere invece di attendere un ribilanciamento eseguibile. Ogni ulteriore esperimento va tenuto separato dalla prova già fissata.

## Osservazione futura in euro

[Versione isolata](https://github.com/Zhari97/Trading-bot-System-/tree/study/kraken-v34-forward/quant_lab/sizing) · [Controllo preliminare](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50550595974) · [Esecuzioni successive](https://github.com/Zhari97/Trading-bot-System-/actions/workflows/sizing-forward.yml?query=branch%3Astudy%2Fkraken-v34-forward)

Dal 21 dicembre 2026 al 22 marzo 2027 sono previsti 14 controlli del lunedì per 13 settimane. Il primo apre la simulazione. La prima settimana si chiude il 28 dicembre. L'ultimo controllo tenta la liquidazione. Gli aggiornamenti usano solo il ramo dedicato e cambiano esclusivamente la data della richiesta. Il controllo del 19 dicembre ha verificato dieci coppie e [zero settimane concluse](evidence/preflight.json).

Il test mantiene le dieci coppie dell'ultimo paniere EUR della V3.3, verifica ogni settimana i requisiti all'interno di quel gruppo e applica i limiti specifici della coppia fissati nello scenario dedicato. Le 364 giornate [raccolte prima del test](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50550077039) sono integrate con giornate complete di sei barre pubbliche di quattro ore. Le esecuzioni simulate usano l'apertura delle 04.00 UTC, letta soltanto a barra terminata. Si confrontano i dati con l'osservazione precedente e si arresta la prova in caso di revisione. I rendimenti intermedi di riepilogo comprendono solo le settimane concluse. Nessun ordine viene trasmesso.

## Riproduzione

I dati storici e le finestre sono quelli della [V3.3](../selection/README.md). Le aperture delle barre approssimano l'esecuzione, senza garanzia sulla liquidità disponibile. Si usano 15 minuti per le finestre lunghe e quattro ore per quella separata. Fonti pubbliche Kraken per [prezzi](https://docs.kraken.com/api-reference/market-data/get-ohlc-data) e [metadati](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs).

I file settimanali contengono i rendimenti in frazioni e le stime di rischio annualizzate. Le colonne v34, equal, raw_vol, raw_equal e legacy identificano, nell'ordine, V3.4, uniforme, volatilità senza controllo, uniforme senza controllo e V3.1. Ogni conto riparte dal capitale indicato nella propria finestra.

| Serie | Periodi e risultati settimanali |
|---|---|
| USD | [2017–2018](evidence/usd_early.csv) · [2019–2022](evidence/usd_earlier.csv) · [Sviluppo](evidence/usd_development.csv) · [Recente](evidence/usd_recent.csv) · [11 settimane separate](evidence/usd_extension.csv) |
| EUR | [2019–2022](evidence/eur_earlier.csv) · [Sviluppo](evidence/eur_development.csv) · [Recente](evidence/eur_recent.csv) |

La [verifica contabile](evidence/audit.json) ricostruisce 146.788 proposte e 26.767 esecuzioni. Le 24 repliche storiche da 1.000 della V3.1 coincidono con la V3.3. I 378 file di risultato coincidono tra ambiente locale e GitHub. Dalla radice del progetto con Python 3.12 e le stesse dipendenze e cartelle dati della V3.3, il [flusso storico](../../.github/workflows/sizing-study.yml) è riproducibile con questi comandi.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.regimes.restore_inputs
python -m quant_lab.brake.restore
python -m quant_lab.selection.restore
python -m quant_lab.sizing.study
python -m quant_lab.sizing.audit
(cd sizing-results && sha256sum -c ../quant_lab/sizing/evidence/SHA256SUMS)
```
