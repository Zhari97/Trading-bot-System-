# V2.0 · Ipotesi e criteri decisi prima del confronto

La V2 cerca la continuazione di una tendenza già visibile a quattro ore e confermata a un'ora. Il segnale richiede una rottura a quindici minuti accompagnata da volume e un mercato abbastanza liquido. I criteri seguenti sono ipotesi di ricerca. Non sono soglie validate.

## Unità di confronto

- Ogni controllo deriva dal registro di una scansione riuscita della V1 su main. La V1 di confronto copia la decisione registrata. La V2 usa dati Kraken pubblici della stessa coppia e dell'identica candela chiusa. Il confronto non usa i nove mesi del 2026 o il secondo semestre 2025 come conferma.
- I due nuovi portafogli sono virtuali e partono insieme da 1.000 € ciascuno. Resta separato il precedente conto paper. Sono invariati dimensione massima del 5%, una posizione per coppia, apertura successiva in zona, stop in funzione della volatilità tra 0,5 e 1%, obiettivo al 5%, durata fino a 24 ore e ipotesi di costo complessivo dello 0,90%. Le posizioni short sono simulazioni direzionali.
- Si ammettono solo decisioni successive alla chiusura e precedenti all'apertura utilizzabile, con prezzo coerente e 672 barre consecutive. Le due strategie condividono l'ora di rilevamento e la prima apertura utilizzabile. Un dato assente, incoerente o tardivo invalida il confronto per la coppia. Nessun recupero retroattivo di segnali. Gli esiti ancora aperti vengono controllati anche se una coppia esce dalla lista.
- Il registro conserva le coppie effettivamente osservate, le cause delle esclusioni e il riferimento alla scansione originale. Una sola osservazione per coppia e candela. Le ripetizioni non entrano due volte nei conti.

## Criteri della V2

1. Aggregare solo candele complete con confini UTC. Su 4 ore chiedere che la distanza tra le medie mobili esponenziali a 8 e 21 periodi sia almeno 0,30 volte l'ATR a 14 periodi. Il rapporto tra spostamento netto e percorso assoluto delle ultime 12 variazioni deve raggiungere 0,25. Se manca una tendenza chiara la V2 si astiene.
2. La media veloce a 4 ore deve muoversi nel verso della tendenza negli ultimi 3 periodi. A un'ora si richiedono le stesse medie orientate in quel verso, media veloce in movimento concorde e chiusura dalla stessa parte della media veloce.
3. Scartare l'eccesso di volatilità se l'ATR a 15 minuti supera il 2% del prezzo o l'ultima escursione reale supera 3 volte la mediana delle 24 precedenti. Chiedere una chiusura oltre il massimo o il minimo delle precedenti 8 barre da 15 minuti, con corpo concorde e chiusura nel 35% finale della candela nella direzione del segnale.
4. Il volume dell'ultima barra deve essere almeno 1,5 volte la mediana delle 24 precedenti. Richiedere un controvalore mediano di almeno 50.000 USD per barra. Prima di accettare il piano verificare il book pubblico a 25 livelli. Spread massimo 5 punti base, almeno 5.000 USD visibili per lato entro 10 punti base dalla migliore proposta del lato e prezzo eseguibile all'osservazione nella zona del piano (±0,25%). Il book è un filtro prudenziale, non una garanzia di esecuzione.

## Valutazione

La misura economica principale è la differenza di rendimento netto sui saldi realizzati nello stesso periodo. Riportare anche ciascun saldo, chiusure, costi, calo massimo del saldo, esposizione, operazioni saltate e contesti scartati. L'accuratezza a quattro ore usa tutti i piani accettati, compresi quelli non eseguiti. Confrontare l'apertura della prima barra intera con la chiusura della sedicesima. Separare prezzi invariati, buchi e casi in attesa.

Prima revisione solo dopo almeno 30 giorni e 100 chiusure per ciascuna strategia. La scarsa attività di una strategia non equivale a redditività. Per considerare un approfondimento richiedere saldo V2 positivo, rendimento superiore alla V1 e calo massimo non maggiore. Verificare anche la copertura e la stabilità su periodi distinti. Non è una prova automatica di significatività. Nessuna promozione, nessun invio Telegram e nessun ordine in automatico. Ogni modifica alle regole richiede una nuova serie di confronto.
