"""Install the pinned Qwen3 weights and llama.cpp CPU runner for Linux x86-64."""
import argparse
import hashlib
import json
import platform
import tarfile
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MODEL = "qwen3-0.6b-q4_k_m.gguf"
MODEL_DIGEST = "ebfd42b196c529c3b692c549585e62cc6e817b5a5aff8375b3724cdfbafa651a"
LICENSE_DIGEST = "43070e2d4e532684de521b885f385d0841030efa2b1a20bafb76133a5e1379c1"
RUNTIME = "llama-b13171-bin-ubuntu-x64.tar.gz"
RUNTIME_DIGEST = "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b"


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def download(request: Request, path: Path, expected: str) -> None:
    if path.is_file() and sha256(path) == expected:
        return
    print(f"Downloading {path.name}", flush=True)
    temporary = NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False)
    partial = Path(temporary.name)
    try:
        digest = hashlib.sha256()
        with temporary as target, urlopen(request, timeout=45) as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                target.write(block)
                digest.update(block)
        if digest.hexdigest() != expected:
            raise RuntimeError(f"Checksum mismatch for {path.name}.")
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def download_model_asset(path: Path, digest: str) -> None:
    repo = "ai/qwen3"
    for attempt in range(2):
        with urlopen(f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull",
                     timeout=15) as response:
            token = json.load(response)["token"]
        asset = Request(f"https://registry-1.docker.io/v2/{repo}/blobs/sha256:{digest}")
        asset.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            download(asset, path, digest)
            return
        except HTTPError as error:
            if error.code != 401 or attempt == 1:
                raise RuntimeError(f"Could not download {path.name} (HTTP {error.code}).") from error


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.home() / ".cache/emora-nao/local-model")
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "AMD64"}:
        parser.error("The pinned CPU runner is for Linux x86-64.")
    directory = args.directory.expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)

    archive = directory / RUNTIME
    download(Request(f"https://github.com/ggml-org/llama.cpp/releases/download/b13171/{RUNTIME}"),
             archive, RUNTIME_DIGEST)
    with tarfile.open(archive) as source:
        source.extractall(directory, filter="data")

    weights = directory / MODEL
    assets = [(weights, MODEL_DIGEST), (directory / "Qwen3-LICENSE.txt", LICENSE_DIGEST)]
    for path, digest in assets:
        if not path.is_file() or sha256(path) != digest:
            download_model_asset(path, digest)
    print(f"Model: {directory / MODEL}")
    print(f"Runner: {directory / 'llama-b13171/llama-server'}")


if __name__ == "__main__":
    main()
