# Verifica della direzione LONG e SHORT

Protocollo definito prima di raccogliere i prezzi e di osservare gli esiti. La domanda è se il verso del segnale FORTE anticipi la variazione del prezzo meglio di una riassegnazione casuale delle stesse direzioni.

## Campione

- Dal 1° luglio 2025 incluso al 1° gennaio 2026 escluso, in UTC. Il semestre precede i nove mesi già analizzati. Nessuna ottimizzazione. È una valutazione retrospettiva. I dati successivi al 30 settembre 2026 non sono ancora coperti dall'archivio trimestrale usato negli altri esperimenti.
- Usare le dieci coppie USD di dicembre 2026 già definite nel test degli ingressi, nei soli periodi in cui esistono dati Kraken. Dichiarare i mercati assenti e le finestre effettivamente valutabili. Non sostituire i mercati mancanti. Il paniere selezionato a posteriori può introdurre distorsioni.
- Riprodurre il motore del bot su candele di 15 minuti. Richiedere 720 candele chiuse consecutive e ricominciare dopo eventuali lacune. Registrare la decisione un secondo dopo la chiusura. Riservare l'ultimo giorno agli esiti. Considerare tutti i piani FORTE ammessi, compresi quelli senza esecuzione o sovrapposti. La scelta dei piani non usa prezzi futuri.

## Verifica principale

- Orizzonte primario fissato a quattro ore. Il prezzo iniziale è l'apertura della prima candela intera dopo la decisione. Il prezzo finale è la chiusura della sedicesima candela, anche se il piano avrebbe raggiunto prima uno stop o un obiettivo. Un rialzo è corretto per LONG e un ribasso per SHORT. Escludere dall'accuratezza i prezzi invariati e i percorsi incompleti e contarli separatamente. Mantenere i piani nel test economico. Descrivere anche una e ventiquattro ore, senza scegliere l'orizzonte migliore dopo il test.
- Usare 9.999 riassegnazioni con seme 20261221. In ogni coppia e mese UTC permutare senza ripetizioni le etichette LONG e SHORT dei piani. Restano fissi i segnali, gli istanti, la contemporaneità, le coppie e i conteggi delle direzioni. I gruppi con un solo verso restano fissi. Non usare dati successivi per creare i gruppi.
- Misura principale dell'evidenza favorevole = (1 + numero di controlli con almeno altrettante previsioni corrette a quattro ore) / 10.000. Soglia unilaterale del 5%. Pubblicare anche il valore atteso esatto del confronto a parità di composizione. Le prove su orizzonti diversi e sui saldi sono descrittive.
- I segnali possono essere correlati fra coppie e nel tempo. Come verifica di stabilità, raggruppare per blocchi contigui di sette giorni a partire dal 1° luglio, mantenendo unite tutte le coppie e includendo anche il blocco finale. Ricampionare con reinserimento i blocchi di contributi all'accuratezza in eccesso rispetto al valore atteso fissato, per 9.999 volte con seme 20261222. Riportare l'intervallo centrale al 95%. Per parlare di evidenza robusta richiedere anche un limite inferiore sopra lo zero. È una stima condizionale al campione e alla composizione osservata.

## Risultato economico

- Ripetere la contabilità del simulatore con le stesse riassegnazioni e con le direzioni originali, tutte invertite, sempre LONG e sempre SHORT. Ricalcolare il piano per ciascun verso sul prezzo e sulla volatilità disponibili all'istante del segnale. La scelta della direzione può cambiare durata, sovrapposizioni e numero di esecuzioni. Non usare i risultati di un piano per selezionare il successivo.
- Portafoglio da 1.000 € virtuali, 5% del saldo per posizione entro la disponibilità, una posizione per coppia, apertura in zona, primo livello raggiunto, scadenza a 24 ore, esclusione dei casi ambigui e delle lacune irrisolte. Usare il costo complessivo ipotetico dello 0,90% del simulatore. Riferire il saldo netto anche senza costi e con costi dimezzati per le direzioni originali.
- Valutare separatamente previsione e profitto. Nessuna promozione automatica, nessuna modifica a soglie, capitale, messaggistica o ordini. La conferma prospettica richiede dati nuovi.
