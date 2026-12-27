# MASTER UPDATE n. 1 — 27/12/2026

Autore: Claude. Copre le sessioni del 26-27/12. Per revisione tecnica indipendente.

**Legenda:** IMPL = codice scritto; TEST = test automatici o esecuzione reale superati;
VALID = vantaggio o affidabilita' dimostrati con un criterio prefissato; PIAN = solo previsto.
**Nessuna componente di strategia e' VALID.** Solo simulazione, nessun ordine reale.

## 1. Versioni, rami e commit
- Versione quantitativa: V3.4 all'inizio e alla fine. La V3.5 non ha modifiche alla strategia.
- `main`: da `cdaf07f` a `d109b44` (Astra), `9c12b9c` (avvio raccolta), piu' il commit di questo documento.
- `astra/dati-e-notizie` @ `6389d3b`: **non unito** in `main`.
- `dev/v35` @ `3c92b52`: parte da `4279a03`.
- `baseline/v3.4-results` @ `4279a03`; `baseline/v3.4-forward` @ `548296d`.
- `astra-data`: dati raccolti.
- Il repository contiene altri rami `dev/*`, `research*` e `feature/*` **non esaminati**.

## 2. Stato effettivo
| Componente | IMPL | TEST | VALID | Note |
| --- | --- | --- | --- | --- |
| Scansione segnali (V1) | si' | si' | no | parte ogni ~15 min per avvio esterno con l'account del proprietario |
| Confronto V1/V2 | si' | si' | no | in corso, pochi trade |
| V3.4 storica | si' | riprodotta (`sizing`) | no | criteri non superati |
| V3.4 prospettica | si' | apertura 21/12 | no | zero settimane concluse |
| Astra prezzi di consenso | si' | si' | no | soglia 0,5% non tarata |
| Astra notizie e reazioni | si' | si' | no | campione: una sola notizia misurata |
| Dashboard Flask | si' | solo sintassi JS e test webhook | no | non collegata ad Astra |
| Dashboard chatgpt.site | ignoto | no | no | sorgenti non trovati, sito non letto |
| Runtime tempo reale 24/7 | no | no | no | PIAN |

## 3. Architettura
- **V1:** `segnale_crypto_binance.py` (nome storico, usa dati Kraken) → `signal_engine.py` →
  `trade_plan.py`; esiti con `outcome_tracker.py` e `paper_trading.py`; server `webhook_server.py`.
- **V2:** `shadow_v2/`, attivato dopo la scansione.
- **V3.x:** `quant_lab/` sui rami di studio (vedi `docs/baseline-v34.md`).
- **Astra:** `astra/prices.py`, `news.py`, `reactions.py`, `run.py`; workflow `astra-collect.yml`;
  scrive `status.json`, `news.jsonl`, `reactions.jsonl` su `astra-data`. Non produce segnali.

## 4. Funzionalita' implementate
- Mediana di Kraken, Coinbase (USD) e Binance (USDT) su candele 15m; serve accordo di almeno due.
- Raccolta RSS con classificazione per asset e tema (parole chiave nel titolo).
- Movimento a 15m, 1h, 4h contro la mediana dei movimenti delle 24 ore precedenti.
- V3.5: metriche settimanali comuni e verifica automatica di riproduzione V3.4.

## 5. File
- `main`, aggiunti: `astra/*`, `.github/workflows/astra-collect.yml`, `MASTER.md`, `ROADMAP.md`,
  `CHANGELOG.md`, `docs/`; modificato `.gitignore`. Nessun file eliminato.
- `astra/dati-e-notizie`: aggiunti `astra/`, `tests/test_astra.py`, `tests/test_webhook_auth.py`,
  `astra-check.yml`; modificati `webhook_server.py`, `research/score_stability_1h.py`; 13 file
  spostati in `_archivio/` (selezione con controllo statico: confermare prima di unire).
- `dev/v35`: `quant_lab/v35/*`, `v35-reproduce.yml`, `.gitignore`. File `.pyc` inclusi per errore e
  rimossi nel commit successivo (restano nella cronologia del ramo).
