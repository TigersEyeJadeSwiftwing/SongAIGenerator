# Song AI Generator

A local desktop app that makes songs from a style description and lyrics.
It runs the MiniMax Music 3 model on a Windows 11 computer.
It can use the CPU, or an NVIDIA GPU with CUDA and 8 GB of video memory.
After setup, it works without the internet.

This is an unofficial, community-made app.
It is not made by, or connected to, MiniMax.

## Features

- A full window app for Windows 11. No command line typing is needed.
- CPU mode uses a compressed copy of the model (about 8.1 GB), so it fits
  on a computer with 16 GB of RAM. Songs can be up to 300 seconds (5 minutes).
- Optional NVIDIA GPU mode uses a separate engine and a smaller model set
  (about 6.5 GB) for cards with 8 GB of video memory.
- The app turns your Style text into the structured caption that the model
  was trained on.
- Batch jobs from one or more .TXT files, with up to 256 songs in one run.
- Multiple takes, fixed or new random seeds, Style strength, Steps, and
  Threads (1 to 256).
- A portable Python copy in the `python` subfolder is used first when it
  works. An installed Python from python.org is used otherwise.
- Nine ready-to-run example files in the `examples` folder.

## Requirements

- Windows 11 (64-bit).
- 64-bit Python 3.11, 3.12, or 3.13 from python.org. Python 3.12 is
  recommended.
- 16 GB of RAM. 32 GB is more comfortable for long songs.
- About 12 GB of free disk space for the CPU version.
- About 9 GB more free disk space if you also want the GPU version.
- Internet access for the one-time setup only.
- Optional, for GPU mode: an NVIDIA GPU (GTX 16 or RTX 20 series or newer)
  with 8 GB of video memory and a recent NVIDIA driver.

## Get started

1. On this page, click the green **Code** button, then **Download ZIP**.
   If a ZIP file is attached to the Releases, you can use that too.
2. Unzip it. Keep the `MiniMaxMusic3-Windows` folder in a simple place, for
   example `C:\MiniMaxMusic3`. Do not run the app from inside the ZIP file.
3. Open the `MiniMaxMusic3-Windows` folder and double-click `SETUP.bat`.
   It installs the window library and downloads the CPU engine and the
   compressed model (about 8.1 GB).
4. For GPU mode, double-click `SETUP_CUDA.bat` too. This step is optional.
5. Start the app from the new desktop shortcut "MiniMax Music 3", or
   double-click `RUN MiniMax Music 3.bat`.
6. Type a Song Name, Style, and Lyrics. Keep Length at 15 seconds for your
   first test. Click "Generate song".

The full instructions are in
[MiniMaxMusic3-Windows/README.txt](MiniMaxMusic3-Windows/README.txt).
The "Open README" button in the app shows the same file.

CPU songs are slow. A 15 second test can take many minutes, and a 5 minute
song can take many hours on a slow CPU.

## What is in this repository

| Path | What it is |
|---|---|
| `MiniMaxMusic3-Windows/` | The app, the setup scripts, the examples, and the full README.txt |
| `LICENSE` | The MIT license for this app's own code |
| `.gitignore` | Keeps big files, songs, and private settings out of Git |

The model files and the engine files are not in this repository.
The setup scripts download them from their authors. Setup checks the size
and the checksum of each download.

## License

The code in this repository (the app, the setup scripts, and the examples)
is released under the MIT License. See [LICENSE](LICENSE).

The MIT License covers only this app's own code.
It does not cover the model weights, the engines, or the other parts below.
Each part keeps its own license.

## Credits and licenses

- **MiniMax Music 3 model** by MiniMax:
  https://huggingface.co/MiniMaxAI/MiniMax-Music3
  The model uses the MiniMax-Music3 Community License. Read the LICENSE file
  that setup downloads with the model before commercial use. The license
  says:
  - Keep the MiniMax copyright notice and license with any copy.
  - Follow the Acceptable Use Policy in the license.
  - A commercial product or service must show "MiniMax-Music3" on its
    user interface.
  - Yearly revenue over 20 million US dollars from such products needs
    prior written approval from MiniMax.
  - A hosted service that lets others make songs must have safeguards
    against misuse.
- **Compressed CPU model files** (GGUF): https://huggingface.co/audio-cpp/MiniMax-Music3-GGUF
  They follow the same MiniMax-Music3 Community License.
- **8 GB GPU model files** (GGUF):
  https://huggingface.co/scragnog/MiniMax-Music3-GGUF and
  https://huggingface.co/Serveurperso/MiniMax-Music3-GGUF
  They follow the same MiniMax-Music3 Community License.
- **audio.cpp CPU engine** v0.9.9 by 0xShug0 and contributors:
  https://github.com/0xShug0/audio.cpp
  Apache License 2.0. Copyright 2026 ShugoAI LLC. Setup keeps its LICENSE
  file in the `runtime` folder.
- **minimaxmusic.cpp GPU engine** by ServeurpersoCom and contributors:
  https://github.com/ServeurpersoCom/minimaxmusic.cpp
  MIT License. Setup gets it from the MiniMax Music3 Studio 4.0.3 portable
  release by timoncool: https://github.com/timoncool/MiniMax-Music3-Studio
  (MIT License).
- **NVIDIA cuBLAS 12.9**:
  https://developer.nvidia.com/cuda-downloads
  It comes with NVIDIA's license for redistributable CUDA files. Setup
  downloads it; this repository does not contain it.
- **PySide6** (the Qt window library): https://doc.qt.io/qtforpython-6
  LGPLv3, GPLv3, or a commercial Qt license. Setup installs it from PyPI.
  This repository only lists it in `requirements.txt` and does not contain
  PySide6 files.
- **huggingface-hub** (the model download helper):
  https://github.com/huggingface/huggingface_hub
  Apache License 2.0. Setup installs it from PyPI.
- **Python**: https://www.python.org (Python Software Foundation License).

The two engines are separate community programs. They are not made by
MiniMax. MiniMax Music 3 Studio is also not made by MiniMax.

## Notes

- Results vary. The same text and the same seed give similar, but not
  always identical, results on different computers.
- The compressed model files are smaller and faster than the full model,
  but the sound quality can be a little lower. The GPU model set is smaller
  again, so its quality can be a little lower than the CPU set.
- On a 16 GB computer, a 300 second song is close to the memory limit.
  Close other large programs first. If it fails, try Length 120 or less.
- On an 8 GB NVIDIA card, songs over about 120 seconds may not fit in video
  memory. Use a shorter Length, or leave the GPU box unticked.
