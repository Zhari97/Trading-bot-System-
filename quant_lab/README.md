# V3 | Conviene scegliere le singole criptovalute?

**20 dicembre 2026** · [Ordini piccoli, attesa o riduzione del paniere](rebalance/README.md). La V3.4 è avanti in sette confronti principali su otto, ma nessuna politica supera tutti i criteri. La prova futura in EUR resta invariata.

**Aggiornamento V3.4** · [Rischio e ordini con 100, 250 e 1.000 unità virtuali](sizing/README.md). La V3.4 non supera i criteri storici. La prova in euro del 21 dicembre 2026 – 22 marzo 2027 resta isolata.

**Aggiornamento V3.3** · [Selezione delle monete a rischio comparabile](selection/README.md). La metà più forte batte il paniere semplice solo in una delle sette finestre lunghe. Il risultato cambia con i minimi di ordine. La V3.1 resta il riferimento di ricerca.

**Aggiornamento V3.2** · [Avviso giornaliero e soglia sugli acquisti](brake/README.md). Il calo massimo si riduce, ma il rendimento a volatilità comparabile rimane inferiore alla V3.1 nelle due finestre storiche esterne allo sviluppo.

**Aggiornamento V3.1** · [Prova su 402 settimane con paniere dinamico, fasi di mercato e minimi d'ordine](regimes/README.md). Il rapporto qui sotto conserva il primo esperimento della V3.0.

**Verdetto del 19 dicembre 2026. La selezione per tendenza non supera i due controlli.** Il prototipo ha reso il 19,42% cumulato in 182 settimane. Distribuire la stessa esposizione obiettivo fra tutte le monete idonee in base alla volatilità ha reso il 22,23%, con un calo massimo leggermente minore. L'esperimento resta separato da V1 e V2.

[Protocollo fissato prima della raccolta](https://github.com/Zhari97/Trading-bot-System-/blob/c31326a89f5a08fb5bc6d9c29c527e3f44f8563c/quant_lab/PROTOCOL.md) · [Motore](model.py) · [Esecuzione verificata](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50544672475) · [Risultati completi](evidence/summary.json)

![Rendimento netto settimanale cumulato della V3 e dei due controlli dal 3 gennaio 2022 al 30 giugno 2025](curve.svg)

## Cosa ha fatto il bot

Ogni lunedì il motore usa le giornate già chiuse per rispondere a tre domande.

1. **Quali monete sono in tendenza?** Si valutano le variazioni degli ultimi 30, 90 e 365 giorni. Con tre variazioni positive si prende il peso di base, con due positive e una negativa un terzo. Se prevalgono le variazioni negative il capitale resta liquido.
2. **Quanto pesa ciascuna posizione?** Più un prezzo oscilla, più il peso scende. Il massimo obiettivo per moneta è il 5%. Servono dati sufficienti e una soglia di liquidità.
3. **Quanto rischio si sta sommando?** Il motore stima le covarianze degli ultimi 60 rendimenti giornalieri e riduce i pesi insieme se la volatilità stimata supera l'8% annuo o l'esposizione obiettivo supera il 25%. La volatilità stimata è una misura del rischio, non un tetto alle perdite. I prezzi possono cambiare prima e dopo l'esecuzione.

Il [26 maggio 2025](evidence/diagnostics.json) sette posizioni avrebbero impegnato il 23,87% del portafoglio. Il limite di rischio ha ridotto l'obiettivo al **15,62%**. In tutto, il limite è scattato 27 settimane su 182. In 26 settimane il portafoglio V3 puntava interamente alla liquidità.

## Quanto ha contato l'esposizione

Simulazione spot su Kraken, senza leva né vendite allo scoperto, da 1.000 USD virtuali. Costi ipotizzati dello 0,45% del controvalore su ogni acquisto e vendita. Gli ordini vengono calcolati sui prezzi già disponibili. Le esecuzioni usano l'apertura della prima barra con scambi nella finestra dalle 00.15 alle 01.00 UTC. Il saldo finale include la liquidazione. Gli importi sono simulati.

| Metodo | Saldo finale | Netto cumulato | Calo massimo giornaliero dal picco | Esposizione media | Costi |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 con selezione delle monete | 1.194,21 USD | +19,42% | 5,70% | 6,48% | 28,94 USD |
| Stessa esposizione obiettivo, distribuita per rischio | 1.222,32 USD | +22,23% | 5,50% | 6,48% | 22,92 USD |
| Tutte le monete idonee con i limiti di rischio, senza filtro di tendenza | 1.303,33 USD | +30,33% | 11,82% | 14,31% | 20,13 USD |
| Intera somma in liquidità senza interessi | 1.000,00 USD | 0% | 0% | 0% | 0 USD |

Il controllo principale senza filtro ha perso di più nel ribasso del 2022 e investito in media oltre il doppio della V3. Confrontarlo con la V3 mescola l'effetto della scelta dei titoli e quello della quota investita. Il controllo a esposizione abbinata conserva la decisione della V3 su **quanto** investire, poi ripartisce quel totale fra tutte le monete idonee secondo i pesi di base. Si confrontano così due modi di scegliere **dove** investire. Volatilità, costi e pesi realizzati possono differire.

| Periodo | V3 | Esposizione abbinata | Senza filtro |
| --- | ---: | ---: | ---: |
| 2022 dal 3 gennaio | −2,38% | −1,76% | −11,30% |
| 2023 | +5,84% | +7,61% | +19,57% |
| 2024 | +13,82% | +14,34% | +21,44% |
| 2025 fino al 30 giugno | +1,55% | +1,12% | +1,19% |

## Quanto è solido il risultato?

Lo scarto cumulato della V3 è di **−10,91 punti percentuali** sul controllo principale e **−2,81 punti** su quello a esposizione abbinata. Ricampionando le settimane insieme per blocchi di quattro, gli intervalli centrali al 95% della differenza media settimanale includono lo zero in entrambi i confronti. Sul controllo principale vanno da −17,17 a +6,43 punti base per settimana. Su quello a esposizione abbinata vanno da −4,68 a +1,75. La prova non dimostra né un vantaggio né un'inferiorità stabile.

| Costo simulato per lato | V3 | Esposizione abbinata | Senza filtro |
| --- | ---: | ---: | ---: |
| 0% | +22,68% | +24,83% | +32,79% |
| 0,45% | +19,42% | +22,23% | +30,33% |
| 0,90% | +16,25% | +19,68% | +27,92% |

Anche a costi nulli, la V3 rimane dietro. In una verifica descrittiva successiva, azzerare i rendimenti delle tre settimane migliori della V3 abbassa il suo rendimento composto al 4,17%. Questa misura descrive la concentrazione dei risultati. Le tre settimane sono state individuate dopo la prova.

## Limiti e prossima ipotesi

- Il paniere di dicembre 2026 introduce un possibile errore di selezione. Otto mercati su dieci risultano idonei almeno una volta. HYPE è assente, BNB ha una storia troppo corta. L'analisi storica non equivale a una conferma su dati futuri.
- Il simulatore consente frazioni arbitrariamente piccole e non riproduce il book, gli arrotondamenti o i minimi operativi. Dei 630 scambi simulati della V3, **149 valgono meno di 1 USD**. Il controllo a esposizione abbinata ne ha 213 su 984. Il controllo senza filtro ne ha 303 su 1.052.
- La prova cambia orizzonte, gestione del portafoglio e modalità di uscita rispetto alla V1 e alla V2. Non permette di stabilire se la V3 le superi. I due registri esistenti continuano senza modifiche.
- Prima di provare nuovi segnali, la domanda più utile è se il filtro possa decidere la quota complessiva investita meglio di una quota costante di rischio, con soglie minime realistiche e un paniere costruito con i dati disponibili a ciascuna data. Questa nuova ipotesi richiede una prova separata.

## Da dove vengono le idee

[AQR](https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JoI-Working-Your-Tail-Off-Active-Strategies-Versus-Direct-Hedging.pdf) descrive una combinazione di tendenze a uno, tre e dodici mesi su altri mercati. [Man AHL](https://www.man.com/insights/in-crypto-we-trend) discute la volatilità, i costi e la diversificazione tra criptovalute. [Two Sigma](https://www.twosigma.com/businesses/investment-management/) descrive la costruzione del portafoglio combinando previsioni, rischi e costi. Le soglie, le formule operative, i controlli e il codice sono scelte del progetto. Nessun accesso a modelli proprietari o hardware quantistico.

## Riproduzione

Dalla radice del ramo di ricerca, installare le dipendenze in requirements.txt e pytest. Il primo comando di raccolta legge i file pubblici Kraken e ne controlla le impronte. L'esperimento si arresta se il contenuto è diverso da quello fissato.

```bash
python -m pytest -q tests entry_study direction_study shadow_v2 quant_lab
python -m quant_lab.capture
python -m quant_lab.evaluate
python -m quant_lab.verify
```

[Acquisizione](https://github.com/Zhari97/Trading-bot-System-/actions/runs/50544346181) · [Dati e impronte](evidence/manifest.json) · [Rendimenti settimanali in frazioni](evidence/weekly.csv) · [Verifiche dei registri](evidence/audit.json) · [Impronte dei file prodotti](evidence/SHA256SUMS)

Il controllo separato ricalcola i pesi e ricostruisce liquidità, posizioni, costi e valore giornaliero dai movimenti. Il file CSV qui conservato usa terminatori di riga LF. Le impronte dei file prodotti si riferiscono agli originali del processo automatico.
