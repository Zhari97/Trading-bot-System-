"""Rebuild intraday prices if artifacts expired, using the fixed 4h snapshot."""
import json
from pathlib import Path

from quant_lab.brake.capture import AUX, SOURCE, collect, digest, inputs


def restore(source=SOURCE, aux=AUX):
    lock = Path(__file__).with_name("locked.json")
    expected = json.loads(lock.read_text())
    if not (aux/"intraday.json").exists():
        collect(source, aux, snapshot=Path(__file__).with_name("extension.json"))
    for name in ("intraday", "extension"):
        if digest((aux/(name+".json")).read_bytes()) != expected[name]:
            raise ValueError(f"{name} inputs no longer match the evaluated sample")
    manifest = aux/"manifest.json"
    if manifest.exists() and manifest.read_bytes() != lock.read_bytes():
        (aux/"observed.json").write_bytes(manifest.read_bytes())
    manifest.write_bytes(lock.read_bytes())
    inputs(source, aux)
    print("Fixed input prices verified", expected["intraday"], expected["extension"])


if __name__ == "__main__":
    restore()