- Differenza tra copie: il codice Astra su `main` non ha le protezioni su cicli falliti e righe
  troncate presenti sul ramo.

## 6. Parametri quantitativi
- V1, V2, V3.4: **invariati**.
- Nuovi, solo raccolta (provvisori): scarto massimo 0,5%; orizzonti 15m/1h/4h; riferimento 96
  candele (minimo 48); notizia misurata solo se vista entro 1 ora; attesa massima 48 ore.
- I parametri del primo Master Document Astra (soglia 70, ATR 14, rischio 1%, 1,5R/3R) **non sono
  implementati** e non appartengono alla V3.4.

## 7. Fonti dati e API
Pubbliche, senza chiavi: Kraken OHLC, Coinbase Exchange candles, `data-api.binance.vision`;
RSS di Federal Reserve, BCE, SEC, CoinDesk, Cointelegraph. GitHub Actions per l'esecuzione.
Il server e V1 usano Telegram (invio disattivato nelle scansioni programmate secondo `PROJECT_STATE.md`).

## 8. Dipendenze
Nessuna nuova libreria: `requests`, `flask`, `gunicorn` erano gia' presenti.

## 9. Test
| Dove | Esito |
| --- | --- |
| `main`, `unittest tests` | 80 superati (27/12) |
| `main`, pytest `tests entry_study direction_study shadow_v2 astra` | 121 superati (27/12) |
| `main`, sintassi `static/dashboard.js` | superata |
| `dev/v35`, pytest inclusi `quant_lab` | 180 superati (26/12) |
| `v35-reproduce` | impronte identiche (26/12) |
| Astra, esecuzioni reali | 3 su 3 riuscite; BTC, ETH, SOL, XRP "OK" |
| `dev/v35`, Score Stability | **fallito** (import corretto solo sul ramo Astra) |

## 10. Metriche misurate
- V3.4 retrospettiva: tabella in `docs/baseline-v34.md`.
- V1 (`paper-history`): saldo 990,03 EUR da 1.000; 18 chiusure, 2 positive; PF 0,05; calo 1,00%.
- Confronto V1: 991,71 EUR; 14 chiusure, 1 positiva; PF 0,02.
- Confronto V2: 991,27 EUR; 12 chiusure, 0 positive.
- Signal tracker (`paper-history/summary.json`), rendimento medio dopo il segnale: 1h -0,030%
  (n=1097), 4h -0,196% (1008), 12h -0,200% (792), 24h -0,362% (406). Copertura incompleta,
  segnali sovrapposti; non e' un rendimento di portafoglio.
- Astra: 105 notizie; 12 misure di reazione, **tutte da una sola notizia**: nessuna conclusione.

## 11. Bug risolti e problemi aperti
Risolti: avvio Astra (su `main`; l'orario di GitHub aveva prodotto una sola esecuzione in circa
5 ore; verificato un avvio automatico il 27/12 alle 00:01 UTC). Sul ramo, non in `main`:
autenticazione webhook, import Score Stability, robustezza del ciclo.

Aperti:
1. Nessuna notizia nuova nelle ultime due raccolte: causa non verificata (feed fermi o in cache,
   oppure problema di lettura).
