"""Use frozen manifests. Regenerate missing archives only if needed."""
import json
from pathlib import Path

from quant_lab.selection.capture import FOLDER, capture, load


def restore(folder=FOLDER):
    locked = json.loads(Path(__file__).with_name("locked.json").read_text())
    if not (folder/"daily.json").exists():
        capture(folder, frozen=locked)
    _, meta = load(folder)
    print("New source verified", meta["sha256"])


if __name__ == "__main__":
    restore()
