"""Use the original snapshot of order limits even if the public venue changes it."""
import hashlib
import json
from pathlib import Path

from quant_lab.regimes.capture import SOURCE, capture, load


def restore(folder=SOURCE):
    lock = Path(__file__).with_name("locked.json")
    expected = json.loads(lock.read_text())
    if not (folder/"daily.json").exists():
        capture(folder)
    if hashlib.sha256((folder/"daily.json").read_bytes()).hexdigest() != expected["sha256"]:
        raise ValueError("Daily inputs no longer match the evaluated sample")
    # Keep any freshly retrieved metadata separate from the locked assumptions.
    original = folder/"manifest.json"
    if original.exists() and original.read_bytes() != lock.read_bytes():
        (folder/"observed.json").write_bytes(original.read_bytes())
    original.write_bytes(lock.read_bytes())
    _, manifest = load(folder)
    print("Fixed dataset", manifest["sha256"], "Venue snapshot", manifest["rules_observed"])


if __name__ == "__main__":
    restore()
