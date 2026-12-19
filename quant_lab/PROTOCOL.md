# Ipotesi di ricerca | V3, portafoglio spot

Fissiamo questo esperimento prima di scaricare i dati della prova. Valutiamo se la tendenza di ciascuna moneta, combinata con il rischio dell'intero portafoglio, aggiunga rendimento dopo le spese. Il confronto V1–V2 rimane indipendente. Questa prova non aggiorna le strategie operative.

## Dati e calendario

- Kraken, candele di 15 minuti. Usiamo i dieci simboli USD fissati nel precedente studio sugli ingressi. I file grezzi devono coincidere con le impronte già registrate nella ricerca sulla direzione. Includiamo un mercato solo quando diventa idoneo. Nessuna sostituzione. Il paniere è stato scelto a posteriori e può risentire della sopravvivenza dei mercati.
- Dal 1 gennaio 2021 si costruisce lo storico. Il periodo di valutazione parte lunedì 3 gennaio 2022 alle 00.00 UTC e termina con la liquidazione lunedì 30 giugno 2025, per 182 settimane. Questo intervallo precede le analisi del luglio 2025–settembre 2026. È ricerca retrospettiva. I dati non simulano una vera raccolta prospettica.
- Ogni lunedì a mezzanotte UTC, usare soltanto le giornate precedenti. Servono 366 chiusure giornaliere consecutive, volatilità positiva e mediana degli ultimi 30 controvalori giornalieri di almeno 1 milione di USD. Per il controvalore sommare chiusura per volume di ciascuna barra. Per la chiusura giornaliera usare l'ultimo scambio disponibile del giorno. Senza dati per un giorno intero, azzerare il target e rendere esplicita la lacuna.

## Decisione

1. Per ogni asset sommare i segni dei rendimenti a 30, 90 e 365 giorni e dividere per tre. Usare solo la parte positiva. Con due orizzonti positivi e uno negativo si prende un terzo del peso di base. Con tre positivi si usa tutto il peso. Il resto rimane liquido.
2. Il peso di base è il minore tra il 5% e 0,025 diviso per la volatilità annualizzata. Stimare le covarianze campionarie sui 60 rendimenti semplici giornalieri precedenti e moltiplicare per 365. Usare zero come limite inferiore per le covarianze tra asset diversi. Così un'anticorrelazione stimata non fa salire il budget.
3. Ridurre proporzionalmente i pesi se l'esposizione obiettivo supera il 25% o la volatilità stimata supera l'8% annuo. Questi sono limiti sui pesi desiderati alla decisione. Prezzi ed esecuzioni possono produrre scostamenti. Nessuna leva, vendita allo scoperto o remunerazione della liquidità.
4. Due controlli sullo stesso calendario. Il principale mantiene tutti i pesi di base senza il filtro della tendenza e applica gli stessi limiti. Il secondo ripartisce l'esposizione obiettivo totale della V3 in proporzione ai pesi di base, ignorando quali monete ha scelto. Misura il contributo della selezione a parità di esposizione desiderata. Il rischio e l'esposizione realizzata possono differire.
5. Il segnale decide la quantità usando i prezzi di chiusura già disponibili. Per ogni ordine simulato usare la prima apertura di 15 minuti con scambi tra le 00.15 e le 01.00 UTC incluse. Gestire in ordine temporale, vendite prima degli acquisti a parità di orario. Senza un prezzo valido saltare l'ordine e registrarlo. Non eliminare una posizione senza una vendita. Interrompere se la liquidazione finale è incompleta. Valutare ogni giorno anche le posizioni aperte, riportando gli eventuali prezzi mancanti.

## Costi e criterio di valutazione

Si parte da 1.000 unità virtuali nella valuta di quotazione USD. Si paga lo 0,45% del controvalore scambiato su ciascun lato, ossia 0,90% per un ciclo a prezzo invariato. Si ammettono frazioni di moneta e si ignorano i minimi d'ordine. Nessuna ricostruzione del book o modello di impatto. Ripetere a costo nullo e raddoppiato. Il confronto con liquidità a rendimento zero resta visibile.

L'esito principale è lo scarto del rendimento cumulato netto rispetto al primo controllo. Mostrare anche il secondo controllo, le perdite massime sul valore giornaliero, l'esposizione media, il controvalore scambiato, i costi e i risultati per anno con saldo continuo. Misurare l'incertezza sulla differenza media dei rendimenti settimanali netti con 4.999 ricampionamenti circolari appaiati per blocchi di quattro settimane, seme 20261223. Usare gli stessi blocchi per entrambi i confronti. Mostrare i percentili 2,5 e 97,5. Non sono intervalli sul rendimento cumulato né correzioni per la scelta del paniere.

Approfondire con dati futuri solo in caso di risultato netto positivo, rendimento superiore a entrambi i controlli, perdita massima non peggiore del controllo principale e limiti inferiori degli intervalli sopra zero. Anche in quel caso serve una valutazione separata. Non scegliere parametri in funzione dell'esito. Nessuna promozione automatica.
