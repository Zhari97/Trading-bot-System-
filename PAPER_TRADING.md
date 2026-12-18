# Portafoglio virtuale

La simulazione parte dall'evento PAPER_START sul ramo [paper-history](https://github.com/Zhari97/Trading-bot-System-/tree/paper-history). I tre avvisi storici esaminati prima dell'avvio restano fuori dal conteggio. Le scansioni restano in modalità solo dashboard. Nessun componente della simulazione può inviare ordini.

## Come leggere la dashboard

- Il portafoglio parte da 1.000 € virtuali. Ogni ingresso impegna al massimo il 5% del saldo realizzato e solo il capitale libero. Si considera una posizione per coppia, senza leva.
- Il registro conserva i piani FORTE che hanno superato i controlli, anche con Telegram spento. La chiave univoca è la coppia insieme alla candela di riferimento. Un piano non equivale a una posizione.
- L'ingresso simulato usa l'apertura della prima candela intera di 15 minuti dopo la registrazione, solo se dentro la zona del piano. Si attende la chiusura della candela prima di utilizzarne i dati. Un ingresso fuori zona non viene inseguito.
- Il primo livello toccato chiude la posizione. Un'apertura oltre lo stop usa il prezzo di apertura, un'apertura oltre il target usa il target. Se entrambi sono possibili nella stessa candela senza ordine determinabile, la simulazione esclude il caso dal risultato e lo segnala. L'ora di uscita indica la fine della candela. Dopo 24 ore senza tocchi vale la chiusura della 96ª candela.
- I costi ipotetici sul controvalore iniziale sono 0,40% per lato più 0,05% di spread e 0,05% di slittamento complessivi, in totale 0,90%. Sono parametri di simulazione. Si applicano i rendimenti percentuali dei prezzi USD al capitale virtuale in euro senza cambio, prestito o finanziamento. Gli short sono puramente direzionali.
- Il win rate conta le chiusure positive dopo i costi sul totale delle chiusure valide. Il profit factor divide i guadagni netti per il valore assoluto delle perdite nette. Resta vuoto senza perdite. Il drawdown massimo misura il calo percentuale dal picco del saldo realizzato, raggruppando le uscite simultanee. Non misura le oscillazioni delle posizioni aperte.
- La soglia di 100 chiusure serve a riesaminare i dati. La simulazione continua, senza attivazione automatica di ordini né messaggi.

## Continuità dei dati

Il workflow Signal Outcome Tracker usa i registri delle ultime 36 ore, con recupero fino a 7 giorni se si interrompe. Le metriche direzionali di Signal Lab si riferiscono a tale finestra. Il saldo usa invece tutta la storia dalla data di avvio. Il processo riprova i piani irrisolti anche dopo la scadenza degli archivi originari. Se mancano candele, non usa prezzi più recenti per colmare i vuoti. Dopo 8 giorni chiude il controllo come DATA_GAP senza attribuire un profitto. Dopo una lunga interruzione verificare i buchi prima di interpretare i dati.

Solo il secondo job scrive sul ramo dei dati. Conserva events.jsonl con configurazione, piani ed esiti definitivi concatenati tramite hash, e summary.json con statistiche e ultimi dieci piani. Il ramo non dipende dalla scadenza degli artefatti. Se il registro manca, cambia prefisso o non è valido, l'aggiornamento fallisce senza azzerare il saldo. Ripristinare sempre una versione integra, senza modificare gli eventi precedenti. Il contenuto è pubblico come il repository e include soltanto informazioni del simulatore e segnali di mercato.

Il server usa OUTCOME_SUMMARY_FILE se esiste, altrimenti il riepilogo pubblico del ramo dati, con gli artefatti GitHub come riserva. Per eseguire le verifiche locali installare requirements.txt ed eseguire `python -m unittest discover -s tests` e `node --check static/dashboard.js`.
