# V3.4 | Rischio e dimensione degli ordini

Congeliamo il test prima di calcolare i rendimenti. La selezione per forza relativa della V3.3 è accantonata. Manteniamo il paniere storico per liquidità, la classificazione settimanale e i limiti della V3.1. Il lunedì alle 00.00 UTC contano soltanto giornate complete precedenti. Nessuna leva, vendita allo scoperto, custodia, credenziale di scambio o operatività reale.

## Cinque conti indipendenti

1. **V3.4**. Pesi proporzionali all'inverso della volatilità a 60 giorni. Usare il controllo di eseguibilità sotto descritto.
2. **Uniforme**. Stesso controllo e pesi uguali.
3. **Volatilità senza controllo**. Stessi pesi inversi della V3.4 sul paniere intero. Gli ordini non validi vengono scartati singolarmente come nella V3.1.
4. **Uniforme senza controllo**. Stessa simulazione sul paniere intero a pesi uguali.
5. **V3.1 originale**. Conservare anche la correzione nelle settimane miste. Verificare contro la V3.3 le repliche da 1.000 unità.

Il budget settimanale per i primi quattro conti è la volatilità annualizzata prevista della V3.1 prima della correzione di ritorno alla media. In una fase mista il budget è dimezzato, in fase ribassista o di stress è zero. Si usano le covarianze campionarie degli ultimi 60 rendimenti giornalieri moltiplicate per 365 e si pongono a zero le covarianze negative. Massimi obiettivo del 5% per moneta, 25% complessivo e 8% di volatilità annualizzata prevista.

## Controllo degli ordini

Dal paniere già ordinato per liquidità, considerare prima tutti i titoli, poi rimuovere il meno liquido uno alla volta. Per ogni insieme adottare il minore fra budget e rischio massimo consentito da entrambe le composizioni. Prendere il primo insieme per cui, simulando la costruzione da zero sul valore attuale del proprio conto, ogni posizione di entrambe le composizioni supera o raggiunge i minimi dopo l'arrotondamento. Non arrotondare verso l'alto. Se nessun insieme è ammissibile, obiettivo in liquidità. Le due strategie non dipendono dal saldo dell'altra. A patrimonio diverso possono ottenere panieri differenti.

Detrarre le posizioni esistenti dagli obiettivi e saltare gli adeguamenti sotto i minimi. Per i due conti con controllo verificare prima di ogni acquisto, tenendo conto solo delle vendite già concluse, che sui prezzi noti alla decisione le posizioni risultanti non superino i tetti di peso e il budget di rischio. Se il rischio di un residuo è sconosciuto, bloccare gli acquisti. Non bloccare le vendite di riduzione per questi motivi. Misurare il rischio stimato sui lotti effettivi con gli stessi prezzi e patrimonio di riferimento. Misurare anche le settimane con acquisti bloccati, esposizione nulla, minimi non raggiunti o rischi non misurabili.

## Test storico e criterio

Ripetere le [otto finestre V3.3](../selection/PROTOCOL.md) per 100, 250 e 1.000 unità virtuali nella valuta di quotazione. Niente somma fra periodi o valute. Stessi orari di esecuzione e di valutazione, costi e minimi. Minimo teorico di 5 unità su acquisti e vendite. Tre ipotesi distinte con costo dello 0,45% per lato, dello 0,90% per lato e dello 0,45% con gli ulteriori vincoli osservati delle coppie dove reperibili. Le posizioni residue rimangono distinte dal contante.

Verifiche principali sui 250 e 1.000 USD nelle due finestre storiche esterne allo sviluppo, con conferma nelle stesse finestre EUR. Tenere separati lo sviluppo, il 2017–2018, le 11 settimane recenti e i 100 di partenza. Per ogni verifica principale USD richiedere almeno 20 settimane con esposizione effettiva di entrambi i conti con controllo e budget positivo. Sulle settimane a budget positivo richiedere differenza assoluta media di rischio stimato dopo gli ordini non superiore a 0,50 punti annui, senza valori mancanti. Richiedere rendimento netto positivo e superiore a uniforme con controllo, volatilità senza controllo e V3.1 a costi normali e doppi, calo massimo standard non superiore all'uniforme con controllo e limite inferiore sopra zero contro l'uniforme con controllo e la volatilità senza controllo. Usare gli intervalli al 95% della differenza media settimanale appaiata con 4.999 ricampionamenti circolari in blocchi di quattro settimane. Nelle quattro conferme EUR richiedere rendimento standard superiore all'uniforme con controllo e alla volatilità senza controllo. Nessuna promozione automatica.

## Osservazione futura separata

Fissare prima del primo lunedì 13 settimane nuove in EUR, dal 21 dicembre 2026 al 22 marzo 2027, con i tre saldi e i cinque conti. Si parte dalle dieci coppie del [21 settembre 2026](../selection/evidence/eur_recent.csv), ultimo paniere EUR della prova precedente. Si rivaluta l'idoneità settimanale entro questo universo chiuso. Usare dati Kraken pubblici, giornate complete e aperture delle barre di quattro ore delle 04.00 UTC, senza la barra in formazione. Nessun prezzo mancante può essere sostituito per un ordine. Usare lo scenario con i limiti per coppia già fissati in EUR. Il lunedì finale include il tentativo di liquidazione. Gli aggiornamenti intermedi distinguono le settimane terminate dal nuovo ribilanciamento. Il periodo breve misura anzitutto il funzionamento, senza inferenza statistica. Non si modificano i parametri in funzione dell'esito storico, non si usano fondi né si inviano segnali al mercato.
