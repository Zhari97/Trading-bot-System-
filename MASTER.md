# MASTER — stato del progetto

Aggiornato il 27/12/2026. **Solo simulazione: nessun ordine reale.**
Questo file e' il punto di ingresso per qualsiasi LLM (Claude, ChatGPT, Codex).

## Leggere in quest'ordine
1. Questo file
2. [Ultimo Master Update](docs/handoffs/2026-12-27-master-update.md)
3. [Baseline V3.4](docs/baseline-v34.md) e [Roadmap](ROADMAP.md)
4. [Changelog](CHANGELOG.md), [PROJECT_STATE.md](PROJECT_STATE.md) (stato fino al 19/12)

## Linee di lavoro separate
| Linea | Dove | Stato |
| --- | --- | --- |
| Segnali V1 e confronto V2 | `main`, dati su `paper-history` e `v2-paper` | in funzione, in perdita simulata |
| V3.4 (portafoglio settimanale) | `study/kraken-*`, `baseline/*` | prova prospettica aperta |
| V3.5 | `dev/v35` | nessuna modifica alla strategia |
| Astra: prezzi e notizie | `astra/` su `main`, dati su `astra-data` | solo raccolta |

## Regole
- Non modificare V3.4 ne' le sue prove. Non cambiare file fissati dal confronto V1/V2.
- Nessuna modifica sostanziale alla strategia senza approvazione del proprietario.
- Se i documenti Astra e il codice V3.4 sono in conflitto, per la V3.4 vale il codice.
- Nessuna credenziale nel repository.
- A fine sessione: nuovo file in `docs/handoffs/`, senza sovrascrivere i precedenti.
