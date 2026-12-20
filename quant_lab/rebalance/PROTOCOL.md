# Ordini piccoli | Meglio aspettare o ridurre il paniere?

Verifica storica successiva alla V3.4. Usiamo solo le otto finestre già esaminate e teniamo separata la prova futura in EUR. Il confronto esistente tra V3.4 e pesi inversi senza controllo cambiava simultaneamente il paniere e la verifica del rischio prima degli acquisti. Per isolare i due effetti aggiungiamo le due combinazioni mancanti.

| Obiettivi a volatilità inversa | Verifica prima di acquistare attiva | Senza verifica aggiuntiva |
|---|---|---|
| Paniere ridotto finché tutti gli importi teorici sono ammissibili | V3.4 originale | Riduzione da sola |
| Intero paniere idoneo | Attesa | Riferimento raw_vol della V3.4 |

Tutti i conti mantengono gli stessi vincoli sulle quantità, sul capitale e sul calendario della [V3.4](../sizing/PROTOCOL.md). La verifica aggiuntiva richiede che gli acquisti rispettino il budget stimato anche considerando gli ordini mancati e i residui. Se il rischio di una posizione non è stimabile, blocca gli acquisti.

In attesa si conserva il paniere obiettivo completo. Un ordine sotto il minimo è saltato. Le disponibilità non impegnate restano liquide, i lotti già acquistati restano nel conto, le vendite eseguibili restano ammesse. Il lunedì successivo si calcolano nuovi obiettivi e nuove differenze dalle posizioni effettive. Nessun recupero automatico di ordini vecchi, nessuna somma dei segnali. Nessun aumento dei limiti del 5% per moneta, 25% aggregato o 8% di volatilità obiettivo.

## Regola di lettura fissata prima del nuovo calcolo

Il confronto principale è attesa meno V3.4 originale con verifica attiva. Si considerano i saldi di 250 e 1.000 nelle finestre 2019–inizio 2022 e luglio 2025–settembre 2026 in USD ed EUR. Per dichiarare preferibile una politica occorre che superi l'altra in tutte e otto le combinazioni, a costi normali, doppi e anche applicando i limiti osservati delle coppie, con rendimento netto positivo e calo massimo standard non superiore. Nello scenario standard si richiedono anche almeno 20 settimane con rischio positivo per entrambe, nessuna stima mancante nelle settimane attive, scarto medio assoluto del rischio dopo gli ordini al massimo di 0,50 punti annui nelle settimane attive e intervallo descrittivo al 95% della differenza media settimanale interamente a favore della politica. Si usa il ricampionamento appaiato della V3.4 con 4.999 estrazioni a blocchi circolari di quattro settimane.

Misurare anche le settimane attive completamente liquide, il numero di esecuzioni, i costi, la differenza dal budget e le posizioni residue. Verificare contro i saldi e i rendimenti settimanali depositati per le due combinazioni preesistenti. Considerare i 100 iniziali, lo sviluppo, il 2017–2018 e le 11 settimane successive come controlli separati. Nessun intervallo sulle sole 11 settimane. Nessuna modifica ai dati prospettici, alla V3.4 o ai sistemi operativi.
