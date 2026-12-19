# V3.3 | La selezione delle monete aggiunge valore?

Regole fissate prima del calcolo dei nuovi rendimenti. La domanda principale è se, nelle settimane in cui il filtro V3.1 investe, un portafoglio concentrato sulle monete più forti renda più del paniere intero a uguale rischio previsto. La V3.2 ha fallito le proprie verifiche. Si riparte dalla V3.1 settimanale senza gli avvisi giornalieri e senza la soglia aggiuntiva dell'1%. Nessuna ricerca dei parametri migliori. Solo conti simulati.

## Decisioni a mezzanotte UTC del lunedì

Usare la [V3.1](../regimes/PROTOCOL.md) per idoneità, regimi e pesi di partenza. Per ogni valuta costruire il paniere dal suo archivio, fino a dieci coppie con almeno 366 giornate complete consecutive e mediana di controvalore su 30 giorni di almeno un milione di unità della valuta di quotazione. La regola per Bitcoin usa la medesima valuta. Non convertire gli importi tra USD ed EUR.

- **V3.3**. Ordinare i rendimenti delle monete fra la chiusura di 365 giorni prima dell'ultima chiusura nota e quella di 30 giorni prima dell'ultima. Selezionare la metà più forte arrotondando il numero per eccesso. Risolvere le parità in ordine alfabetico. Distribuire il capitale investito in parti uguali tra le selezionate. La forza è relativa e può essere negativa. La [regola accademica del momentum](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_10_port_form_pr_12_2.html) ispira solo la scelta di saltare il mese più recente.
- **Paniere semplice**. Pesi uguali fra tutte le monete dello stesso paniere negli stessi giorni.
- **V3.1 a rischio comune**. Mantenere le proporzioni della V3.1, compresa la correzione nelle fasi miste.
- **Due riferimenti separati**. Conservare la V3.1 originale per verificare la replica. Simulare anche un paniere a pesi uguali che punta sempre al 4% di volatilità annualizzata quando ci sono monete idonee, senza usare il regime. Questo controllo aiuta a studiare i periodi passati in liquidità. Il suo rischio può differire da quello delle tre strategie principali.

## Rischio comparabile prima degli ordini

Usare gli ultimi 60 rendimenti giornalieri completi, covarianze campionarie annualizzate per 365 e covarianze negative poste a zero come nella V3.1. La volatilità prevista del portafoglio è la radice della forma quadratica dei pesi. Per le tre strategie principali adottare ogni settimana il minore fra la volatilità stimata della V3.1 originale e la massima volatilità fattibile per ciascuna delle tre composizioni. Massimo 5% per moneta, 25% totale e 8% di volatilità annualizzata obiettivo. Conservare il resto in liquidità a rendimento zero. Quando la V3.1 vuole liquidità tutte e tre hanno obiettivo zero. Nessuna leva. Non usare dati della settimana iniziata per calibrare il rischio.

Misurare separatamente il rischio degli obiettivi e quello delle posizioni dopo gli ordini. Per le seconde stimare i pesi con i prezzi noti alla decisione e il patrimonio prima del ribilanciamento, includendo i residui. Se il rischio di un residuo non è stimabile su 60 rendimenti completi, segnalarlo come mancante. Riportare la differenza di rischio fra V3.3 e paniere anche dopo i vincoli, il valore residuo a liquidazione e la volatilità realizzata. Nessun ricalcolo dei rendimenti per pareggiare la volatilità a posteriori.

## Calendario e costi

Conti separati da 1.000 unità della valuta di quotazione con ripartenza a ogni finestra. Mantenere [tempi, ordini e regole contabili della V3.1](../regimes/PROTOCOL.md), con minimo di 5 unità sia al calcolo sia all'esecuzione, costi ipotizzati dello 0,45% per lato, dello 0,90% nella prova a costi doppi e dello 0,45% con i limiti osservati delle coppie come terzo scenario. Nessuna aggregazione di finestre o valute.

1. Ripetere le 402 settimane USD già viste, nelle tre finestre originali di 156, 182 e 64 settimane. Le due esterne allo sviluppo sono le verifiche storiche principali.
2. Aggiungere lo storico USD dal 2 gennaio 2017 al 31 dicembre 2018, 104 settimane di decisioni antecedenti, con storico dal 2016. La liquidità potrebbe lasciare poche settimane con almeno due monete. Non accorciare la storia richiesta.
3. Ricostruire separatamente le tre finestre di 402 settimane con coppie in EUR. Dati di negoziazione nuovi per questo studio, sottostanti e periodi in parte comuni. Non trattarli come osservazioni indipendenti.
4. Ripetere anche le 11 settimane USD dal 28 settembre al 14 dicembre 2026 con gli stessi dati e orari della [V3.2](../brake/PROTOCOL.md), in una tabella distinta. Sono retrospettive. Non usare settimane incomplete né attribuire alla prova nuovi risultati prospettici.

## Analisi e decisione

Misurare rendimento netto, calo massimo giornaliero dal picco, esposizione, costi, scambi e differenze di volatilità. Calcolare gli intervalli descrittivi al 95% della differenza media di rendimento settimanale netto con 4.999 ricampionamenti appaiati per blocchi circolari di quattro settimane come nella V3.1. Ometterli sulle sole 11 settimane.

Qualità degli ingressi come misura secondaria. Per ciascuna settimana attiva con almeno due monete, nuovi ingressi nella selezione rispetto alla settimana precedente e prezzi di apertura validi per tutto il paniere ai due lunedì, confrontare il rendimento medio delle nuove selezionate con quello delle escluse da un lunedì all'altro. Usare uguale importo per moneta e costi standard su entrambi i lati. Non imporre i minimi a questo indicatore teorico. Dare uguale peso alle settimane, indicare le esclusioni e tenere il risultato separato dai conti. Misurare anche il rendimento settimanale medio del controllo continuo nelle settimane con e senza esposizione obiettivo.

Per proseguire con la V3.3 richiedere nelle due finestre principali USD rendimento positivo e superiore sia al paniere semplice sia alla V3.1 a rischio comune a costi standard e doppi, calo massimo standard non superiore al paniere e limiti inferiori degli intervalli sopra zero contro entrambi. Richiedere anche vantaggio standard sul paniere nelle due finestre corrispondenti EUR e segnalare campioni con meno di 20 settimane in cui la selezione può incidere. Nessuna promozione automatica, nessun ordine reale. Gli esiti futuri richiederanno dati raccolti dopo il congelamento delle regole.
