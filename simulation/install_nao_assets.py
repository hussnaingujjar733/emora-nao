"""Download the pinned Webots NAO assets using the upstream licence and digests."""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("webots_root", type=Path)
    args = parser.parse_args()
    base = args.webots_root / "projects/robots/softbank/nao/protos"
    source = "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/robots/softbank/nao/protos/"
    manifest = json.loads((Path(__file__).parent / "assets/nao-r2025a.json").read_text())

    def install(item):
        name, digest = item
        target = base / name
        with urlopen(source + name, timeout=20) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"Webots asset checksum mismatch for {name}.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(install, manifest.items()))


if __name__ == "__main__":
    main()
