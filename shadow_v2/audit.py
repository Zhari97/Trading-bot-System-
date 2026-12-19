"""Reconcile all linked daily observations with both paper ledgers. Read only."""
import argparse
import json
from collections import Counter
from pathlib import Path

from paper_trading import STEP, epoch
from shadow_v2.forward import ARMS, checked, plans_and_closed, restore


def require(condition, label):
    if not condition:
        raise ValueError("Comparison audit failed: " + label)


def follows_launch(root, journal):
    started = epoch(json.loads((root/"experiment.json").read_text())["started"])
    rows = [json.loads(s) for s in journal.read_text().splitlines() if s]
    if not rows:
        raise ValueError("Empty scan journal")
    return all(epoch(row["timestamp_utc"]) >= started for row in rows)


def verify_all(root):
    state, ledgers, directions = restore(root)
    reasons, excluded = Counter(), Counter()
    plans = {a: {} for a in ARMS}
    runs, last, prev = set(), None, None
    attempts = missed = 0
    for path in sorted((root/"scans").glob("*.jsonl")):
        for record in checked(path):
            row = record["payload"]
            require(record["event_type"] == "PAIRED_SCAN", "event type")
            require(row["previous"] == prev, "broken daily link")
            require(row["source_run"] not in runs, "repeated run")
            runs.add(row["source_run"])
            prev = {"day": path.stem, "hash": record["record_hash"]}
            pairs = row["pairs"]
            require(len({p["pair"] for p in pairs}) == len(pairs) > 0, "source pairs")
            attempts += len(pairs)
            fresh = []
            for item in pairs:
                candle = epoch(item["candle"])
                reason = item.get("excluded")
                if reason not in ("REPEATED_OR_OLD", "INVALID_TIME"):
                    require(last is None or candle > last, "repeated candle")
                    fresh.append(candle)
                if reason:
                    excluded[reason] += 1
                    continue
                require(item["v1"]["timestamp_utc"] == item["v2"]["timestamp_utc"], "clock")
                reasons[item["v2"]["reason"]] += 1
                for arm in ARMS:
                    signal = item[arm]
                    require(signal["pair"] == item["pair"] and
                            signal["signal_candle_utc"] == item["candle"], "signal identity")
                    if signal["paper_eligible"]:
                        key = item["pair"] + "/" + item["candle"]
                        plans[arm][key] = dict(key=key, **{k: signal[k] for k in
                            ("pair", "timestamp_utc", "price", "direction", "trade_plan")})
            require(bool(fresh), "no new candle")
            cutoff = max(fresh)
            if last is not None:
                missed += max(0, int((cutoff-last) // STEP)-1)
            last = cutoff
    require(prev == state["history"] and len(runs) == state["batches"], "scan count")
    require(attempts == state["attempts"] and missed == state["missed_intervals"], "coverage")
    require(dict(reasons) == state["reasons"] and sum(reasons.values()) == state["matched"],
            "matched observations")
    require(dict(excluded) == state["excluded"], "exclusions")
    if last is not None:
        require(last == epoch(state["last_candle"]) and row["heads"] == state["heads"], "heads")
    measured = set()
    for event in directions[1:]:
        data = event["payload"]
        key = (data["arm"], data["key"])
        require(key[1] in plans[key[0]] and key not in measured, "direction without unique plan")
        measured.add(key)
    for arm in ARMS:
        actual, _ = plans_and_closed(ledgers[arm])
        require(plans[arm] == actual, "missing or different plan in " + arm)
        if last is not None:
            require(len(actual) == state["accounts"][arm]["plans"], "plan count")
    return len(runs), attempts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--check-source", type=Path)
    options = parser.parse_args()
    if options.check_source:
        print("new" if follows_launch(options.root, options.check_source) else "before")
    else:
        print("Verified scans and observations", verify_all(options.root))
