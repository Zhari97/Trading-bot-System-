# V3.2 | Anticipo del rischio e costi

Problema del test precedente. La gestione settimanale può reagire tardi ai ribassi e gli scambi più piccoli possono costare più del beneficio. Fissiamo le due modifiche e i controlli prima di calcolare i nuovi rendimenti. Nessuna ricerca dei parametri migliori. Il progetto rimane in simulazione storica.

## Quattro conti da 1.000 USD per confronto

1. **V3.1** invariata, con il suo paniere del lunedì e tutti i suoi regimi, compreso il ritorno alla media.
2. **Solo avviso giornaliero**. Durante le settimane in cui la V3.1 vuole investire, controllare ogni giorno alle 00.00 UTC prima di leggere i prezzi di esecuzione. Richiedere che il Bitcoin sia sotto la media delle ultime 20 chiusure e che al massimo il 30% del paniere di lunedì sia sopra la propria media a 20 giorni. Servono tutte le chiusure. Contare al massimo il primo avviso della settimana.
3. **Solo soglia per gli acquisti**. Rinunciare agli acquisti, sia iniziali sia aggiuntivi, inferiori all'1% del valore del conto alla decisione. Conservare il minimo preesistente di 5 USD e le altre regole. La nuova soglia non blocca le vendite.
4. **V3.2** con entrambe le modifiche.

Se l'avviso arriva lunedì, dimezzare i pesi obiettivo prima di calcolare gli ordini. Dal martedì alla domenica provare a vendere metà dei lotti detenuti, arrotondando il numero di lotti da vendere per difetto. Non riprovare né ricomprare prima del lunedì successivo. Non assumere che la vendita riesca. Non aumentare mai l'esposizione fra due lunedì. I conti non si scambiano capitale. Le dimensioni minime possono lasciare posizioni residue.

## Calendario e dati

- Ripetere le tre finestre della V3.1 su 402 settimane già viste. Conservare i prezzi giornalieri e i panieri originali e verificare la replica della V3.1. Acquisire le aperture storiche di 15 minuti per gli altri giorni dalle stesse fonti Kraken controllate. Usare la prima apertura con scambi fra le 00.15 e le 01.00 UTC incluse. Scartare l'ordine in assenza di prezzo.
- Valutare separatamente 11 settimane successive, dal 28 settembre al 14 dicembre 2026. Per questa estensione retrospettiva fissare come universo di partenza le dieci coppie selezionate il 28 settembre con dati già disponibili. Applicare settimanalmente i filtri di idoneità solo all'interno di queste dieci. Aggregare giorni completi di sei barre pubbliche di quattro ore, saltando la barra in formazione. Prima esecuzione alle 04.00 UTC con la sola apertura delle 04.00, anche per la V3.1. Niente riempimento di lacune. Questa finestra breve ha un orario e un universo diversi. Non va unita al risultato precedente.
- Ripartire da 1.000 USD a ogni finestra. Mantenere il modello spot, la valorizzazione e i costi della V3.1. Costo standard ipotetico dello 0,45% per lato. Ripetere a 0,90% per lato e, separatamente, allo 0,45% con i limiti delle coppie osservati il 19 dicembre 2026. Distinguere il valore delle monete residue dal contante.

## Verifiche

- **Anticipo**. Per ciascun primo avviso, verificare se una delle sette chiusure successive di Bitcoin è almeno il 5% sotto l'ultima chiusura già nota. Il conteggio esclude i cali già avvenuti e i casi senza sette chiusure disponibili prima del termine. Una mancata discesa è un falso allarme rispetto a questa definizione. Come confronto, per ogni allarme valutabile calcolare la frequenza su giorni senza avviso precedente o corrente, stesso giorno della settimana, stesso regime e stessa finestra. Riportare i casi senza controlli. Le finestre possono sovrapporsi e il tasso è descrittivo.
- **Rischio e rendimento**. Confrontare rendimento netto, calo massimo del valore giornaliero, esposizione media, commissioni e capitale scambiato. Per ogni confronto a rischio uguale ridurre al minimo comune delle due volatilità settimanali osservate l'ampiezza dei rendimenti della serie più volatile, lasciando la differenza in liquidità. Confrontare i rendimenti cumulati così ottenuti. È una diagnostica a posteriori senza leva. I rendimenti realizzati dal simulatore restano separati. Se manca variabilità, non calcolare questa misura.
- **Incertezza**. Come per la V3.1 usare 4.999 ricampionamenti circolari appaiati per blocchi di quattro settimane sulle differenze settimanali nette fra la V3.2 e la V3.1 nelle tre finestre già usate. Non trarre conclusioni statistiche dalle sole 11 settimane aggiuntive.
- **Decisione**. Per considerare nuove prove prospettiche con la V3.2 completa, richiedere nelle due finestre storiche esterne allo sviluppo un risultato netto positivo e superiore alla V3.1 anche a costi doppi, un vantaggio a volatilità pareggiata nello scenario standard, calo massimo e costi non superiori e limite inferiore dell'intervallo al 95% sopra zero. Esaminare a parte le 11 settimane e le due singole modifiche. Nessuna attivazione automatica.
