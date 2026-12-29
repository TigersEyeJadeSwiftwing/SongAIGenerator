"""Download the CPU engine and the compressed MiniMax Music 3 model.

Run this from SETUP.bat.  It downloads:
  1. audio.cpp v0.9.9 for Windows x64, CPU only (about 42 MB)
  2. The Q4 compressed MiniMax Music 3 GGUF package (about 8.1 GB)

Only the default Q4 model files are downloaded.  The bigger Q8 and BF16 files
in the same repository are skipped.  Finished files are kept, so SETUP.bat
can be run again to continue an interrupted download.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = APP_DIR / "runtime"
MODEL_DIR = APP_DIR / "models" / "MiniMax-Music3-GGUF"

RUNTIME_URL = (
    "https://github.com/0xShug0/audio.cpp/releases/download/"
    "v0.9.9/audio-v0.9.9-bin-windows-x64-cpu-portable.zip"
)
RUNTIME_SHA256 = "ff5bd6f59d5ab11b765f0b1253df74da63b4edf153845d68064ddfa2decc410f"

REPO_ID = "audio-cpp/MiniMax-Music3-GGUF"
ALLOW_PATTERNS = [
    "config.json",
    "config/*",
    "tokenizer/*",
    "LICENSE",
    "language_model_q4_0.gguf",
    "rvq_depth_decoder_q4_k.gguf",
    "condition_encoder.gguf",
    "transformer_q4_0.gguf",
    "vocoder.gguf",
]

MODEL_REQUIRED = [
    "config.json",
    "config/language_model.json",
    "config/rvq_depth_decoder.json",
    "config/condition_encoder.json",
    "config/transformer.json",
    "config/vocoder.json",
    "tokenizer/tokenizer.json",
    "tokenizer/tokenizer_config.json",
    "language_model_q4_0.gguf",
    "rvq_depth_decoder_q4_k.gguf",
    "condition_encoder.gguf",
    "transformer_q4_0.gguf",
    "vocoder.gguf",
]

# Catch a cut-off or wrong file before the app tries to use it.
MIN_SIZES = {
    "language_model_q4_0.gguf": 5_900_000_000,
    "rvq_depth_decoder_q4_k.gguf": 390_000_000,
    "condition_encoder.gguf": 95_000_000,
    "transformer_q4_0.gguf": 1_300_000_000,
    "vocoder.gguf": 200_000_000,
}

RUNTIME_REQUIRED = [
    "audiocpp_cli.exe",
    "ggml.dll",
    "ggml-base.dll",
    "model_specs/minimax_music3.json",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_runtime() -> bool:
    missing = [name for name in RUNTIME_REQUIRED if not (RUNTIME_DIR / name).is_file()]
    if not missing:
        print(f"CPU engine is already present: {RUNTIME_DIR}")
        return True

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    archive = APP_DIR / "runtime-download.zip.part"
    print()
    print("Downloading the audio.cpp CPU engine (about 42 MB)...")
    try:
        request = urllib.request.Request(RUNTIME_URL, headers={"User-Agent": "MiniMaxMusic3-Windows"})
        with urllib.request.urlopen(request, timeout=120) as response, open(archive, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            last_print = -1
            while True:
                block = response.read(1024 * 256)
                if not block:
                    break
                out.write(block)
                done += len(block)
                percent = int(done * 100 / total) if total else 0
                if percent >= last_print + 5:
                    last_print = percent
                    print(f"  CPU engine download: {percent}%", flush=True)
    except Exception as exc:
        print("The CPU engine download failed:")
        print(str(exc)[:600])
        print("Check the internet connection, then run SETUP.bat again.")
        return False

    actual = _sha256(archive)
    if actual.lower() != RUNTIME_SHA256.lower():
        print("The CPU engine download is damaged (checksum mismatch).")
        print("Run SETUP.bat again to download it again.")
        try:
            archive.unlink()
        except OSError:
            pass
        return False

    print("Unpacking the CPU engine...")
    try:
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                name = info.filename
                if name.endswith("/") or name.startswith("tools/"):
                    continue
                # Keep the program, its DLLs, the licence, and the model specs.
                if "/" in name and not name.startswith("model_specs/"):
                    continue
                target = (RUNTIME_DIR / name).resolve()
                if RUNTIME_DIR.resolve() not in target.parents and target != RUNTIME_DIR.resolve():
                    continue
                zf.extract(info, RUNTIME_DIR)
    except Exception as exc:
        print("The CPU engine could not be unpacked:")
        print(str(exc)[:600])
        return False
    finally:
        try:
            archive.unlink()
        except OSError:
            pass

    missing = [name for name in RUNTIME_REQUIRED if not (RUNTIME_DIR / name).is_file()]
    if missing:
        print("Some CPU engine files are missing after unpacking:")
        for name in missing:
            print("  " + name)
        return False
    print("CPU engine is ready.")
    return True


def _existing_model_bytes() -> int:
    total = 0
    try:
        for path in MODEL_DIR.rglob("*"):
            if path.is_file():
                total += path.stat().st_size
    except OSError:
        pass
    return total


def _model_ok() -> list[str]:
    bad = []
    for name in MODEL_REQUIRED:
        path = MODEL_DIR / name
        if not path.is_file():
            bad.append(name)
            continue
        minimum = MIN_SIZES.get(name)
        if minimum is not None and path.stat().st_size < minimum:
            bad.append(name + " (too small)")
    return bad


def download_model() -> bool:
    bad = _model_ok()
    if not bad:
        total = _existing_model_bytes()
        print(f"Compressed model is already present ({total / 1024**3:.1f} GB): {MODEL_DIR}")
        return True

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    existing = _existing_model_bytes()
    still_needed = max(0, int(8_200_000_000 - existing))
    free = shutil.disk_usage(APP_DIR).free
    reserve = 1_500_000_000
    if free < still_needed + reserve:
        print()
        print("Not enough free disk space.")
        print("Setup needs about 10 GB free in total for the compressed model and the engine.")
        print(f"Free space on this drive: {free / 1024**3:.1f} GB")
        print(f"Still to download: about {still_needed / 1024**3:.1f} GB")
        print("Free some space, then run SETUP.bat again. A partial download is kept and reused.")
        return False

    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        print("The Hugging Face download helper is missing. Run SETUP.bat again.")
        return False

    print()
    print("Downloading the compressed MiniMax Music 3 model (about 8.1 GB).")
    print("This is a one-time download. It is much smaller than the full 29 GB model.")
    print("If it stops, run SETUP.bat again; finished files are kept.")
    try:
        snapshot_download(
            repo_id=REPO_ID,
            local_dir=str(MODEL_DIR),
            allow_patterns=ALLOW_PATTERNS,
            max_workers=4,
        )
    except Exception as exc:
        print()
        print("The model download did not finish:")
        print(str(exc)[:800])
        print()
        print("Check the internet connection and free disk space, then run SETUP.bat again.")
        return False

    bad = _model_ok()
    if bad:
        print("The download finished, but some files are missing or too small:")
        for name in bad:
            print("  " + name)
        print("Run SETUP.bat again to continue the download.")
        return False

    total = _existing_model_bytes()
    print(f"Model download complete ({total / 1024**3:.1f} GB).")
    return True


def main() -> int:
    if not download_runtime():
        return 1
    if not download_model():
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
