# V3.1 | Quanto investire e quando cambiare strategia

Il primo test V3 ha suggerito che il livello complessivo di esposizione meritava una verifica separata dalla scelta delle monete. Fissiamo qui la prova prima di calcolare i nuovi rendimenti. Spot in USD, liquidità senza interessi, nessuna leva o posizione corta. La V3.0 rimane riproducibile e il confronto V1–V2 non cambia.

## Campioni

Si riparte con 1.000 USD virtuali in ognuno dei seguenti intervalli. Le date del lunedì finale indicano la liquidazione.

| Finestra UTC | Settimane | Uso |
| --- | ---: | --- |
| 7 gennaio 2019 – 3 gennaio 2022 | 156 | Verifica storica su anni precedenti al primo test V3 |
| 3 gennaio 2022 – 30 giugno 2025 | 182 | Sviluppo sul periodo già visto dalla V3 |
| 7 luglio 2025 – 28 settembre 2026 | 64 | Confronto recente separato, con periodi già esaminati per altre strategie |

La prima e la terza finestra verificano la stabilità su periodi distinti. Non costituiscono una conferma prospettica. La seconda non deve decidere la promozione. Nessun aggiustamento dei parametri dopo aver visto i risultati.

## Paniere settimanale e rischio

- Alle 00.00 UTC del lunedì, usare solo giornate terminate. Ricostruire dall'archivio Kraken tutte le coppie spot USD disponibili, escludendo un elenco prefissato di valute, stablecoin, metalli e duplicati. Non usare la lista delle monete oggi negoziabili per scegliere i titoli storici.
- Richiedere 366 chiusure giornaliere consecutive, volatilità positiva e mediana degli ultimi 30 controvalori giornalieri di almeno 1 milione di USD. Approssimare il controvalore con chiusura giornaliera per volume. Scegliere al massimo le prime dieci per quella mediana, poi in ordine alfabetico in caso di parità. Dipendiamo dalla copertura dell'archivio, inclusi eventuali mercati non più disponibili.
- Mantenere i pesi di base della V3.0. Il singolo obiettivo è il minore tra 5% e 0,025 diviso per la volatilità annualizzata a 60 giorni. Ridimensionare insieme per restare entro 25% di capitale e 8% di volatilità annualizzata stimata, con covarianze negative poste a zero. Questi limiti si applicano ai pesi desiderati. Scarti di prezzo, quantità minime e ordini saltati possono alterare l'esposizione effettiva.

## Regola V3.1

1. Senza 200 chiusure consecutive del Bitcoin o senza asset idonei, obiettivo in liquidità. In caso di calo del Bitcoin di almeno il 15% in sette giorni, oppure di una sua volatilità annualizzata a 20 giorni almeno del 100%, obiettivo in liquidità per stress.
2. In fase rialzista, Bitcoin sopra la propria media a 200 giorni e almeno il 60% del paniere sopra la rispettiva media, usare il portafoglio di rischio intero. In fase ribassista, Bitcoin sotto la media e al massimo il 40% del paniere sopra la media, obiettivo in liquidità.
3. Negli altri casi usare metà di ogni peso di rischio. Solo in queste fasi miste provare il ritorno alla media. Calcolare lo scarto dell'ultima chiusura dalla media delle 20 precedenti in deviazioni standard campionarie. Dividere per −2 e limitare tra −1 e 1, con zero in assenza di variazione. Sottrarre la media ponderata degli scarti trasformati e moltiplicare il mezzo peso per uno più un quarto dello scarto centrato. Le monete relativamente deboli ricevono più peso, a esposizione totale desiderata invariata.

## Confronti ed esecuzione

Il controllo principale usa sempre metà portafoglio di rischio, anche durante i ribassi. Il secondo applica gli stessi regimi della V3.1 senza il ritorno alla media. Il terzo ricalcola il segnale individuale della V3.0 sul medesimo paniere variabile e con le medesime condizioni. Mostrare anche il rischio intero e la liquidità come riferimenti. Nessun modello statistico appreso su questi esiti.

Quantità decise sulle chiusure già note e arrotondate per difetto a otto decimali. Minimo ipotetico di 5 USD sia al calcolo sia all'esecuzione, anche per vendere. Prima apertura con scambi dalle 00.15 alle 01.00 UTC incluse. Gestire in ordine temporale, vendite prima degli acquisti a parità di orario. Saltare senza anticipare prezzi, incassare vendite ineseguite o creare debito. Per un titolo uscito dal paniere tentare la vendita fino a esaurimento. Conservare gli importi troppo piccoli per uscire.

Valutare ogni giorno contante e posizioni, riportando separatamente i residui finali. Senza una nuova chiusura, usare l'ultima disponibile per non più di sette giorni e poi valutare a zero fino al ritorno di un prezzo. All'ultima liquidazione valutare gli eventuali residui alla chiusura precedente. Mostrare anche il risultato del solo contante finale. Costo standard ipotizzato 0,45% del controvalore per lato, ripetere a 0,90% per lato. In una terza simulazione applicare al costo standard anche la quantità minima, il controvalore minimo e la precisione della coppia rilevati oggi dall'API pubblica dove presenti, conservando il minimo prudenziale di 5 USD. Segnalare le coppie senza regole osservabili. Questa simulazione serve solo a studiare l'eseguibilità con parametri recenti.

## Criterio di giudizio

Riportare rendimento netto cumulato, calo massimo del valore giornaliero, esposizione, costi, scambi, ordini scartati e residui. Separare le settimane per regime. Misurare il contributo del ritorno alla media confrontando i due portafogli a pari regimi. Per ciascun confronto usare la differenza dei rendimenti netti settimanali, ricampionati insieme in blocchi circolari di quattro settimane per 4.999 volte con il metodo della V3.0. Gli intervalli al 95% sono descrittivi.

Per proseguire con la versione completa richiedere nelle due finestre di stabilità rendimento positivo anche a costi doppi, rendimento standard superiore a rischio dimezzato, regimi senza ritorno alla media e V3.0 ricalcolata, calo massimo non maggiore del rischio dimezzato e limiti inferiori degli intervalli sopra zero rispetto a rischio dimezzato e regimi semplici. Nessun passaggio automatico alla simulazione continua o al trading reale.
