# Confronto tra il bot e ingressi casuali

Protocollo definito prima di misurare i risultati. La domanda è se gli orari dei segnali del bot migliorino il rendimento netto rispetto ad altri orari comparabili, mantenendo le direzioni proposte.

## Campione e regole

- Archivio Kraken OHLCVT del primo trimestre 2026, dal 1° gennaio incluso al 1° aprile escluso, in UTC. Candele da 15 minuti. Nessuna sovrapposizione con il test di aprile–settembre. Si tratta di una verifica retrospettiva su un trimestre precedente.
- Stesse dieci coppie USD del test precedente, fissate a dicembre. L'uso di una lista successiva al campione può introdurre una distorsione di selezione. Se manca una coppia nell'archivio, fermare il test.
- Ogni decisione richiede 720 candele chiuse consecutive e viene simulata un secondo dopo la chiusura. L'ultimo giorno rimane disponibile per gli esiti a 24 ore. I buchi riavviano il conteggio delle 720 candele. Nessun prezzo viene inventato.
- Si prendono tutti i piani FORTE ammessi dal percorso operativo, inclusi quelli che non si concretizzeranno. Il sorteggio avviene fra tutti gli orari valutabili prima di conoscere apertura, esito e sovrapposizioni. Non si scelgono solo le operazioni eseguite.
- Ogni portafoglio parte da 1.000 € virtuali, usa il 5% del saldo disponibile secondo le regole del simulatore e una posizione per coppia. Costo ipotizzato dello 0,90% per operazione completa. Restano invariati ingresso alla prima apertura intera in zona, soglie calcolate sul nuovo prezzo e sulla volatilità disponibile in quel momento, stop, target, scadenza, casi ambigui e regole di contabilizzazione. Nessun ordine o invio.

## Disegno

Il sorteggio sposta insieme tutti i segnali simultanei. A parità di fascia e di insieme delle coppie osservabili, si permutano senza ripetizioni gli orari di decisione, inclusi gli orari originali e quelli senza segnali. Ogni piano conserva coppia e direzione. La disponibilità dipende solo dalle candele già chiuse. Possono variare il numero di ingressi realizzati e il capitale via via impiegato.

1. Test principale con 4.999 portafogli e seme 20261219. Ogni gruppo mantiene il giorno UTC e la fascia di quattro ore, iniziando a mezzanotte.
2. Verifica di sensibilità con 4.999 portafogli e seme 20261220. Ogni gruppo mantiene il mese e il quarto d'ora esatto del giorno UTC. Cambia la data.

Il parametro principale è il rendimento finale netto del conto. Riportare mediana, 2,5° e 97,5° percentile delle simulazioni, differenza in punti percentuali, numero di chiusure, esiti e rendimento medio per chiusura. La quota di coda Monte Carlo è (1 + numero di portafogli con rendimento almeno pari al bot) / 5.000. Le parità contano contro il bot. Considerare evidenza favorevole al timing solo se la quota del test principale è al massimo il 5%. La seconda prova resta descrittiva. L'intervallo delle simulazioni non è un intervallo di confidenza sul rendimento futuro.

Un eventuale vantaggio relativo con saldo negativo resta una perdita. Anche un risultato positivo richiede conferma prospettica. Il test condiziona sulle direzioni e sulle fasce scelte dal bot, quindi non valuta una strategia con direzioni casuali. La validità statistica della permutazione dipende dalla confrontabilità degli orari nello stesso gruppo. Non ottimizzare né modificare la strategia su questi dati.