2. Astra dipende dalla scansione segnali e quindi da un avvio esterno non documentato nel repository.
3. Se piu' avvii si accodano, GitHub puo' annullarne alcuni.
4. Motore V1: il voto SHORT di Fibonacci non viene mai raggiunto; il limite massimo dello stop al
   2% non si applica (si ferma all'1%). Non corretti: file fissati dal confronto V2.
5. V1: con costi 0,90% e stop 0,5-1%, lo stop costa circa 1,4-1,9%, con target al 5%.
6. `PROJECT_STATE.md` e' fermo al 19/12.
7. Azioni di sicurezza in sospeso: comunicate al proprietario fuori dal repository.

## 12. Rischi
- **Finanziari:** nessun vantaggio dimostrato; finestre storiche gia' esaminate (overfitting);
  liquidita', slippage e minimi reali non riprodotti.
- **Tecnici:** GitHub Actions non e' tempo reale; artefatti di ingresso V3.4 a scadenza;
  Binance quota in USDT; `news.jsonl` cresce senza limite; rami baseline non protetti.
- **Dati:** `published_at` e' dichiarato dal feed; la reazione e' un'associazione, non una causa.

## 13. Decisioni e motivazioni
- Mediana con due fonti: una fonte errata non sposta il prezzo di riferimento.
- Notizie senza ordini: non esiste uno storico per testarle.
- V3.5 su ramo separato, a partire dai risultati V3.4: baseline intatta.
- GitHub Actions invece di un server: preferenza del proprietario.
- Astra agganciata alla scansione: e' il ritmo che si e' dimostrato regolare.

## 14. Compatibilita' con la V3.4
Nessun file V3.4 modificato. Astra usa candele 15m multi-fonte e la V3.4 candele Kraken
settimanali/giornaliere: **i prezzi Astra non vanno usati nella prova V3.4**.

## 15. Completamento indicativo (stima, non misura)
| ID | Obiettivo | % | Evidenza |
| --- | --- | --- | --- |
| 01 | Recupero V3.4 | 100 | rami e commit identificati |
| 02 | Parametri | 90 | estratti; da rivedere in modo indipendente |
| 03 | Risultati | 80 | tabelle e metriche; osservazioni future mancanti |
| 04 | Riproducibilita' | 70 | `sizing` si', `rebalance` no |
| 05 | Protezione baseline | 70 | copie create, senza protezione di GitHub |
| 06 | Continuita' prospettica | 5 | 0 settimane concluse su 13 |
| 07 | Analisi debolezze | 50 | quelle gia' documentate negli studi |
| 08 | V3.5 | 10 | solo ambiente e protocollo |
| 09 | Confronto versioni | 10 | solo metriche comuni |
| 10 | Dashboard | 0 | nessuna integrazione |
| 11 | Analisi 24/7 | 30 | raccolta periodica, non continua |
| 12 | Persistenza | 50 | registri su rami git, nessun database |
| 13 | News Intelligence | 40 | raccolta e misura, niente interfaccia |
| 14 | Gestione rischio | 0 | nessuna modifica |
| 15 | Robustezza | 30 | studi storici preesistenti |
| 16 | Efficienza | 10 | spostati moduli inutilizzati, solo sul ramo |
| 17 | Moduli AI | 0 | |
| 18 | Scalabilita' | 0 | |
| 19 | Paper trading autonomo | 60 | V1/V2 attivi; V3.4 settimanale |
| 20 | Trading reale | bloccato | |

Direttive 26/12: monitoraggio notizie = 13; sicurezza e prevenzione leakage: controlli parziali,
nessun audit completo; documentazione condivisa: prima versione.

## 16. Prossimi passi
Vedi `ROADMAP.md`.

## 17. Istruzioni per il prossimo LLM
1. Leggere `MASTER.md`, poi questo file. Verificare lo stato con `git fetch --all` e Actions.
2. **28/12, dopo le 08:00 UTC:** controllo V3.4. Verificare prima se l'automazione ChatGPT
   (ultima esecuzione registrata: 21/12) lo ha gia' fatto. Cambiare solo
   `quant_lab/sizing/forward_date.txt` su `study/kraken-v34-forward`; poi controllare il workflow.
3. Contare le esecuzioni di `astra-collect` e le notizie nuove.
4. Non modificare la strategia senza approvazione; una ipotesi alla volta in `quant_lab/v35/PROTOCOL.md`.
5. Test: `python -m pytest -q tests entry_study direction_study shadow_v2 astra` (su `main`).

## 18. Cosa dovrebbe controllare un revisore
Selezione dei 13 file archiviati; calcolo delle reazioni (`astra/reactions.py`); soglia 0,5%;
definizioni di PF e percentuale settimanale; correzioni webhook prima dell'unione.
