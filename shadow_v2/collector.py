"""Read-only public Kraken collector. No exchange keys or outbound notification code."""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from kraken_data import recent
from paper_trading import STEP, epoch
from shadow_v2.engine import BOOK_LEVELS, Unavailable, quote_metrics
from shadow_v2.forward import ARMS, PAIR, initialize, required_markets, restore, update

DEPTH = "https://api.kraken.com/0/public/Depth"
ERRORS = (ValueError, KeyError, TypeError, IndexError, ArithmeticError, requests.RequestException)


def depth(pair):
    start = time.time()
    response = requests.get(DEPTH, params={"pair": pair, "count": BOOK_LEVELS}, timeout=(4, 8))
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise Unavailable("BOOK_API_ERROR")
    book, = payload["result"].values()
    received = time.time()
    if not 0 <= received-start <= 10:
        raise Unavailable("SLOW_BOOK")
    result = {"asks": book["asks"], "bids": book["bids"], "received": received}
    quote_metrics(result, received)
    return result


def collect(rows, unresolved):
    prices, snapshots = {}, {}
    sources = {r["pair"]: epoch(r["signal_candle_utc"]) for r in rows}
    pairs = sorted(set(sources) | unresolved)
    if not 1 <= len(pairs) <= 60 or any(not PAIR.fullmatch(p) for p in pairs):
        raise ValueError("Invalid pair list")
    for pair in pairs:
        try:
            cutoff = int(time.time()) // STEP * STEP
            prices[pair] = recent(pair, cutoff)
            if pair not in sources:
                continue
            if sources[pair] + STEP != cutoff:
                raise Unavailable("OUTSIDE_WINDOW")
            time.sleep(1)
            book = depth(pair)
            snapshots[pair] = {"book": book, "now": time.time()}
        except Unavailable as e:
            snapshots[pair] = {"error": str(e)}
        except ERRORS as e:
            reason = "BOOK_UNAVAILABLE" if pair in prices else "OHLC_UNAVAILABLE"
            print(pair, reason, type(e).__name__, flush=True)
            snapshots[pair] = {"error": reason}
        finally:
            time.sleep(1)
    return prices, snapshots


LABELS = {
    "RANGE": "Tendenza debole", "EXTREME": "Volatilità elevata",
    "HOUR_DISAGREES": "Manca conferma a 1 ora", "NO_BREAKOUT": "Rottura non confermata",
    "LOW_VOLUME": "Volume insufficiente", "LOW_TURNOVER": "Controvalore insufficiente",
    "SHALLOW_BOOK": "Profondità insufficiente", "WIDE_SPREAD": "Spread alto",
    "QUOTE_OUTSIDE_ZONE": "Prezzo fuori zona", "ACCEPTED": "Piano ammesso",
}


def display(state):
    def fmt(x):
        return "—" if x is None else f"{x:.2f}".replace(".", ",")
    def time_label(t):
        return t[:19].replace("T", " ") + " UTC"
    text = ["# V1 e V2 · Confronto in simulazione", "",
            "**Solo capitale virtuale.** Nessun ordine o invio Telegram.", "",
            f"Avvio comune il {time_label(state['started'])}. "
            "Il conto storico della V1 resta separato.", ""]
    if not state["batches"]:
        return "\n".join(text + ["In attesa della prima scansione valida.", ""])
    text += [f"Aggiornamento del {time_label(state['as_of'])}. "
             f"[Scansione originale](https://github.com/Zhari97/Trading-bot-System-/actions/runs/{state['last_run']}) "
             f"· [Regole e limiti](https://github.com/Zhari97/Trading-bot-System-/tree/main/shadow_v2)", "",
             f"Scansioni registrate **{state['batches']}** · Coppie confrontate **{state['matched']}** "
             f"su {state['attempts']} valutazioni · Intervalli mancanti tra scansioni **{state['missed_intervals']}**.", "",
             "| Strategia | Saldo | Netto | Costi | Piani | Chiuse | Aperte | Calo massimo | Direzione a 4 ore |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm in ARMS:
        a, d = state["accounts"][arm], state["four_hours"][arm]
        risk = "—" if a["max_drawdown_pct"] is None else fmt(a["max_drawdown_pct"]) + "%"
        hit = (f"{d['counts'].get('HIT',0)}/{d['evaluated']}" if d["evaluated"] else "—")
        text.append(f"| {arm.upper()} | {fmt(a['balance_eur'])} € | {fmt(a['net_eur'])} € "
                    f"| {fmt(a['costs_eur'])} € | {a['plans']} | {a['closed']} | "
                    f"{a['counts'].get('OPEN', 0)} | {risk} | {hit} |")
    text += ["", "Riesame possibile, nessun passaggio automatico." if state["status"] == "REVIEW" else
             "Raccolta in corso. Primo riesame dopo almeno 30 giorni e 100 chiusure per ciascuna versione.",
             "", "## Ultimo controllo", "",
             "| Coppia | Regime V2 | V1 | V2 | Motivo V2 | Volume relativo | Spread in punti base |",
             "| --- | --- | --- | --- | --- | ---: | ---: |"]
    for row in state["latest"]:
        if "excluded" in row:
            text.append(f"| {row['pair']} | — | — | — | Esclusa · {row['excluded']} | — | — |")
        else:
            text.append(f"| {row['pair']} | {row['regime']} | {row['v1']} | {row['v2']} | "
                        f"{LABELS[row['reason']]} | {fmt(row['volume_ratio'])}× | {fmt(row['spread_bps'])} |")
    text += ["", "## Esiti delle valutazioni V2 dall'avvio", "",
             "| Primo filtro determinante | Valutazioni |", "| --- | ---: |"]
    for name, count in sorted(state["reasons"].items(), key=lambda x: -x[1]):
        text.append(f"| {LABELS[name]} | {count} |")
    for name, count in sorted(state["excluded"].items()):
        text.append(f"| Escluse per qualità dei dati · {name} | {count} |")
    return "\n".join(text) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--initialize", action="store_true")
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--source-commit")
    parser.add_argument("--build")
    opts = parser.parse_args()
    root = opts.root
    if opts.initialize:
        initialize(root)
    state, ledgers, directions = restore(root)
    if opts.journal:
        if not opts.run_id or not all(re.fullmatch(r"[a-f0-9]{40}", x or "")
                                      for x in (opts.source_commit, opts.build)):
            raise ValueError("Missing or invalid workflow references")
        rows = [json.loads(s) for s in opts.journal.read_text().splitlines() if s]
        if state["last_run"] != opts.run_id:
            prices, snapshots = collect(rows, required_markets(ledgers, directions))
            state = update(root, opts.run_id, opts.source_commit, opts.build, rows, prices,
                           snapshots, datetime.now(timezone.utc))
    elif not opts.initialize:
        raise ValueError("No current scan provided")
    (root/"README.md").write_text(display(state))
    print("Batches", state["batches"], "matched", state["matched"], "excluded", state["excluded"])
    if state["latest"]:
        print("Latest", [(r["pair"], r.get("reason", r.get("excluded"))) for r in state["latest"]])


if __name__ == "__main__":
    main()
