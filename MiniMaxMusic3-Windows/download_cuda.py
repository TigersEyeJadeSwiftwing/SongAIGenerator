"""Download the separate NVIDIA GPU (CUDA) engine and 8 GB model set.

Run this from SETUP_CUDA.bat.  It downloads:
  1. The native CUDA engine (minimaxmusic.cpp mm-server.exe) from the
     MiniMax Music3 Studio 4.0.3 portable release (about 495 MB).
  2. NVIDIA cuBLAS 12.9 for the CUDA 12 backend (about 550 MB).
  3. The Q3/Q4 "Minimal" GGUF model set for 8 GB video cards (about 6.5 GB).

Everything goes into its own folders:
  cuda_runtime\\                       the GPU engine, CUDA backend and DLLs
  models\\MiniMax-Music3-CUDA-8GB\\    the GPU GGUF model files

The CPU files (runtime\\, models\\MiniMax-Music3-GGUF\\) are not changed.
Finished files are kept, so SETUP_CUDA.bat can be run again to continue an
interrupted download.  No PyTorch is installed.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

APP_DIR = Path(__file__).resolve().parent
CUDA_DIR = APP_DIR / "cuda_runtime"
MODEL_DIR = APP_DIR / "models" / "MiniMax-Music3-CUDA-8GB"
DOWNLOAD_DIR = APP_DIR / "cuda_downloads"

ENGINE_URL = (
    "https://github.com/timoncool/MiniMax-Music3-Studio/releases/download/"
    "v4.0.3/MiniMax-Music3-Studio-4.0.3-portable.zip"
)
ENGINE_SHA256 = "a185fd2fcc36c194223ea20c4e2a394a7d0917eb99f2ff18ff5d6c16dcf96a80"
ENGINE_BYTES = 494_955_750

# NVIDIA's redistributable cuBLAS 12.9 archive.  The CUDA 12 engine backend
# needs cublas64_12.dll and cublasLt64_12.dll.
CUBLAS_URL = (
    "https://developer.download.nvidia.com/compute/cuda/redist/libcublas/"
    "windows-x86_64/libcublas-windows-x86_64-12.9.1.4-archive.zip"
)
CUBLAS_SHA256 = "d534d98b0b453a98914dbf3adf47d7e84b55037abf02f87466439e1dcef581ed"
CUBLAS_BYTES = 549_755_186
CUBLAS_FILES = ("cublas64_12.dll", "cublasLt64_12.dll")

# The 8 GB model set from MiniMax Music3 Studio 4.0.3 ("Minimal"):
#   LM Q3_K_M, depth decoder Q4_K_M, DiT Q3_K_M, and the F32 condition
#   encoder and vocoder.  Total: about 6.5 GB.
MODEL_FILES = [
    (
        "mm3-lm-Q3_K_M.gguf",
        "https://huggingface.co/scragnog/MiniMax-Music3-GGUF/resolve/"
        "6781ce79b21beb7413f6b2358cd4adb355217c3d/mm3-lm-Q3_K_M.gguf?download=true",
        4_589_971_808,
        "65a1ee35212547a95ed19067c5b3bc3492725d55e754729e693e4141396064a5",
    ),
    (
        "mm3-depth-Q4_K_M.gguf",
        "https://huggingface.co/scragnog/MiniMax-Music3-GGUF/resolve/"
        "6781ce79b21beb7413f6b2358cd4adb355217c3d/mm3-depth-Q4_K_M.gguf?download=true",
        404_836_256,
        "77e729d6e0599ed7928a3c0f13a36e1d3ef5f7de9259eaf01a19445549fa958e",
    ),
    (
        "MiniMax-Music3-condition_encoder-F32.gguf",
        "https://huggingface.co/Serveurperso/MiniMax-Music3-GGUF/resolve/"
        "9cdffedb54de2509ae55a6831a677645fb353a7d/MiniMax-Music3-condition_encoder-F32.gguf?download=true",
        100_672_192,
        "ebb69ec6e6d730b4dcc48ba1b51da4f201514cbaaa7cae0c8d6259d3b178efb0",
    ),
    (
        "mm3-dit-Q3_K_M.gguf",
        "https://huggingface.co/scragnog/MiniMax-Music3-GGUF/resolve/"
        "6781ce79b21beb7413f6b2358cd4adb355217c3d/mm3-dit-Q3_K_M.gguf?download=true",
        1_138_427_712,
        "f1a67119c34ede23e27240d3ebd630fa492247e1d0184263574482302ab48f3f",
    ),
    (
        "MiniMax-Music3-vocoder-F32.gguf",
        "https://huggingface.co/Serveurperso/MiniMax-Music3-GGUF/resolve/"
        "9cdffedb54de2509ae55a6831a677645fb353a7d/MiniMax-Music3-vocoder-F32.gguf?download=true",
        306_102_784,
        "4eaa451e54fa755cfe7b0fd15b0bfe64458db35b822e1d250488d0a2a363507d",
    ),
]

ENGINE_FILES = [
    "mm-server.exe",
    "ggml.dll",
    "ggml-base.dll",
    "cudart64_12.dll",
    "cuda12/ggml-cuda.dll",
    "ggml-cpu-x64.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "msvcp140.dll",
    "msvcp140_1.dll",
    "vcomp140.dll",
]
MODEL_NAMES = [item[0] for item in MODEL_FILES]



def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _part_size(path: Path) -> int:
    try:
        return path.stat().st_size if path.is_file() else 0
    except OSError:
        return 0


def _download(url: str, target: Path, expected_bytes: int, label: str) -> bool:
    """Download url into target (with resume).  On success target is complete."""
    part = target.with_name(target.name + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    existing = _part_size(part)
    if existing > expected_bytes > 0:
        try:
            part.unlink()
        except OSError:
            pass
        existing = 0

    headers = {"User-Agent": "MiniMaxMusic3-Windows-CUDA"}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(url, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=120)
    except urllib.error.HTTPError as exc:
        if exc.code == 416 and existing:
            # A stale or already complete partial file.  Start it again.
            try:
                part.unlink()
            except OSError:
                pass
            return _download(url, target, expected_bytes, label)
        print(f"The {label} download failed:")
        print(str(exc)[:600])
        return False
    except Exception as exc:
        print(f"The {label} download failed:")
        print(str(exc)[:600])
        return False

    with response:
        status = getattr(response, "status", 200)
        if existing and status == 206:
            mode = "ab"
            done = existing
            print(f"  {label}: continuing from {done / 1_000_000_000:.2f} GB", flush=True)
        else:
            mode = "wb"
            done = 0
        length = int(response.headers.get("Content-Length") or 0)
        total = (done + length) if length else expected_bytes
        last_percent = -1
        last_print = 0.0
        try:
            with open(part, mode) as out:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    out.write(block)
                    done += len(block)
                    now = time.time()
                    percent = int(done * 100 / total) if total else 0
                    if total and percent >= last_percent + 2 and (percent >= 100 or now - last_print >= 3.0):
                        last_percent = percent
                        last_print = now
                        print(
                            f"  {label}: {min(100, percent)}% "
                            f"({done / 1_000_000_000:.2f} of {total / 1_000_000_000:.2f} GB)",
                            flush=True,
                        )
                    elif now - last_print >= 15.0:
                        last_print = now
                        print(
                            f"  {label}: {done / 1_000_000_000:.2f} GB downloaded",
                            flush=True,
                        )
        except Exception as exc:
            print()
            print(f"The {label} download stopped early:")
            print(str(exc)[:600])
            print("Run SETUP_CUDA.bat again to continue from this point.")
            return False

    actual = _part_size(part)
    if expected_bytes and actual != expected_bytes:
        print(f"The {label} download is not complete ({actual:,} of {expected_bytes:,} bytes).")
        try:
            part.unlink()
        except OSError:
            pass
        return False
    try:
        part.replace(target)
    except OSError as exc:
        print(f"The {label} file could not be saved: {exc}")
        return False
    return True


def _extract_engine_zip(archive: Path) -> None:
    prefix = "resources/minimaxmusic-cpp/"
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir() or not name.startswith(prefix):
                continue
            rel = name[len(prefix):]
            # Keep the server, its DLLs and the CUDA 12 backend.  The CUDA 13
            # backend, Vulkan DLL, PDB symbols and extra tools are not needed.
            if (
                not rel
                or rel.endswith(".pdb")
                or rel in ("neural-codec.exe", "ggml-vulkan.dll")
                or rel.startswith("cuda13/")
            ):
                continue
            target = (CUDA_DIR / rel).resolve()
            if CUDA_DIR.resolve() not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)


def _extract_cublas_zip(archive: Path) -> None:
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            base = PurePosixPath(info.filename.replace("\\", "/")).name
            if base not in CUBLAS_FILES:
                continue
            target = (CUDA_DIR / base).resolve()
            if target.parent != CUDA_DIR.resolve():
                continue
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)


def _missing_engine_files() -> list[str]:
    return [name for name in ENGINE_FILES if not (CUDA_DIR / name).is_file()]


def _missing_cublas_files() -> list[str]:
    return [name for name in CUBLAS_FILES if not (CUDA_DIR / name).is_file()]


def download_runtime() -> bool:
    missing_engine = _missing_engine_files()
    missing_cublas = _missing_cublas_files()
    if not missing_engine and not missing_cublas:
        print(f"CUDA engine is already present: {CUDA_DIR}")
        return True

    CUDA_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    if missing_engine:
        archive = DOWNLOAD_DIR / "engine.zip"
        print()
        print("Downloading the CUDA engine (about 495 MB)...")
        if not _download(ENGINE_URL, archive, ENGINE_BYTES, "CUDA engine"):
            return False
        actual = _sha256(archive)
        if actual.lower() != ENGINE_SHA256.lower():
            print("The CUDA engine download is damaged (checksum mismatch).")
            print("Run SETUP_CUDA.bat again to download it again.")
            try:
                archive.unlink()
            except OSError:
                pass
            return False
        print("Unpacking the CUDA engine...")
        try:
            _extract_engine_zip(archive)
        except Exception as exc:
            print("The CUDA engine could not be unpacked:")
            print(str(exc)[:600])
            return False
        finally:
            try:
                archive.unlink()
            except OSError:
                pass

    if missing_cublas:
        archive = DOWNLOAD_DIR / "cublas12.zip"
        print()
        print("Downloading NVIDIA cuBLAS 12.9 for the CUDA 12 backend (about 550 MB)...")
        print("This file comes from NVIDIA. It is the math library the GPU engine needs.")
        if not _download(CUBLAS_URL, archive, CUBLAS_BYTES, "NVIDIA cuBLAS"):
            return False
        actual = _sha256(archive)
        if actual.lower() != CUBLAS_SHA256.lower():
            print("The NVIDIA cuBLAS download is damaged (checksum mismatch).")
            print("Run SETUP_CUDA.bat again to download it again.")
            try:
                archive.unlink()
            except OSError:
                pass
            return False
        print("Unpacking NVIDIA cuBLAS...")
        try:
            _extract_cublas_zip(archive)
        except Exception as exc:
            print("NVIDIA cuBLAS could not be unpacked:")
            print(str(exc)[:600])
            return False
        finally:
            try:
                archive.unlink()
            except OSError:
                pass

    missing = _missing_engine_files() + _missing_cublas_files()
    if missing:
        print("Some CUDA engine files are missing after unpacking:")
        for name in missing:
            print("  " + name)
        return False
    print("CUDA engine is ready.")
    return True


def _existing_model_bytes() -> int:
    total = 0
    for name in MODEL_NAMES:
        total += _part_size(MODEL_DIR / name)
    return total


def download_models() -> bool:
    missing = [
        (name, _part_size(MODEL_DIR / name))
        for name, _url, size, _sha in MODEL_FILES
        if _part_size(MODEL_DIR / name) != size
    ]
    if not missing:
        total = _existing_model_bytes()
        print(f"8 GB GPU model is already present ({total / 1024**3:.1f} GB): {MODEL_DIR}")
        return True

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print()
    print("Downloading the 8 GB GPU model set (about 6.5 GB).")
    print("These are the smaller Q3/Q4 files for NVIDIA cards with 8 GB of video memory.")
    print("If it stops, run SETUP_CUDA.bat again; finished and partial files are kept.")

    for name, url, size, sha in MODEL_FILES:
        target = MODEL_DIR / name
        if target.is_file():
            if target.stat().st_size == size:
                print(f"  {name}: already present")
                continue
            print(f"  {name}: wrong size, download again")
            try:
                target.unlink()
            except OSError:
                pass
        print(f"Downloading {name} ({size / 1_000_000_000:.2f} GB)...")
        if not _download(url, target, size, name):
            print()
            print("The GPU model download did not finish.")
            print("Check the internet connection and free disk space, then run SETUP_CUDA.bat again.")
            return False
        actual = _sha256(target)
        if actual.lower() != sha.lower():
            print(f"{name} is damaged (checksum mismatch).")
            print("Run SETUP_CUDA.bat again to download it again.")
            try:
                target.unlink()
            except OSError:
                pass
            return False
        print(f"  {name}: complete")

    bad = [
        name
        for name, _url, size, _sha in MODEL_FILES
        if not (MODEL_DIR / name).is_file() or (MODEL_DIR / name).stat().st_size != size
    ]
    if bad:
        print("The download finished, but some GPU model files are missing or wrong:")
        for name in bad:
            print("  " + name)
        return False
    total = _existing_model_bytes()
    print(f"8 GB GPU model download complete ({total / 1024**3:.1f} GB).")
    return True


def _free_space_check() -> bool:
    needed = 0
    if _missing_engine_files():
        needed += max(0, ENGINE_BYTES - _part_size(DOWNLOAD_DIR / "engine.zip.part"))
    if _missing_cublas_files():
        needed += max(0, CUBLAS_BYTES - _part_size(DOWNLOAD_DIR / "cublas12.zip.part"))
    for name, _url, size, _sha in MODEL_FILES:
        if _part_size(MODEL_DIR / name) != size:
            needed += max(0, size - _part_size(MODEL_DIR / (name + ".part")))
    reserve = 1_500_000_000
    free = shutil.disk_usage(APP_DIR).free
    if free < needed + reserve:
        print()
        print("Not enough free disk space.")
        print("The GPU setup needs about 9 GB free in total (7.1 GB download plus unpacked files).")
        print(f"Free space on this drive: {free / 1024**3:.1f} GB")
        print(f"Still to download: about {needed / 1024**3:.1f} GB")
        print("Free some space, then run SETUP_CUDA.bat again. Partial downloads are kept and reused.")
        return False
    return True


def main() -> int:
    if not _free_space_check():
        return 1
    if not download_runtime():
        return 1
    if not download_models():
        return 1
    try:
        shutil.rmtree(DOWNLOAD_DIR, ignore_errors=True)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
