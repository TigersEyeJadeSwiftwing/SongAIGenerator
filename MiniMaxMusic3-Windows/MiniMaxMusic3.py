"""Song AI Generator - local desktop song maker for MiniMax Music 3 (CPU or NVIDIA GPU).

Double-click "RUN MiniMax Music 3.bat" to start this window.  The first run
needs SETUP.bat (CPU files) or SETUP_CUDA.bat (NVIDIA GPU files for 8 GB
cards).  After that, the app loads the models from the local models folders
and does not use the internet.
"""

from __future__ import annotations

import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import python_check
from music3_engine import (
    APP_DIR,
    DEFAULT_PRIORITY,
    LONG_SONG_SECONDS,
    MAX_DURATION,
    MAX_THREADS,
    MIN_DURATION,
    OUTPUT_DIR,
    PRIORITY_LABELS,
    STYLE_STRENGTH_DEFAULT,
    STYLE_STRENGTH_MAX,
    STYLE_STRENGTH_MIN,
    Engine,
    SetupNeededError,
    cpu_count,
    default_threads,
    pick_backend,
    progress_now,
    style_guidance,
    style_strength_value,
    tidy_lyrics,
)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    HAS_MEDIA = True
except Exception:  # Qt Multimedia can be absent if Qt was built without it.
    HAS_MEDIA = False

LOG_PATH = APP_DIR / "music3.log"
SETTINGS_PATH = APP_DIR / "music3_settings.json"
SPEED_PATH = APP_DIR / "music3_speed.json"
README_PATH = APP_DIR / "README.txt"
EXAMPLES_DIR = APP_DIR / "examples"
HIDE_WARNING_TEXT = "Hide this warning next time"
PYTHON_MISSING_TEXT = (
    "The app could not find a usable Python installation on this computer. "
    "Python is the program that runs MiniMax Music 3.\n\n"
    "Download Python 3.11, 3.12, or 3.13 (64-bit) from:\n"
    "https://www.python.org/downloads/windows/\n"
    "Python 3.12 (64-bit) is recommended. "
    "Keep the \"py launcher\" option ticked during installation.\n\n"
    "In a search engine, search for:\n"
    "Python 3.12 64-bit download for Windows\n\n"
    "You can also put a portable Python 3.11 to 3.13 (64-bit) in the \"python\" "
    "subfolder of this app folder.\n\n"
    "After you install Python, close this window and run SETUP.bat again. "
    "Click \"OK\" to close this warning."
)
SETUP_MISSING_TEXT = (
    "The app could not find the downloaded files it needs to make songs. "
    "This usually means that SETUP.bat or SETUP_CUDA.bat has not run yet.\n\n"
    "SETUP.bat downloads the CPU files (about 8.1 GB). SETUP_CUDA.bat downloads "
    "the NVIDIA GPU files for 8 GB cards (about 7.1 GB). Setup needs an internet "
    "connection. After setup, the app works offline.\n\n"
    "Click \"Close and run CPU setup (SETUP.bat)\" or \"Close and run GPU setup "
    "(SETUP_CUDA.bat)\". The app will close and the setup file will start in its "
    "own window. When setup says it is complete, close the setup window and "
    "start the app again (desktop shortcut or \"RUN MiniMax Music 3.bat\").\n\n"
    "Click \"OK\" to keep the app open. You cannot make songs until setup is "
    "complete.\n\n"
    "Tick \"Hide this warning next time\" to skip this warning in the future. "
    "Click \"Factory defaults\" to show it again."
)
SPEED_SAMPLES = 5            # use the last few finished songs for the estimate
SPEED_SPLIT_SAMPLES = 5      # use the last few finished songs for the stage split
SPEED_KEEP = 20              # keep this many finished songs in music3_speed.json
ETA_MIN_ELAPSED = 3.0        # wait a few seconds before showing the time left
ETA_MAX_PERCENT = 99         # the song is never 100% done until it is saved
MAX_SEED = 2147483647
STEPS_MIN = 4                # same limits as the Steps box
STEPS_MAX = 60
MAX_BATCH_SONGS = 256        # most songs one batch can make
MULTI_TAKE_MIN = 2           # same limits as the Multiple takes box
MULTI_TAKE_MAX = 10
MULTI_TAKE_DEFAULT = 2
PYTHON_REPORT: dict | None = None   # set in main(); shows which Python is used
_log_lock = threading.Lock()


def pick_new_seed(used: set[int]) -> int:
    """Pick a random seed that is not in used yet."""
    while True:
        seed = random.randint(0, MAX_SEED)
        if seed not in used:
            return seed


def log_line(message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    text = str(message).rstrip()
    line = f"[{stamp}] {text}\n"
    try:
        with _log_lock:
            with open(LOG_PATH, "a", encoding="utf-8") as handle:
                handle.write(line)
    except Exception:
        pass
    try:
        print(line, end="")
    except Exception:
        pass


def light_palette() -> QPalette:
    """Always use a light palette.

    On Windows 11 dark mode, Qt gives the app light text on dark backgrounds.
    The app has white text boxes, so that makes typed text white on white.
    A fixed light palette keeps all text dark and readable.
    """
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f6f3ec"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#24292f"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f6f3ec"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#24292f"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#24292f"))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#b42318"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#6e7781"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#24292f"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#f0a24b"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#1f2328"))
    palette.setColor(QPalette.ColorRole.Link, QColor("#8a2c0d"))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor("#8a2c0d"))
    return palette


def format_clock(milliseconds: int) -> str:
    total = max(0, int(milliseconds)) // 1000
    return f"{total // 60}:{total % 60:02d}"


def format_elapsed(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds} second" if seconds == 1 else f"{seconds} seconds"
    minutes, sec = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} min {sec} s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min"


def format_span(seconds: float) -> str:
    """Show a time length with hours, minutes, and seconds."""
    total = int(round(max(0.0, seconds)))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours} h {minutes} min {sec} s"
    if minutes:
        return f"{minutes} min {sec} s"
    return f"{sec} s"


# ---------------------------------------------------------------------------
# Time estimate and live progress.  When the engine prints its own progress
# lines (frames, then synthesis windows), the app uses them for the percent
# done and time left.  The app also learns from finished songs: seconds of
# work per second of music and per quality step, and the share of time taken
# by the frame stage.  That learned guess is the fallback before the first
# progress line arrives, or when an engine prints no progress lines.
# ---------------------------------------------------------------------------


def _read_speed_records() -> list[dict]:
    try:
        data = json.loads(SPEED_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _records_from_log() -> list[dict]:
    """Use finished songs in music3.log if no speed file exists yet."""
    records: list[dict] = []
    try:
        if not LOG_PATH.is_file() or LOG_PATH.stat().st_size > 4_000_000:
            return records
        lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return records
    steps = None
    requested = None
    for line in lines:
        if "GENERATE START" in line:
            match = re.search(r"\bsteps=(\d+)", line)
            steps = int(match.group(1)) if match else None
            match = re.search(r"\bduration=(\d+)", line)
            requested = float(match.group(1)) if match else None
        elif "GENERATE END" in line and steps:
            match = re.search(r"cancelled=(\w+) seconds=([\d.]+) elapsed=([\d.]+)", line)
            if match and match.group(1).lower() == "false":
                record = {
                    "seconds": float(match.group(2)),
                    "steps": steps,
                    "elapsed": float(match.group(3)),
                }
                if requested and requested > 0:
                    record["requested"] = requested
                records.append(record)
    return records[-SPEED_SAMPLES:]


def _rate_records(backend: str | None = None) -> list[dict]:
    """Pick finished songs that match the engine that will run the next song."""
    records = _read_speed_records()
    if not records:
        records = _records_from_log()
    if backend:
        tagged = [item for item in records if item.get("backend") == backend]
        if tagged:
            return tagged
        # Songs from an older app version have no engine tag.  Use them only
        # when there is no newer record for this engine.
        return [item for item in records if not item.get("backend")]
    return records


def load_speed_rates(backend: str | None = None) -> list[float]:
    """Seconds of work per second of music and per step, from recent songs."""
    rates = []
    for item in _rate_records(backend)[-SPEED_SAMPLES:]:
        try:
            seconds = float(item["seconds"])
            steps = float(item["steps"])
            elapsed = float(item["elapsed"])
            requested = float(item.get("requested") or 0.0)
        except (KeyError, TypeError, ValueError):
            continue
        # A song can end before the requested Length.  The next estimate is
        # for the requested Length, so use that when the record has it.
        base = requested if requested > 0 else seconds
        if base > 0 and steps > 0 and elapsed > 0:
            rates.append(elapsed / (base * steps))
    return rates


def speed_rate(backend: str | None = None) -> float | None:
    """Seconds of work per second of music and per step.

    The newest finished song has the most weight, so the rate changes as
    soon as a new song is done.
    """
    rates = load_speed_rates(backend)
    if not rates:
        return None
    weights = [2 ** index for index in range(len(rates))]
    return sum(rate * weight for rate, weight in zip(rates, weights)) / sum(weights)


def ar_share_for(backend: str | None = None) -> float:
    """Share of song time taken by the frame stage, from recent songs.

    The engine logs give the time of the frame (AR) stage and the synthesis
    (DiT) stage.  The newest finished song has the most weight.  Use 0.5
    (half and half) until a finished song has both times.
    """
    shares = []
    for item in _rate_records(backend)[-SPEED_SPLIT_SAMPLES:]:
        try:
            ar_seconds = float(item["ar_seconds"])
            dit_seconds = float(item["dit_seconds"])
        except (KeyError, TypeError, ValueError):
            continue
        if ar_seconds > 0 and dit_seconds > 0:
            shares.append(ar_seconds / (ar_seconds + dit_seconds))
    if not shares:
        return 0.5
    weights = [2 ** index for index in range(len(shares))]
    return sum(share * weight for share, weight in zip(shares, weights)) / sum(weights)


def _weighted_recent(values: list[float]) -> float | None:
    if not values:
        return None
    weights = [2 ** index for index in range(len(values))]
    return sum(value * weight for value, weight in zip(values, weights)) / sum(weights)


def frame_fill_for(backend: str | None = None) -> float:
    """Typical share of the frame budget that finished songs used.

    The engine can stop the frame stage early at its end-of-audio token, so
    the budget in "Frame done/total" is a maximum, not always the final count.
    The newest finished song has the most weight.  Use 1.0 (full budget)
    until a finished song has the frame counts.
    """
    fills = []
    for item in _rate_records(backend)[-SPEED_SPLIT_SAMPLES:]:
        try:
            frames = float(item["ar_frames"])
            budget = float(item["ar_budget"])
        except (KeyError, TypeError, ValueError):
            continue
        if frames > 0 and budget > 0:
            fills.append(min(1.0, max(0.05, frames / budget)))
    value = _weighted_recent(fills)
    return value if value is not None else 1.0


def dit_step_cost_for(backend: str | None = None) -> float | None:
    """Seconds of synthesis time per window and per quality step.

    The engine prints the synthesis stage time and the window count.  The
    newest finished song has the most weight.  Returns None until a finished
    song has those values.
    """
    costs = []
    for item in _rate_records(backend)[-SPEED_SPLIT_SAMPLES:]:
        try:
            dit_seconds = float(item["dit_seconds"])
            windows = float(item["dit_windows"])
            steps = float(item["steps"])
        except (KeyError, TypeError, ValueError):
            continue
        if dit_seconds > 0 and windows > 0 and steps > 0:
            costs.append(dit_seconds / (windows * steps))
    return _weighted_recent(costs)


def guess_total_seconds(duration: float, steps: float, backend: str | None = None) -> float | None:
    """Rough total time for a new song, based on earlier finished songs."""
    rate = speed_rate(backend)
    if rate is None or duration <= 0 or steps <= 0:
        return None
    total = rate * float(duration) * float(steps)
    return total if total > 0 else None


def guess_batch_seconds(plan: list[dict], start: int, backend: str | None = None) -> float | None:
    """Rough total time for the songs in a batch, from plan[start] to the end.

    Each song uses its own Length and Steps, because a batch can change them
    between songs.  The app calls this again at the start of every song, so
    the total uses the latest speed weights.
    """
    rate = speed_rate(backend)
    if rate is None:
        return None
    total = 0.0
    for song in plan[start:]:
        duration = float(song.get("duration", 0))
        steps = float(song.get("steps", 0))
        if duration <= 0 or steps <= 0:
            continue
        total += rate * duration * steps
    return total if total > 0 else None


def add_speed_sample(
    seconds: float,
    steps: float,
    elapsed: float,
    backend: str | None = None,
    ar_seconds: float | None = None,
    dit_seconds: float | None = None,
    requested: float | None = None,
    ar_frames: float | None = None,
    ar_budget: float | None = None,
    dit_windows: float | None = None,
) -> float | None:
    """Remember how long a finished song took, for the next estimate.

    Returns the new rough total for a song with the requested length and
    steps, so the caller can show the new estimate in the log.
    """
    if seconds <= 0 or steps <= 0 or elapsed <= 0:
        return None
    records = _read_speed_records()
    sample = {
        "seconds": round(float(seconds), 3),
        "steps": int(steps),
        "elapsed": round(float(elapsed), 1),
    }
    if backend:
        sample["backend"] = backend
    if requested and requested > 0:
        sample["requested"] = round(float(requested), 1)
    if ar_seconds and dit_seconds and ar_seconds > 0 and dit_seconds > 0:
        sample["ar_seconds"] = round(float(ar_seconds), 1)
        sample["dit_seconds"] = round(float(dit_seconds), 1)
    if ar_frames and ar_budget and ar_frames > 0 and ar_budget > 0:
        sample["ar_frames"] = int(ar_frames)
        sample["ar_budget"] = int(ar_budget)
    if dit_windows and dit_windows > 0:
        sample["dit_windows"] = int(dit_windows)
    records.append(sample)
    records = records[-SPEED_KEEP:]
    temp = SPEED_PATH.with_name(SPEED_PATH.name + ".tmp")
    try:
        temp.write_text(json.dumps(records, indent=2), encoding="utf-8")
        temp.replace(SPEED_PATH)
    except Exception:
        try:
            if temp.exists():
                temp.unlink()
        except OSError:
            pass
    base = float(requested) if requested and requested > 0 else float(seconds)
    return guess_total_seconds(base, steps, backend)


def default_priority_key() -> str:
    return DEFAULT_PRIORITY


# ---------------------------------------------------------------------------
# Batch files.  A batch file is a plain .TXT file with ">>" command lines.
# ---------------------------------------------------------------------------


class BatchError(ValueError):
    """The batch file has a command or value that the app cannot use."""


def _batch_int(arg: str, line_no: int, command: str) -> int:
    """Read the whole-number argument of a batch command."""
    text = arg.strip()
    if not re.fullmatch(r"[+-]?\d+", text):
        raise BatchError(
            f"Line {line_no}: '>>{command}' needs a whole number, for example '>>{command} 20'. "
            f"Found: '{text}'."
        )
    return int(text)


def _batch_float(arg: str, line_no: int, command: str, low: float, high: float) -> float:
    """Read a decimal-number argument of a batch command and keep it in range."""
    text = arg.strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", text):
        raise BatchError(
            f"Line {line_no}: '>>{command}' needs a number from {low:.1f} to {high:.1f}, "
            f"for example '>>{command} 2.0'. Found: '{text}'."
        )
    return max(low, min(high, float(text)))


def _strip_command_comment(line: str) -> str:
    """Remove a // comment from a >> command line.

    Text after // is a comment when it comes after a space, or right after
    ">>".  So ">>length 90 // up to 5 minutes" is the same command as
    ">>length 90", and ">> // a note" is the same as a line that is only
    ">>".  Lines inside a >>style or >>lyrics text block do not start with
    ">>", so // in them is normal text.
    """
    at = line.find("//")
    if at < 0:
        return line
    before = line[:at]
    if before.strip() == ">>" or (before and before[-1].isspace()):
        return before.rstrip()
    return line


def _collect_batch_block(lines: list[str], index: int) -> tuple[str, int]:
    """Read the text lines below a >>style or >>lyrics command.

    The block stops at the next line that starts with ">>".  A line that is
    only ">>" also stops it.  Blank lines at the start and end are removed.
    Returns the text and the index of the next line.
    """
    block: list[str] = []
    total = len(lines)
    while index < total and not lines[index].strip().startswith(">>"):
        block.append(lines[index].rstrip())
        index += 1
    while block and not block[0].strip():
        block.pop(0)
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(block), index


def parse_batch_text(text: str) -> list[tuple]:
    """Turn batch file text into a list of steps: (command, value, line number).

    A line that starts with ">>" is a command.  Command lines never go into a
    text box.  Text after "//" at the end of a command line is a comment and
    is ignored.  ">>threads default" uses all detected CPU threads.
    A ">>style" line with no text after it takes the lines below
    it for the Style box; ">>style text" uses only that one line.  Text below
    ">>lyrics" goes into the Lyrics box.  Both text blocks end at the next
    line that starts with ">>".  A line that is only ">>" ends a block and is
    otherwise ignored.  Other lines are ignored.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    steps: list[tuple] = []
    index = 0
    total = len(lines)
    while index < total:
        line_no = index + 1
        stripped = lines[index].strip()
        index += 1
        if not stripped.startswith(">>"):
            continue
        stripped = _strip_command_comment(stripped)
        body = stripped[2:].strip()
        if not body:
            # A line that is only ">>" marks the end of a text block.
            # It is never a command, and extra ones are ignored.
            continue
        parts = body.split(None, 1)
        command = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if command == "name":
            steps.append(("name", arg, line_no))
        elif command == "style":
            if arg:
                # Text on the same line: use this one line only.
                steps.append(("style", arg, line_no))
            else:
                # No text on the same line: the lines below are the Style text.
                block_text, index = _collect_batch_block(lines, index)
                steps.append(("style", block_text, line_no))
        elif command == "lyrics":
            if arg:
                raise BatchError(
                    f"Line {line_no}: '>>lyrics' takes no text on the same line. "
                    "Put the lyrics on the lines below it."
                )
            block_text, index = _collect_batch_block(lines, index)
            steps.append(("lyrics", block_text, line_no))
        elif command == "length":
            value = _batch_int(arg, line_no, "length")
            steps.append(("length", max(MIN_DURATION, min(MAX_DURATION, value)), line_no))
        elif command == "seed":
            if arg.lower() == "random":
                steps.append(("random_seed", None, line_no))
            else:
                value = _batch_int(arg, line_no, "seed")
                steps.append(("seed", max(0, min(MAX_SEED, value)), line_no))
        elif command == "steps":
            value = _batch_int(arg, line_no, "steps")
            steps.append(("steps", max(STEPS_MIN, min(STEPS_MAX, value)), line_no))
        elif command == "threads":
            if arg.lower() == "default":
                # "default" means all CPU threads that the computer reports.
                value = default_threads()
            else:
                value = _batch_int(arg, line_no, "threads")
            steps.append(("threads", max(1, min(MAX_THREADS, value)), line_no))
        elif command == "strength":
            value = _batch_float(arg, line_no, "strength", STYLE_STRENGTH_MIN, STYLE_STRENGTH_MAX)
            steps.append(("strength", value, line_no))
        elif command == "generate":
            if arg:
                raise BatchError(f"Line {line_no}: '>>generate' takes nothing after it.")
            steps.append(("generate", None, line_no))
        elif command == "quit":
            if arg:
                raise BatchError(f"Line {line_no}: '>>quit' takes nothing after it.")
            steps.append(("quit", None, line_no))
            break  # The rest of the file is ignored.
        else:
            raise BatchError(
                f"Line {line_no}: unknown command '>>{command}'. "
                "See README.txt for the list of batch commands."
            )
    return steps


def read_batch_file(path: Path) -> list[tuple]:
    """Read a batch .TXT file (UTF-8, UTF-16, or Windows ANSI text)."""
    data = Path(path).read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", errors="replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
    return parse_batch_text(text)


def read_batch_files(paths: list[Path]) -> list[tuple]:
    """Read one or more batch .TXT files as one combined list of commands.

    The files are read in the order given (the order they were chosen in the
    file window).  Each step is (command, value, line number, file name).
    A >>quit command stops the batch, so later files are not read.
    """
    steps: list[tuple] = []
    songs = 0
    for path in paths:
        path = Path(path)
        try:
            file_steps = read_batch_file(path)
        except BatchError as exc:
            raise BatchError(f"{path.name}: {exc}") from None
        for command, value, line_no in file_steps:
            if command == "generate":
                songs += 1
                if songs > MAX_BATCH_SONGS:
                    raise BatchError(
                        f"{path.name}: Line {line_no}: this batch has more than {MAX_BATCH_SONGS} songs. "
                        f"One batch can make up to {MAX_BATCH_SONGS} songs. "
                        "Split the commands into smaller batches and try again."
                    )
            steps.append((command, value, line_no, path.name))
        if file_steps and file_steps[-1][0] == "quit":
            break
    return steps


def build_batch_plan(steps: list[tuple], base: dict) -> list[dict]:
    """Work out every song a batch will make, in order, before it starts.

    base holds the boxes' values at the moment the batch starts.  The plan
    copies the values that each >>generate command will use, so songs with
    a different Length, Steps, or text each get their own time estimate and
    progress count (song 1 of 6, and so on).
    """
    state = dict(base)
    plan: list[dict] = []
    for step_index, step in enumerate(steps):
        command, value, line_no, source = step
        if command == "name":
            state["song_name"] = value
        elif command == "style":
            state["style"] = value
        elif command == "lyrics":
            state["lyrics"] = value
        elif command == "length":
            state["duration"] = int(value)
        elif command == "seed":
            state["seed"] = int(value)
            state["randomize_seed"] = False
        elif command == "random_seed":
            state["randomize_seed"] = True
        elif command == "steps":
            state["steps"] = int(value)
        elif command == "threads":
            state["threads"] = int(value)
        elif command == "strength":
            state["style_strength"] = float(value)
        elif command == "generate":
            plan.append(
                {
                    "number": len(plan) + 1,
                    "step_index": step_index,
                    "song_name": state.get("song_name", ""),
                    "style": state.get("style", ""),
                    "lyrics": state.get("lyrics", ""),
                    "duration": int(state.get("duration", 0)),
                    "seed": int(state.get("seed", 0)),
                    "steps": int(state.get("steps", 0)),
                    "threads": int(state.get("threads", 0)),
                    "style_strength": style_strength_value(state.get("style_strength")),
                    "randomize_seed": bool(state.get("randomize_seed", False)),
                    "where": f"{source} line {line_no}" if source else f"line {line_no}",
                }
            )
        elif command == "quit":
            break
    return plan


def expand_batch_plan(plan: list[dict], takes: int) -> list[dict]:
    """Repeat a batch plan for several takes, one full pass at a time.

    Every song in the plan runs once in take 1, then all songs run again in
    take 2, and so on.  Each entry gets its own number in the full run.
    """
    takes = max(1, int(takes))
    expanded: list[dict] = []
    for take in range(1, takes + 1):
        for item in plan:
            entry = dict(item)
            entry["number"] = len(expanded) + 1
            entry["take"] = take
            entry["takes"] = takes
            if takes > 1:
                entry["randomize_seed"] = True
            expanded.append(entry)
    return expanded


def example_title(path: Path) -> str:
    """The song title of an example file, from its >>name command.

    If the file has no >>name command, or cannot be read, use the file name.
    """
    try:
        steps = read_batch_file(path)
    except Exception:
        return path.stem
    for command, value, _line_no in steps:
        if command == "name" and str(value).strip():
            return str(value).strip()
    return path.stem


def example_preview(path: Path) -> dict:
    """Read an example file and gather what the Load example window shows.

    Returns a dict with "name", "length", "style", and "instrumental".
    Name is "" when the file has no >>name command or cannot be read.
    Length is None when the file does not set >>length.
    A song is an instrumental when it has no lyrics, or when the lyrics
    are only the [instrumental] tag (the same rule the app uses to make a
    song).
    """
    preview = {"name": "", "length": None, "style": "", "instrumental": False}
    try:
        steps = read_batch_file(path)
    except Exception:
        return preview
    lyrics_text = ""
    for command, value, _line_no in steps:
        if command == "name":
            preview["name"] = str(value).strip()
        elif command == "length":
            preview["length"] = int(value)
        elif command == "style":
            preview["style"] = str(value).strip()
        elif command == "lyrics":
            lyrics_text = str(value)
        elif command == "quit":
            break
    tidied = tidy_lyrics(lyrics_text).strip()
    preview["instrumental"] = (not tidied) or tidied.lower() in ("[instrumental]", "instrumental")
    return preview


def example_preview_text(path: Path) -> str:
    """The preview text for one example song.

    A value the file does not set is left blank, except the song name:
    a missing or unreadable name shows "(Missing / Error)".
    """
    preview = example_preview(path)
    name = preview["name"] or "(Missing / Error)"
    length = "" if preview["length"] is None else f"{preview['length']} seconds"
    lines = [
        "Song title: " + name,
        "Maximum song length: " + length,
        "Style: " + preview["style"],
    ]
    if preview["instrumental"]:
        lines.append("(Instrumental)")
    return "\n".join(lines)


class ExampleDialog(QDialog):
    """A small window that lists the example batch files in examples."""

    def __init__(self, parent, examples: list[Path]):
        super().__init__(parent)
        self.setWindowTitle("Load example")
        self.setModal(True)
        self.setMinimumSize(620, 480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(8)

        prompt = QLabel("Please pick an example song")
        prompt.setObjectName("examplePrompt")
        layout.addWidget(prompt)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("exampleList")
        self.list_widget.setToolTip(
            "Click an example song, or move with the arrow keys. "
            "The song title, maximum song length, and style show below the list."
        )
        for path in examples:
            item = QListWidgetItem(path.stem)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.list_widget.addItem(item)
        layout.addWidget(self.list_widget, 1)

        self.preview_label = QLabel("Song title: (pick an example song)")
        self.preview_label.setObjectName("exampleTitle")
        self.preview_label.setWordWrap(True)
        self.preview_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.preview_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        self.okay_btn = QPushButton("Okay")
        self.okay_btn.setObjectName("okay")
        self.okay_btn.setDefault(True)
        self.okay_btn.setEnabled(False)
        self.okay_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(self.okay_btn)
        buttons.addWidget(self.cancel_btn)
        layout.addLayout(buttons)

        self.list_widget.currentItemChanged.connect(self._on_current_changed)
        self.list_widget.itemDoubleClicked.connect(self._on_double_clicked)

        self.setStyleSheet(
            """
            QDialog { background: #f6f3ec; }
            QLabel { color: #24292f; }
            QLabel#examplePrompt { font-size: 12pt; font-weight: 600; }
            QLabel#exampleTitle { color: #3d4450; }
            QListWidget {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                border-radius: 8px;
                padding: 4px;
                font-size: 11pt;
                selection-background-color: #f0a24b;
                selection-color: #1f2328;
            }
            QListWidget:focus { border: 2px solid #c2410c; }
            QPushButton {
                background: #ffffff;
                border: 1px solid #c9ced6;
                border-radius: 7px;
                padding: 6px 16px;
                color: #24292f;
                min-width: 80px;
            }
            QPushButton:hover { background: #fff5eb; border-color: #c2410c; }
            QPushButton:pressed { background: #ffe8d5; }
            QPushButton#okay {
                background: #c2410c;
                color: #ffffff;
                border: none;
                font-weight: 600;
            }
            QPushButton#okay:hover { background: #9a3412; }
            QPushButton#okay:disabled { background: #d5d0ca; color: #7c756e; }
            """
        )

    def _on_current_changed(self, current, _previous) -> None:
        if current is None:
            self.preview_label.setText("Song title: (pick an example song)")
            self.okay_btn.setEnabled(False)
            return
        self.okay_btn.setEnabled(True)
        path = Path(current.data(Qt.ItemDataRole.UserRole))
        self.preview_label.setText(example_preview_text(path))

    def _on_double_clicked(self, item) -> None:
        if item is not None:
            self.accept()

    def selected_path(self) -> Path | None:
        item = self.list_widget.currentItem()
        if item is None:
            return None
        return Path(item.data(Qt.ItemDataRole.UserRole))


def friendly_error(exc: BaseException) -> str:
    """Turn an exception into a message that a non-programmer can act on."""
    message = str(exc).strip()
    low = message.lower()
    if isinstance(exc, SetupNeededError):
        return message
    if isinstance(exc, ImportError):
        return (
            "A part of the program is missing.\n\n"
            "Close this window and run SETUP.bat again. Then start the app again."
        )
    if message.startswith("There is not enough RAM to make this song"):
        # The engine already writes a clear message for this case.
        return message
    if any(
        word in low
        for word in ("out of memory", "defaultcpuallocator", "not enough memory", "not enough ram", "cannot allocate")
    ):
        return (
            "There is not enough RAM to make this song.\n\n"
            "Close other programs. Try Length 120 seconds or less. "
            "Do not open two copies of the app. See README.txt for 16 GB tips."
        )
    if isinstance(exc, ValueError):
        return message
    short = message[:900] if message else exc.__class__.__name__
    return (
        "The program hit an error:\n\n"
        f"{short}\n\n"
        "The full details are in music3.log in the app folder."
    )


# ---------------------------------------------------------------------------
# Background worker: one daemon thread owns the model, so the window never
# freezes and closing the window always exits the program.
# ---------------------------------------------------------------------------


class Bridge(QObject):
    model_ready = Signal(str)
    model_failed = Signal(str)
    status = Signal(str)
    progress = Signal(object)         # progress snapshot dictionary
    song_done = Signal(object)        # result dictionary
    song_failed = Signal(str)


class SongWorker:
    def __init__(self):
        self.engine = Engine()
        self.bridge = Bridge()
        self._jobs: queue.Queue = queue.Queue()
        self._stop_lock = threading.Lock()
        self._stop_event: threading.Event | None = None
        self._thread = threading.Thread(target=self._run, name="mm3-worker", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def submit(self, job: dict) -> None:
        # Each song gets its own stop flag.  It is stored before the job is
        # queued, so a Stop click can never be lost, even on a very fast click.
        stop_event = threading.Event()
        with self._stop_lock:
            self._stop_event = stop_event
        self._jobs.put((job, stop_event))

    def request_stop(self) -> None:
        with self._stop_lock:
            stop_event = self._stop_event
        if stop_event is not None:
            stop_event.set()

    def shutdown(self) -> None:
        self.request_stop()
        with self._stop_lock:
            self._stop_event = None
        self._jobs.put(None)

    def _run(self) -> None:
        try:
            message = self.engine.load(self.bridge.status.emit)
        except Exception as exc:
            log_line("MODEL LOAD FAILED\n" + traceback.format_exc())
            self.bridge.model_failed.emit(friendly_error(exc))
            return

        log_line("MODEL READY: " + message)
        self.bridge.model_ready.emit(message)

        while True:
            item = self._jobs.get()
            if item is None:
                return
            job, stop_event = item
            started = time.time()
            try:
                log_line(
                    "GENERATE START seed={seed} duration={duration} steps={steps} threads={threads} "
                    "priority={priority} style_strength={style_strength:.2f} song_name={song_name!r} "
                    "style_chars={style_len} lyrics_chars={lyrics_len}".format(
                        seed=job.get("seed"),
                        duration=job.get("duration"),
                        steps=job.get("steps"),
                        threads=job.get("threads"),
                        priority=job.get("thread_priority"),
                        style_strength=style_strength_value(job.get("style_strength")),
                        song_name=job.get("song_name", ""),
                        style_len=len(job.get("style", "")),
                        lyrics_len=len(job.get("lyrics", "")),
                    )
                )
                result = self.engine.generate(
                    job,
                    stop_event,
                    on_status=self.bridge.status.emit,
                    on_progress=self.bridge.progress.emit,
                    on_log=log_line,
                )
                log_line(
                    "GENERATE END cancelled={cancelled} seconds={seconds:.1f} elapsed={elapsed:.1f} path={path}".format(
                        **result
                    )
                )
                self.bridge.song_done.emit(result)
            except Exception as exc:
                log_line("GENERATE FAILED after %.1f s\n%s" % (time.time() - started, traceback.format_exc()))
                self.bridge.song_failed.emit(friendly_error(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Song AI Generator - Local MiniMax Music 3 Song Maker")
        # The window starts maximized.  This is the size it goes back to when
        # the user restores it: almost, but not quite, a 1920 x 1080 screen.
        width, height = 1800, 1000
        try:
            screen = QApplication.primaryScreen()
            if screen is not None:
                avail = screen.availableGeometry()
                width = max(1500, min(width, int(avail.width()) - 100))
                height = max(700, min(height, int(avail.height()) - 40))
        except Exception:
            pass
        self.resize(width, height)
        self.setMinimumSize(1500, 700)

        self._ready = False
        self._busy = False
        self._seeking = False
        self._hidden_warnings: set[str] = set()
        self._started_at = 0.0
        self._eta_total: float | None = None
        self._progress_state: dict | None = None
        self._job_steps = 30
        self._job_duration = 30
        self._job_backend = "cpu"
        self._job_ar_share = 0.5
        self._batch_eta_all: float | None = None
        self.current_song: str | None = None
        self._batch: dict | None = None
        self._single_multi: dict | None = None
        self._batch_folder = ""
        self._run_on = "CPU"

        self._build_ui()
        # Keep the whole options row visible.  The Multiple takes option makes
        # the row a little wider than the window's old 1500 pixel minimum.
        self.setMinimumWidth(max(1500, self.minimumSizeHint().width()))
        self._build_player()
        self._load_settings()

        # Updates the waiting message once per second while a song is made.
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._tick_elapsed)

        self.worker = SongWorker()
        self.worker.bridge.model_ready.connect(self._on_model_ready)
        self.worker.bridge.model_failed.connect(self._on_model_failed)
        self.worker.bridge.status.connect(self._on_status)
        self.worker.bridge.progress.connect(self._on_progress)
        self.worker.bridge.song_done.connect(self._on_song_done)
        self.worker.bridge.song_failed.connect(self._on_song_failed)

        self._set_busy(False)
        self._set_player_enabled(False)
        log_line("App started. Python %s on %s." % (sys.version.split()[0], sys.platform))
        if not HAS_MEDIA:
            log_line("Qt Multimedia is not available; the Play button will open the system player.")

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 16)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("Song AI Generator")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        self.readme_btn = QPushButton("Open README")
        self.readme_btn.setToolTip("Open README.txt for the full instructions.")
        self.readme_btn.clicked.connect(self._open_readme)
        header.addWidget(self.readme_btn)
        layout.addLayout(header)
        report = PYTHON_REPORT if PYTHON_REPORT is not None else python_check.build_report()
        subtitle_text = (
            "Local song maker for MiniMax Music 3.  "
            "Make songs on your CPU, or on an NVIDIA GPU with 8 GB.  "
            "Works offline after setup.  "
            + python_check.subtitle_sentence(report)
        )
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_label = QLabel("<b>Song Name</b>")
        name_label.setObjectName("section")
        self.song_name_edit = QLineEdit()
        self.song_name_edit.setPlaceholderText("Example: A Day at the Beach")
        self.song_name_edit.setMaxLength(120)
        self.song_name_edit.setToolTip(
            "The name used in the WAV file name, for example "
            "'A Day at the Beach (seed 12345).wav'. "
            "Characters that cannot go in a file name are removed."
        )
        name_row.addWidget(name_label)
        name_row.addWidget(self.song_name_edit, 1)
        layout.addLayout(name_row)

        style_label = QLabel(
            "<b>Style</b>"
            "&nbsp;&nbsp;<span style='color:#57606a;font-weight:400'>"
            "Describe the genre, mood, singer, and instruments in one box.</span>"
        )
        style_label.setObjectName("section")
        layout.addWidget(style_label)

        self.style_edit = QPlainTextEdit()
        self.style_edit.setPlaceholderText(
            "Example: Slow acoustic folk song, warm male vocal, fingerpicked guitar, soft piano, 90 BPM."
        )
        self.style_edit.setFixedHeight(92)
        self.style_edit.setTabChangesFocus(True)
        layout.addWidget(self.style_edit)

        lyrics_label = QLabel(
            "<b>Lyrics</b>"
            "&nbsp;&nbsp;<span style='color:#57606a;font-weight:400'>"
            "Paste from Notepad. Put tags like [verse] and [chorus] on their own line. "
            "Leave this box empty for an instrumental song.</span>"
        )
        lyrics_label.setObjectName("section")
        layout.addWidget(lyrics_label)

        self.lyrics_edit = QPlainTextEdit()
        self.lyrics_edit.setPlaceholderText(
            "Leave this box empty to make an instrumental song.\n\n"
            "Or paste lyrics, with tags like [verse] and [chorus] on their own lines."
        )
        self.lyrics_edit.setMinimumHeight(160)
        self.lyrics_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.lyrics_edit.setTabChangesFocus(True)
        layout.addWidget(self.lyrics_edit, 1)

        # Row with the text buttons.
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        self.example_btn = QPushButton("Load example")
        self.example_btn.setToolTip(
            "Open the examples window. Pick an example song, then click Okay to put "
            "its commands into the boxes and options."
        )
        self.example_btn.clicked.connect(self._load_example)
        self.clear_btn = QPushButton("Clear song")
        self.clear_btn.setToolTip("Empty the Song Name, Style, and Lyrics boxes.")
        self.clear_btn.clicked.connect(self._clear_text)
        self.clear_log_btn = QPushButton("Clear log")
        self.clear_log_btn.setToolTip("Empty music3.log. New messages are added again as the app runs.")
        self.clear_log_btn.clicked.connect(self._clear_log)
        self.defaults_btn = QPushButton("Factory defaults")
        self.defaults_btn.setToolTip(
            "Reset every box and saved setting to its first-run default. "
            "This deletes music3_settings.json. Songs in the songs folder are not deleted."
        )
        self.defaults_btn.clicked.connect(self._reset_defaults)
        button_row.addWidget(self.example_btn)
        button_row.addWidget(self.clear_btn)
        button_row.addWidget(self.clear_log_btn)
        button_row.addWidget(self.defaults_btn)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        # One row holds every song option.  Each option has a thin black box
        # around it so the labels and controls stay easy to tell apart.
        options = QHBoxLayout()
        options.setSpacing(6)

        def add_option(widgets):
            box = QWidget()
            box.setObjectName("optionBox")
            box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            row = QHBoxLayout(box)
            row.setContentsMargins(6, 2, 6, 2)
            row.setSpacing(6)
            for widget in widgets:
                row.addWidget(widget)
            options.addWidget(box)
            return box

        duration_label = QLabel("Length")
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(MIN_DURATION, MAX_DURATION)
        self.duration_spin.setSingleStep(5)
        self.duration_spin.setValue(15)
        self.duration_spin.setSuffix(" s")
        self.duration_spin.setToolTip(
            f"Maximum song length. The model can finish earlier. "
            f"Choose {MIN_DURATION} to {MAX_DURATION} s (5 minutes). "
            "A short length like 5 or 15 seconds is good for a quick test. "
            "Longer songs use much more RAM and time."
        )
        add_option([duration_label, self.duration_spin])

        seed_label = QLabel("Seed")
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, MAX_SEED)
        self.seed_spin.setValue(42)
        self.seed_spin.setMinimumWidth(110)
        self.seed_spin.setToolTip(
            "The seed picks the random starting point. The same seed and text give a similar song."
        )
        add_option([seed_label, self.seed_spin])

        self.randomize_check = QCheckBox("New seed each time")
        self.randomize_check.setChecked(True)
        self.randomize_check.setToolTip(
            "Tick this box to use a new random seed for each song. "
            "Untick it to use the Seed box. Multiple takes works only when this box is ticked."
        )
        add_option([self.randomize_check])

        self.multi_check = QCheckBox("Multiple takes")
        self.multi_check.setChecked(False)
        self.multi_check.setToolTip(
            "Tick this box to make the same song several times when you click Generate song. "
            "Each song uses the same text and options, with a different random seed. "
            "This box works only when 'New seed each time' is ticked and enabled."
        )
        self.multi_spin = QSpinBox()
        self.multi_spin.setRange(MULTI_TAKE_MIN, MULTI_TAKE_MAX)
        self.multi_spin.setValue(MULTI_TAKE_DEFAULT)
        self.multi_spin.setMinimumWidth(46)
        self.multi_spin.setAccessibleName("Number of takes")
        self.multi_spin.setToolTip(
            "How many songs to make in one run: 2 to 10. Each song gets a new random seed. "
            "In a batch, the app goes through all songs again for each take and uses a random "
            "seed even if a file gives a seed."
        )
        self.multi_box = add_option([self.multi_check, self.multi_spin])
        self.multi_check.toggled.connect(self._sync_multi_options)
        self.randomize_check.toggled.connect(self._sync_multi_options)

        steps_label = QLabel("Steps")
        self.steps_spin = QSpinBox()
        self.steps_spin.setRange(STEPS_MIN, STEPS_MAX)
        self.steps_spin.setValue(30)
        self.steps_spin.setToolTip(
            "Quality steps for each audio window. More steps take longer. 30 is the normal value."
        )
        add_option([steps_label, self.steps_spin])

        detected = cpu_count()
        threads_label = QLabel("Threads")
        self.threads_spin = QSpinBox()
        self.threads_spin.setRange(1, MAX_THREADS)
        self.threads_spin.setValue(default_threads())
        self.threads_spin.setToolTip(
            f"CPU threads for the CPU engine. Choose 1 to {MAX_THREADS}. "
            f"This computer reports {detected} CPU threads. "
            "All detected threads (the default) is fastest. Use fewer if the computer feels slow. "
            "In GPU mode the GPU does the heavy math, and the GPU engine picks its own CPU helper threads."
        )
        self.threads_found_label = QLabel(f"of {detected} detected")
        self.threads_found_label.setToolTip(
            f"This computer reports {detected} CPU threads. The Threads box allows 1 to {MAX_THREADS}. "
            "The Threads box sets the CPU engine. The GPU engine sets its own CPU helper threads."
        )
        add_option([threads_label, self.threads_spin, self.threads_found_label])

        self.gpu_check = QCheckBox("Use GPU (CUDA, 8 GB)")
        self.gpu_check.setChecked(False)
        self.gpu_check.toggled.connect(self._on_gpu_toggled)
        self.gpu_check.setToolTip(
            "Tick this box to make songs on an NVIDIA GPU with CUDA. The GPU files are made for "
            "8 GB video cards. Run SETUP_CUDA.bat once to download them. "
            "Leave the box unticked to use the CPU. "
            "If the GPU files are missing, the app uses the CPU files instead. "
            "If the CPU files are missing, the app still uses the GPU files. "
            "The choice applies to the next song and is saved in music3_settings.json."
        )
        add_option([self.gpu_check])

        strength_label = QLabel("Style strength")
        self.strength_spin = QDoubleSpinBox()
        self.strength_spin.setRange(STYLE_STRENGTH_MIN, STYLE_STRENGTH_MAX)
        self.strength_spin.setSingleStep(0.05)
        self.strength_spin.setDecimals(2)
        self.strength_spin.setValue(STYLE_STRENGTH_DEFAULT)
        self.strength_spin.setMinimumWidth(72)
        self.strength_spin.setToolTip(
            "How closely the song follows the Style box and the first part of the song plan. "
            "1.50 is the model default. 2.00 is the app default and follows the style more closely. "
            "Values above 2.50 can sound harsh or out of tune. "
            "The choice applies to the next song and is saved in music3_settings.json."
        )
        add_option([strength_label, self.strength_spin])

        priority_label = QLabel("CPU thread priority")
        self.priority_combo = QComboBox()
        for key, text in PRIORITY_LABELS.items():
            self.priority_combo.addItem(text, key)
        self.priority_combo.setToolTip(
            "Priority for the CPU engine process. Normal is the default. "
            "Below normal or Idle keeps the computer responsive while a song runs. "
            "Above normal or High gives the song more CPU time. "
            "Realtime needs administrator rights and can make the computer slow to respond. "
            "The choice applies to the next song and is saved in music3_settings.json."
        )
        self._set_priority(default_priority_key())
        add_option([priority_label, self.priority_combo])
        options.addStretch(1)
        layout.addLayout(options)

        # Main action row.
        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.generate_btn = QPushButton("Generate song")
        self.generate_btn.setObjectName("generate")
        self.generate_btn.setMinimumHeight(42)
        self.generate_btn.clicked.connect(self._start_generation)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setMinimumHeight(42)
        self.stop_btn.clicked.connect(self._stop_generation)
        self.folder_btn = QPushButton("Open songs folder")
        self.folder_btn.clicked.connect(self._open_songs_folder)
        self.log_btn = QPushButton("Open log")
        self.log_btn.clicked.connect(self._open_log)
        self.batch_btn = QPushButton("Generate Batch from .TXT file")
        self.batch_btn.setObjectName("batch")
        self.batch_btn.setMinimumHeight(42)
        self.batch_btn.setToolTip(
            "Choose one or more .TXT files with >> commands. The app reads the files in the order "
            "you chose them, joins all commands into one list, and makes one song for each "
            ">>generate command. See README.txt for the command list."
        )
        self.batch_btn.clicked.connect(self._start_batch)
        actions.addWidget(self.generate_btn)
        actions.addWidget(self.stop_btn)
        actions.addWidget(self.batch_btn)
        actions.addStretch(1)
        actions.addWidget(self.folder_btn)
        actions.addWidget(self.log_btn)
        layout.addLayout(actions)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(14)
        self.progress.setToolTip(
            "While a song runs, the bar uses the engine's own progress lines (frames, then "
            "synthesis windows) when the engine prints them. Before the first line arrives, "
            "or if the engine prints none, the bar shows a rough estimate based on earlier "
            "finished songs."
        )
        layout.addWidget(self.progress)

        self.status_label = QLabel("Starting...")
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(22)
        layout.addWidget(self.status_label)

        player_row = QHBoxLayout()
        player_row.setSpacing(8)
        self.play_btn = QPushButton("Play")
        self.play_btn.setObjectName("play")
        self.play_btn.setFixedWidth(86)
        self.play_btn.clicked.connect(self._play_pause)
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.sliderPressed.connect(self._slider_pressed)
        self.position_slider.sliderReleased.connect(self._slider_released)
        self.time_label = QLabel("0:00 / 0:00")
        self.time_label.setMinimumWidth(86)
        self.open_player_btn = QPushButton("Open in player")
        self.open_player_btn.setToolTip("Open the saved WAV file in your normal music player.")
        self.open_player_btn.clicked.connect(self._open_in_player)
        player_row.addWidget(self.play_btn)
        player_row.addWidget(self.position_slider, 1)
        player_row.addWidget(self.time_label)
        player_row.addWidget(self.open_player_btn)
        layout.addLayout(player_row)

        self.setStyleSheet(
            """
            QWidget#root { background: #f6f3ec; color: #24292f; }
            QLabel { color: #24292f; }
            QLabel#title { font-size: 25px; font-weight: 700; color: #8a2c0d; }
            QLabel#subtitle { color: #57606a; margin-bottom: 4px; }
            QLabel#section { font-size: 11pt; margin-top: 2px; }
            QLabel#status { color: #3d4450; }
            QWidget#optionBox {
                border: 1px solid #000000;
                border-radius: 4px;
                background: transparent;
            }
            QWidget#optionBox:disabled { border-color: #c9ced6; }
            QPlainTextEdit {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                border-radius: 8px;
                padding: 7px;
                font-size: 11pt;
                selection-background-color: #f0a24b;
                selection-color: #1f2328;
            }
            QPlainTextEdit:focus { border: 2px solid #c2410c; }
            QLineEdit {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                border-radius: 7px;
                padding: 6px 8px;
                font-size: 11pt;
                selection-background-color: #f0a24b;
                selection-color: #1f2328;
            }
            QLineEdit:focus { border: 2px solid #c2410c; }
            QPushButton {
                background: #ffffff;
                border: 1px solid #c9ced6;
                border-radius: 7px;
                padding: 6px 12px;
                color: #24292f;
            }
            QPushButton:hover { background: #fff5eb; border-color: #c2410c; }
            QPushButton:pressed { background: #ffe8d5; }
            QPushButton:disabled { color: #9aa2ac; background: #eceef1; border-color: #d8dce1; }
            QPushButton#generate {
                background: #c2410c;
                color: #ffffff;
                border: none;
                font-size: 12pt;
                font-weight: 700;
                padding: 8px 26px;
            }
            QPushButton#generate:hover { background: #9a3412; }
            QPushButton#generate:disabled { background: #d5d0ca; color: #7c756e; }
            QPushButton#stop { color: #b42318; font-weight: 600; padding-left: 18px; padding-right: 18px; }
            QPushButton#play { font-weight: 600; }
            QProgressBar {
                background: #ffffff;
                border: 1px solid #c9ced6;
                border-radius: 7px;
            }
            QProgressBar::chunk { background: #d97706; border-radius: 6px; }
            QSlider::groove:horizontal { height: 5px; background: #d7dbe0; border-radius: 2px; }
            QSlider::sub-page:horizontal { background: #d97706; border-radius: 2px; }
            QSlider::handle:horizontal {
                width: 14px;
                margin: -5px 0;
                border-radius: 7px;
                background: #9a3412;
            }
            QSpinBox, QDoubleSpinBox {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                border-radius: 6px;
                padding: 4px 6px;
                min-height: 22px;
                selection-background-color: #f0a24b;
                selection-color: #1f2328;
            }
            QSpinBox:disabled, QDoubleSpinBox:disabled {
                background: #eceef1;
                color: #9aa2ac;
                border-color: #d8dce1;
            }
            QComboBox {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                border-radius: 6px;
                padding: 4px 8px;
                min-height: 22px;
                min-width: 190px;
            }
            QComboBox:focus { border: 2px solid #c2410c; }
            QComboBox QAbstractItemView {
                background: #ffffff;
                color: #24292f;
                selection-background-color: #f0a24b;
                selection-color: #1f2328;
            }
            QCheckBox { color: #24292f; spacing: 6px; }
            QCheckBox:disabled { color: #9aa2ac; }
            QLabel { color: #24292f; }
            QToolTip {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #c9ced6;
                padding: 4px;
            }
            """
        )

    def _sync_multi_options(self, *_args) -> None:
        """Enable Multiple takes only when New seed each time is usable."""
        allowed = bool(self.randomize_check.isEnabled() and self.randomize_check.isChecked())
        self.multi_box.setEnabled(allowed)
        self.multi_spin.setEnabled(allowed and self.multi_check.isChecked())

    def _multi_option_active(self) -> bool:
        """Return True when Multiple takes is enabled and ticked now."""
        return bool(
            self.randomize_check.isEnabled()
            and self.randomize_check.isChecked()
            and self.multi_check.isEnabled()
            and self.multi_check.isChecked()
        )

    # ------------------------------------------------------------- settings

    def _load_settings(self) -> None:
        """Reload the last text and values. Ignore a missing or broken file."""
        try:
            if not SETTINGS_PATH.is_file():
                return
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return
        except Exception as exc:
            log_line("Could not read %s: %s" % (SETTINGS_PATH.name, exc))
            return

        def text_value(key: str) -> str | None:
            value = data.get(key)
            return value if isinstance(value, str) else None

        def int_value(key: str) -> int | None:
            value = data.get(key)
            if isinstance(value, bool) or not isinstance(value, int):
                return None
            return value

        def float_value(key: str) -> float | None:
            value = data.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            return float(value)

        song_name = text_value("song_name")
        if song_name is not None:
            self.song_name_edit.setText(song_name)
        style = text_value("style")
        if style is not None:
            self.style_edit.setPlainText(style)
        lyrics = text_value("lyrics")
        if lyrics is not None:
            self.lyrics_edit.setPlainText(lyrics)
        # setValue keeps each value inside its normal range.
        duration = int_value("duration")
        if duration is not None:
            self.duration_spin.setValue(duration)
        seed = int_value("seed")
        if seed is not None:
            self.seed_spin.setValue(seed)
        steps = int_value("steps")
        if steps is not None:
            self.steps_spin.setValue(steps)
        randomize = data.get("randomize_seed")
        if isinstance(randomize, bool):
            self.randomize_check.setChecked(randomize)
        multi_take = data.get("multiple_takes")
        if isinstance(multi_take, bool):
            self.multi_check.setChecked(multi_take)
        multi_count = int_value("multiple_take_count")
        if multi_count is not None:
            self.multi_spin.setValue(multi_count)
        self._sync_multi_options()
        threads = int_value("threads")
        if threads is not None and threads > 0:
            # setValue keeps a saved value inside the 1 to 256 range.
            self.threads_spin.setValue(threads)
        priority = text_value("thread_priority")
        if priority is not None:
            self._set_priority(priority)
        strength = float_value("style_strength")
        if strength is not None:
            self.strength_spin.setValue(style_strength_value(strength))
        folder = text_value("batch_folder")
        if folder is not None:
            self._batch_folder = folder
        use_gpu = data.get("use_gpu")
        if isinstance(use_gpu, bool):
            self.gpu_check.setChecked(use_gpu)
        hidden = data.get("hidden_warnings")
        if isinstance(hidden, list):
            self._hidden_warnings = {item for item in hidden if isinstance(item, str)}

    def _save_settings(self) -> None:
        """Save the current text and values for the next run."""
        data = {
            "song_name": self.song_name_edit.text(),
            "style": self.style_edit.toPlainText(),
            "lyrics": self.lyrics_edit.toPlainText(),
            "duration": int(self.duration_spin.value()),
            "seed": int(self.seed_spin.value()),
            "steps": int(self.steps_spin.value()),
            "randomize_seed": bool(self.randomize_check.isChecked()),
            "multiple_takes": bool(self.multi_check.isChecked()),
            "multiple_take_count": int(self.multi_spin.value()),
            "threads": int(self.threads_spin.value()),
            "thread_priority": self.priority_combo.currentData(),
            "style_strength": float(self.strength_spin.value()),
            "use_gpu": bool(self.gpu_check.isChecked()),
            "batch_folder": self._batch_folder,
            "hidden_warnings": sorted(self._hidden_warnings),
        }
        temp = SETTINGS_PATH.with_name(SETTINGS_PATH.name + ".tmp")
        try:
            temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(SETTINGS_PATH)
        except Exception as exc:
            log_line("Could not save %s: %s" % (SETTINGS_PATH.name, exc))
            try:
                if temp.exists():
                    temp.unlink()
            except OSError:
                pass

    def _set_priority(self, key: str) -> None:
        """Select a saved priority key.  An unknown key means Normal."""
        index = self.priority_combo.findData(key)
        if index < 0:
            index = self.priority_combo.findData(DEFAULT_PRIORITY)
        self.priority_combo.setCurrentIndex(max(0, index))

    # ----------------------------------------------------------- message boxes

    def _message_box(self, key: str, icon, title: str, text: str, buttons, default_button, hidden_button=None):
        """Show a message box with a "Hide this warning next time" check box.

        A hidden warning is stored in music3_settings.json under
        "hidden_warnings".  When it is hidden, hidden_button is the answer
        that the box would have given after the user ticked the check box.
        """
        if key and key in self._hidden_warnings:
            return hidden_button if hidden_button is not None else default_button
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        box.setStandardButtons(buttons)
        if default_button is not None:
            box.setDefaultButton(default_button)
        check = QCheckBox(HIDE_WARNING_TEXT)
        check.setToolTip(
            "Do not show this warning again. Click Factory defaults to show all warnings again."
        )
        box.setCheckBox(check)
        box.exec()
        button = box.clickedButton()
        clicked = box.standardButton(button) if button is not None else QMessageBox.StandardButton.NoButton
        if check.isChecked() and key:
            self._hidden_warnings.add(key)
            self._save_settings()
        if clicked is None or clicked == QMessageBox.StandardButton.NoButton:
            clicked = default_button
        return clicked

    def _warn(self, key: str, title: str, text: str) -> None:
        self._message_box(
            key,
            QMessageBox.Icon.Warning,
            title,
            text,
            QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Ok,
        )

    def _info(self, key: str, title: str, text: str) -> None:
        self._message_box(
            key,
            QMessageBox.Icon.Information,
            title,
            text,
            QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Ok,
        )

    def _critical(self, key: str, title: str, text: str) -> None:
        self._message_box(
            key,
            QMessageBox.Icon.Critical,
            title,
            text,
            QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Ok,
        )

    def _ask(self, key: str, title: str, text: str, hidden_yes: bool = True) -> bool:
        hidden = QMessageBox.StandardButton.Yes if hidden_yes else QMessageBox.StandardButton.No
        result = self._message_box(
            key,
            QMessageBox.Icon.Question,
            title,
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
            hidden,
        )
        return result == QMessageBox.StandardButton.Yes

    # -------------------------------------------------------- startup warnings

    def run_startup_checks(self) -> None:
        """Show startup warnings, then start loading the model files."""
        report = PYTHON_REPORT if PYTHON_REPORT is not None else python_check.build_report()
        python_ok = python_check.usable_python_found(report)
        log_line("STARTUP checks: usable_python=%s" % python_ok)
        if not python_ok:
            log_line("STARTUP no usable Python was found. Showing the Python warning.")
            try:
                self._warn("python_missing", "Python not found", PYTHON_MISSING_TEXT)
            except Exception:
                # A warning that cannot be shown must not stop the model files from loading.
                log_line("STARTUP could not show the Python warning\n" + traceback.format_exc())
        if pick_backend(False) is None:
            # None for the CPU choice means that the GPU files are not complete
            # either, so neither set of downloaded files is ready.
            choice = self._missing_models_warning()
            if choice in ("cpu", "gpu"):
                self._run_setup_and_close(choice)
                return
            self._ready = False
            self._set_busy(False)
            self.status_label.setText(
                "Setup is not complete. No downloaded CPU or GPU model files were found. "
                "Run SETUP.bat (CPU) or SETUP_CUDA.bat (NVIDIA GPU) to download them."
            )
            log_line("STARTUP neither CPU nor GPU model files are complete. Setup warning handled.")
            return
        self.worker.start()

    def _missing_models_warning(self) -> str:
        """Warn that no CPU or GPU model files were found.

        Returns "cpu" or "gpu" when the user wants to close the app and start
        that setup file.  Every other answer gives "ok".
        """
        if "setup_needed" in self._hidden_warnings:
            return "ok"
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Downloaded files not found")
        box.setText(SETUP_MISSING_TEXT)
        ok_btn = box.addButton(QMessageBox.StandardButton.Ok)
        cpu_btn = box.addButton(
            "Close and run CPU setup (SETUP.bat)", QMessageBox.ButtonRole.ActionRole
        )
        gpu_btn = box.addButton(
            "Close and run GPU setup (SETUP_CUDA.bat)", QMessageBox.ButtonRole.ActionRole
        )
        box.setDefaultButton(ok_btn)
        check = QCheckBox(HIDE_WARNING_TEXT)
        check.setToolTip(
            "Do not show this warning again. Click Factory defaults to show all warnings again."
        )
        box.setCheckBox(check)
        box.exec()
        clicked = box.clickedButton()
        if check.isChecked():
            self._hidden_warnings.add("setup_needed")
            self._save_settings()
        if clicked is cpu_btn:
            return "cpu"
        if clicked is gpu_btn:
            return "gpu"
        return "ok"

    def _run_setup_and_close(self, which: str) -> None:
        """Close the app and start SETUP.bat or SETUP_CUDA.bat."""
        name = "SETUP_CUDA.bat" if which == "gpu" else "SETUP.bat"
        bat = APP_DIR / name
        if not bat.is_file():
            self._critical(
                "setup_bat_missing",
                "Setup file not found",
                f"{name} was not found in the app folder.\n\n"
                "Copy the whole app folder again, then try again.",
            )
            return
        log_line("SETUP launch requested: %s. Closing the app." % name)
        self.status_label.setText(f"Starting {name}. This window closes now.")
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(bat))
            else:
                subprocess.Popen(["cmd", "/c", "start", "", str(bat)], cwd=str(APP_DIR))
        except Exception as exc:
            log_line("Could not start %s: %s" % (name, exc))
            self._critical(
                "setup_start_failed",
                "Could not start setup",
                f"The app could not start {name}.\n\n{exc}\n\n"
                f"Open the app folder and double-click {name} yourself.",
            )
            return
        QTimer.singleShot(0, self.close)

    # --------------------------------------------------------------- player

    def _build_player(self) -> None:
        self.media_player = None
        self.audio_output = None
        if HAS_MEDIA:
            try:
                self.media_player = QMediaPlayer(self)
                self.audio_output = QAudioOutput(self)
                self.audio_output.setVolume(0.9)
                self.media_player.setAudioOutput(self.audio_output)
                self.media_player.positionChanged.connect(self._on_player_position)
                self.media_player.durationChanged.connect(self._on_player_duration)
                self.media_player.playbackStateChanged.connect(self._on_playback_state)
                self.media_player.mediaStatusChanged.connect(self._on_media_status)
                self.media_player.errorOccurred.connect(self._on_player_error)
            except Exception as exc:
                log_line("Could not start the built-in player: %s" % exc)
                self.media_player = None
                self.audio_output = None

    def _set_player_enabled(self, enabled: bool) -> None:
        self.play_btn.setEnabled(enabled)
        self.position_slider.setEnabled(enabled)
        self.open_player_btn.setEnabled(enabled)
        if not enabled:
            self.position_slider.setRange(0, 0)
            self.position_slider.setValue(0)
            self.time_label.setText("0:00 / 0:00")
            self.play_btn.setText("Play" if (HAS_MEDIA and self.media_player is not None) else "Play file")

    def _load_song_into_player(self, path: str) -> None:
        self.current_song = path
        self._set_player_enabled(True)
        if self.media_player is None:
            self.play_btn.setText("Play file")
            return
        try:
            self.media_player.stop()
            self.media_player.setSource(QUrl.fromLocalFile(path))
            self.play_btn.setText("Play")
            self.position_slider.setRange(0, 0)
            self.position_slider.setValue(0)
            self.time_label.setText("0:00 / 0:00")
        except Exception as exc:
            log_line("Could not load the song into the built-in player: %s" % exc)
            self.media_player = None
            self.play_btn.setText("Play file")

    def _play_pause(self) -> None:
        if not self.current_song:
            return
        if self.media_player is None:
            self._open_in_player()
            return
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()
            # Some Windows setups have no working Qt audio backend.  Tell the
            # user quickly instead of leaving a silent Play button.
            QTimer.singleShot(1200, self._check_play_started)

    def _check_play_started(self) -> None:
        if self.media_player is None or not self.current_song:
            return
        if self.media_player.playbackState() != QMediaPlayer.PlaybackState.StoppedState:
            return
        if self.media_player.mediaStatus() in (
            QMediaPlayer.MediaStatus.EndOfMedia,
            QMediaPlayer.MediaStatus.LoadingMedia,
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferingMedia,
        ):
            return
        self.status_label.setText(
            "The built-in player did not start. Click 'Open in player' to use your normal music player."
        )

    def _slider_pressed(self) -> None:
        self._seeking = True

    def _slider_released(self) -> None:
        self._seeking = False
        if self.media_player is not None:
            self.media_player.setPosition(self.position_slider.value())

    def _on_player_position(self, position: int) -> None:
        if not self._seeking:
            self.position_slider.setValue(position)
        duration = self.media_player.duration() if self.media_player is not None else 0
        self.time_label.setText(f"{format_clock(position)} / {format_clock(duration)}")

    def _on_player_duration(self, duration: int) -> None:
        if not self._seeking:
            self.position_slider.setRange(0, max(0, int(duration)))
        self.time_label.setText(
            f"{format_clock(self.position_slider.value())} / {format_clock(max(0, int(duration)))}"
        )

    def _on_playback_state(self, state) -> None:
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText("Pause")
        else:
            self.play_btn.setText("Play")

    def _on_media_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_btn.setText("Play")

    def _on_player_error(self, error, error_string: str = "") -> None:
        if error:
            log_line("Built-in player error: %s" % (error_string or error))
            self.status_label.setText("The built-in player could not play this file. Click 'Open in player'.")

    def _open_in_player(self) -> None:
        if self.current_song and os.path.isfile(self.current_song):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.current_song))

    # ------------------------------------------------------------- actions

    def _load_example(self) -> None:
        """Let the user pick an example batch file and put it into the boxes."""
        examples: list[Path] = []
        if EXAMPLES_DIR.is_dir():
            examples = sorted(
                (item for item in EXAMPLES_DIR.iterdir() if item.is_file() and item.suffix.lower() == ".txt"),
                key=lambda item: item.name.lower(),
            )
        if not examples:
            log_line("EXAMPLE folder is missing or empty: %s" % EXAMPLES_DIR)
            self._warn(
                "examples_missing",
                "No examples found",
                "The examples folder is missing, or it has no .TXT files.\n\n"
                "Put your example .TXT files in the \"examples\" folder in the app folder, "
                "then click Load example again.",
            )
            return
        dialog = ExampleDialog(self, examples)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.status_label.setText("Example cancelled. Nothing changed.")
            return
        path = dialog.selected_path()
        if path is None:
            return
        try:
            steps = read_batch_file(path)
        except BatchError as exc:
            log_line("EXAMPLE FILE PROBLEM %r: %s" % (str(path), exc))
            self._warn("batch_file_problem", "Batch file problem", f"{path.name}: {exc}")
            return
        except OSError as exc:
            log_line("EXAMPLE FILE PROBLEM %r: %s" % (str(path), exc))
            self._warn("batch_file_read", "Could not read the batch file", str(exc))
            return
        self._apply_example(steps)
        title = example_title(path)
        log_line("EXAMPLE loaded %s steps=%d title=%r" % (path.name, len(steps), title))
        self.status_label.setText(
            f"Example loaded: {title}. Check the boxes, or click Generate song."
        )

    def _apply_example(self, steps: list[tuple]) -> None:
        """Put the commands of an example into the boxes. Do not make a song.

        A value or text that the example does not set stays as it is now.
        """
        for command, value, _line_no in steps:
            if command == "name":
                self.song_name_edit.setText(value)
            elif command == "style":
                self.style_edit.setPlainText(value)
            elif command == "lyrics":
                self.lyrics_edit.setPlainText(value)
            elif command == "length":
                self.duration_spin.setValue(value)
            elif command == "seed":
                self.randomize_check.setChecked(False)
                self.seed_spin.setValue(value)
            elif command == "random_seed":
                self.randomize_check.setChecked(True)
            elif command == "steps":
                self.steps_spin.setValue(value)
            elif command == "threads":
                self.threads_spin.setValue(value)
            elif command == "strength":
                self.strength_spin.setValue(style_strength_value(value))
            elif command == "quit":
                break
            # "generate" makes no change: loading an example does not make a song.
        self._sync_multi_options()

    def _clear_text(self) -> None:
        self.song_name_edit.clear()
        self.style_edit.clear()
        self.lyrics_edit.clear()
        self.song_name_edit.setFocus()
        self.status_label.setText("Song name, Style, and Lyrics cleared. Type your song text.")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        if not busy:
            self._tick_timer.stop()
            self._progress_state = None
        self.generate_btn.setEnabled(self._ready and not busy)
        self.stop_btn.setEnabled(busy)
        self.batch_btn.setEnabled(self._ready and not busy)
        self.example_btn.setEnabled(not busy)
        self.clear_btn.setEnabled(not busy)
        self.clear_log_btn.setEnabled(not busy and self._batch is None)
        self.defaults_btn.setEnabled(not busy and self._batch is None)
        self._sync_multi_options()

    def _start_generation(self) -> None:
        if not self._ready:
            self._info("not_ready", "Not ready", "The app is still checking its files. Please wait for 'Ready'.")
            return
        if self._busy or self._batch is not None:
            return
        style = self.style_edit.toPlainText().strip()
        if not style:
            self._warn("style_empty", "Style is empty", "Type a style in the Style box first.")
            self.style_edit.setFocus()
            return

        duration = int(self.duration_spin.value())
        if duration > LONG_SONG_SECONDS:
            gpu_note = ""
            if pick_backend(self.gpu_check.isChecked()) == "cuda":
                gpu_note = (
                    "\n\nUse GPU (CUDA, 8 GB) is ticked. On an 8 GB NVIDIA card, songs over about "
                    "120 seconds may run out of video memory. The app will not switch to the CPU by itself."
                )
            if not self._ask(
                "long_song",
                "Long song",
                f"{duration} seconds is a long song.\n\n"
                "It runs as one long song. It uses much more RAM and time than a short song. "
                "On a 16 GB computer it may run out of RAM. Windows may use the disk page file "
                "to help, but that is very slow."
                + gpu_note
                + "\n\nDo you want to continue?",
            ):
                self.status_label.setText("Long song cancelled. Change Length or click Generate song again.")
                return

        if self._multi_option_active():
            self._start_multi_song_run()
        else:
            self._single_multi = None
            self._launch_job(save_settings=True)

    def _read_job_inputs(self) -> dict:
        """Read the boxes for one song and tidy the Lyrics text."""
        style = self.style_edit.toPlainText().strip()
        lyrics = tidy_lyrics(self.lyrics_edit.toPlainText())
        if not lyrics:
            # An empty Lyrics box means an instrumental song.
            lyrics = "[instrumental]"
        # Put the tidy version back in the box so the user sees exactly what is used.
        if lyrics != self.lyrics_edit.toPlainText().strip():
            self.lyrics_edit.setPlainText(lyrics)
        return {
            "song_name": self.song_name_edit.text(),
            "style": style,
            "lyrics": lyrics,
            "duration": int(self.duration_spin.value()),
            "seed": int(self.seed_spin.value()),
            "randomize_seed": bool(self.randomize_check.isChecked()),
            "steps": int(self.steps_spin.value()),
            "threads": int(self.threads_spin.value()),
            "thread_priority": self.priority_combo.currentData(),
            "style_strength": float(self.strength_spin.value()),
            "use_gpu": bool(self.gpu_check.isChecked()),
        }

    def _next_multi_seed(self, run: dict) -> int:
        seed = pick_new_seed(run["seeds"])
        run["seeds"].add(seed)
        return seed

    def _start_multi_song_run(self) -> None:
        """Start several songs with the same boxes and a new random seed each."""
        inputs = self._read_job_inputs()
        run = {
            "inputs": inputs,
            "total": int(self.multi_spin.value()),
            "made": 0,
            "seeds": set(),
            "elapsed_total": 0.0,
        }
        self._single_multi = run
        seed = self._next_multi_seed(run)
        log_line(
            "MULTI TAKE START songs=%d name=%r style_chars=%d first_seed=%d"
            % (run["total"], inputs["song_name"], len(inputs["style"]), seed)
        )
        self._launch_job(save_settings=True, inputs=inputs, forced_seed=seed)

    def _launch_job(self, save_settings: bool, inputs: dict | None = None, forced_seed: int | None = None) -> None:
        """Start one song with the current boxes, or with saved inputs."""
        if inputs is None:
            inputs = self._read_job_inputs()
        style = inputs["style"]
        lyrics = inputs["lyrics"]
        if forced_seed is not None:
            seed = int(forced_seed)
        elif inputs.get("randomize_seed"):
            seed = random.randint(0, MAX_SEED)
        else:
            seed = int(inputs["seed"])
        self.seed_spin.setValue(seed)

        duration = int(inputs["duration"])
        self._job_duration = duration
        self._job_steps = int(inputs["steps"])
        strength = float(inputs["style_strength"])
        use_gpu = bool(inputs["use_gpu"])
        backend = pick_backend(use_gpu)
        self._job_backend = backend or "cpu"
        self._job_ar_share = ar_share_for(self._job_backend)
        frame_fill = frame_fill_for(self._job_backend)
        dit_cost = dit_step_cost_for(self._job_backend)
        self._run_on = "GPU (CUDA)" if backend == "cuda" else "CPU"
        if use_gpu and self._run_on == "CPU":
            log_line("GPU requested, but the GPU files are not complete; using the CPU.")
        elif not use_gpu and self._run_on == "GPU (CUDA)":
            log_line("CPU files are not complete; using the GPU (CUDA).")
        job = {
            "song_name": inputs["song_name"],
            "style": style,
            "lyrics": lyrics,
            "duration": duration,
            "seed": seed,
            "steps": self._job_steps,
            "threads": int(inputs["threads"]),
            "thread_priority": inputs["thread_priority"],
            "style_strength": strength,
            "use_gpu": use_gpu,
            "progress_ar_share": self._job_ar_share,
            "progress_frame_fill": frame_fill,
            "progress_dit_step_cost": dit_cost,
        }
        ar_cfg, dit_cfg = style_guidance(strength)
        log_line(
            "STYLE strength=%.2f AR CFG=%.2f acoustic CFG=%.2f" % (style_strength_value(strength), ar_cfg, dit_cfg)
        )
        log_line(
            "PROGRESS split: AR frames %.0f%%, synthesis %.0f%% of the work"
            % (self._job_ar_share * 100, (1.0 - self._job_ar_share) * 100)
        )
        if frame_fill < 0.999 and dit_cost:
            log_line(
                "PROGRESS learn: typical frame use %.0f%% of the budget, synthesis %.2f s per window per step (from earlier songs)"
                % (frame_fill * 100, dit_cost)
            )

        # Save now, so the input is kept even if the app is closed by a crash.
        # A batch song does not save, because the boxes hold batch values.
        if save_settings:
            self._save_settings()

        if self.media_player is not None:
            self.media_player.stop()
        self._progress_state = None
        self._started_at = time.time()
        self._eta_total = guess_total_seconds(duration, self._job_steps, self._job_backend)
        self._batch_eta_all = None
        if self._batch is not None and self._batch.get("current"):
            self._batch_eta_all = guess_batch_seconds(
                self._batch["plan"], self._batch["current"]["number"] - 1, self._job_backend
            )
        if self._eta_total:
            log_line(
                "ETA guess: about %.0f s total for %s s at %s steps on %s (from earlier songs)"
                % (self._eta_total, duration, self._job_steps, self._job_backend)
            )
            self.progress.setRange(0, 1000)
        else:
            log_line("ETA guess: none yet (no finished song to learn from)")
            self.progress.setRange(0, 0)  # moving bar: no estimate yet
        if self._batch_eta_all:
            log_line(
                "BATCH ETA song=%d/%d all_songs_left=%.0f s (from earlier songs, newest song has the most weight)"
                % (self._batch["current"]["number"], self._batch["total"], self._batch_eta_all)
            )
        self.progress.setValue(0)
        self._tick_timer.start()
        self._set_busy(True)
        tag = self._batch_tag()
        if self._run_on == "GPU (CUDA)":
            self.status_label.setText(f"Starting on the GPU (CUDA){tag}. You can press Stop.")
        else:
            self.status_label.setText(f"Starting on the CPU{tag}. This can take many hours. You can press Stop.")
        self.worker.submit(job)

    def _batch_tag(self) -> str:
        """Show the running song of a batch, or the running take of one song."""
        batch = self._batch
        if batch is not None:
            if not batch.get("current"):
                return ""
            return f" (song {batch['current']['number']} of {batch['total']})"
        run = self._single_multi
        if run is not None:
            take = min(run["total"], run["made"] + 1)
            return f" (take {take} of {run['total']})"
        return ""

    def _stop_generation(self) -> None:
        if not self._busy:
            return
        self.worker.request_stop()
        self.stop_btn.setEnabled(False)
        self.status_label.setText(f"Stopping the {self._run_on} engine. Please wait...")

    # ----------------------------------------------------------- batch jobs

    def _batch_snapshot(self) -> dict:
        """Remember the boxes a batch job changes, so they can be put back."""
        return {
            "song_name": self.song_name_edit.text(),
            "style": self.style_edit.toPlainText(),
            "lyrics": self.lyrics_edit.toPlainText(),
            "duration": int(self.duration_spin.value()),
            "seed": int(self.seed_spin.value()),
            "steps": int(self.steps_spin.value()),
            "randomize_seed": bool(self.randomize_check.isChecked()),
            "threads": int(self.threads_spin.value()),
            "style_strength": float(self.strength_spin.value()),
        }

    def _restore_batch_inputs(self, data: dict) -> None:
        self.song_name_edit.setText(data["song_name"])
        self.style_edit.setPlainText(data["style"])
        self.lyrics_edit.setPlainText(data["lyrics"])
        self.duration_spin.setValue(data["duration"])
        self.seed_spin.setValue(data["seed"])
        self.steps_spin.setValue(data["steps"])
        self.randomize_check.setChecked(data["randomize_seed"])
        self.threads_spin.setValue(data["threads"])
        self.strength_spin.setValue(style_strength_value(data.get("style_strength")))
        self._sync_multi_options()

    def _start_batch(self) -> None:
        if not self._ready:
            self._info("not_ready", "Not ready", "The app is still checking its files. Please wait for 'Ready'.")
            return
        if self._busy or self._batch is not None:
            return
        # Start in the app folder (the folder with the .bat file), or in the
        # folder of the last batch file if the button was used before.
        start_dir = Path(self._batch_folder) if self._batch_folder and os.path.isdir(self._batch_folder) else APP_DIR
        chosen, _ = QFileDialog.getOpenFileNames(
            self,
            "Choose one or more batch .TXT files",
            str(start_dir),
            "Text files (*.txt);;All files (*)",
        )
        if not chosen:
            return
        # Use the files in the order that the file window gives them back.
        paths = [Path(item) for item in chosen]
        self._batch_folder = os.path.dirname(os.path.abspath(str(paths[0])))
        self._save_settings()
        try:
            steps = read_batch_files(paths)
        except BatchError as exc:
            log_line("BATCH FILE PROBLEM %r: %s" % ([str(item) for item in paths], exc))
            self._warn("batch_file_problem", "Batch file problem", str(exc))
            return
        except OSError as exc:
            log_line("BATCH FILE PROBLEM %r: %s" % ([str(item) for item in paths], exc))
            self._warn("batch_file_read", "Could not read the batch file", str(exc))
            return

        saved = self._batch_snapshot()
        multi_takes = int(self.multi_spin.value()) if self._multi_option_active() else 1
        base_plan = build_batch_plan(steps, saved)
        plan = expand_batch_plan(base_plan, multi_takes)
        self._batch = {
            "paths": [str(item) for item in paths],
            "names": [item.name for item in paths],
            "steps": steps,
            "plan": plan,
            "total": len(plan),
            "songs_per_pass": len(base_plan),
            "takes": multi_takes,
            "seeds": set(),
            "plan_index": 0,
            "current": None,
            "index": 0,
            "made": 0,
            "elapsed_total": 0.0,
            "saved": saved,
        }
        log_line(
            "BATCH START files=%r steps=%d songs_per_pass=%d takes=%d songs_total=%d"
            % (self._batch["names"], len(steps), len(base_plan), multi_takes, len(plan))
        )
        if multi_takes > 1:
            log_line(
                "BATCH MULTI TAKE ON: all songs run %d times; every song gets a new random seed"
                % multi_takes
            )
        self._run_batch_step()

    def _run_batch_step(self) -> None:
        """Apply batch commands in order until a song starts or the batch ends."""
        batch = self._batch
        while batch is not None:
            if batch["index"] >= len(batch["steps"]):
                if batch["plan_index"] < len(batch["plan"]):
                    # Multiple takes: start at the first command again.  This
                    # runs all songs of the batch once more, in the same order.
                    per_pass = max(1, int(batch.get("songs_per_pass", 0)))
                    take = batch["plan_index"] // per_pass + 1
                    # Start each take from the same boxes as the first take,
                    # so commands that use an initial value make the same songs.
                    self._restore_batch_inputs(batch["saved"])
                    batch["index"] = 0
                    log_line(
                        "BATCH NEXT TAKE take=%d/%d songs_in_pass=%d"
                        % (take, int(batch.get("takes", 1)), per_pass)
                    )
                    continue
                self._finish_batch("Batch finished.", "finished")
                return
            command, value, line_no, source = batch["steps"][batch["index"]]
            batch["index"] += 1
            where = f"{source} line {line_no}" if source else f"line {line_no}"
            if command == "name":
                self.song_name_edit.setText(value)
                log_line("BATCH %s name=%r" % (where, value))
            elif command == "style":
                self.style_edit.setPlainText(value)
                log_line("BATCH %s style_chars=%d" % (where, len(value)))
            elif command == "lyrics":
                self.lyrics_edit.setPlainText(value)
                log_line("BATCH %s lyrics_chars=%d" % (where, len(value)))
            elif command == "length":
                self.duration_spin.setValue(value)
                log_line("BATCH %s length=%d" % (where, int(self.duration_spin.value())))
            elif command == "seed":
                self.randomize_check.setChecked(False)
                self.seed_spin.setValue(value)
                self._sync_multi_options()
                log_line("BATCH %s seed=%d randomize=off" % (where, int(self.seed_spin.value())))
            elif command == "random_seed":
                self.randomize_check.setChecked(True)
                self.seed_spin.setValue(random.randint(0, MAX_SEED))
                self._sync_multi_options()
                log_line("BATCH %s seed=random randomize=on" % where)
            elif command == "steps":
                self.steps_spin.setValue(value)
                log_line("BATCH %s steps=%d" % (where, int(self.steps_spin.value())))
            elif command == "threads":
                self.threads_spin.setValue(value)
                log_line("BATCH %s threads=%d" % (where, int(self.threads_spin.value())))
            elif command == "strength":
                self.strength_spin.setValue(style_strength_value(value))
                log_line("BATCH %s style_strength=%.2f" % (where, float(self.strength_spin.value())))
            elif command == "quit":
                self._finish_batch(
                    f"Batch stopped at >>quit in {where}. The rest of the batch was not read.", "quit"
                )
                return
            elif command == "generate":
                style = self.style_edit.toPlainText().strip()
                if not style:
                    self._finish_batch(
                        f"Batch stopped before {where}: the Style text is empty.",
                        "empty style",
                        alert=True,
                    )
                    return
                length = int(self.duration_spin.value())
                if length > LONG_SONG_SECONDS:
                    log_line(
                        "BATCH NOTE %s length=%d seconds is over %d; no question asked in a batch"
                        % (where, length, LONG_SONG_SECONDS)
                    )
                song_plan = None
                if batch["plan_index"] < len(batch["plan"]):
                    song_plan = batch["plan"][batch["plan_index"]]
                    batch["plan_index"] += 1
                batch["current"] = song_plan
                forced_seed = None
                if batch.get("takes", 1) > 1:
                    # Multiple takes overrides every seed in the files.
                    forced_seed = pick_new_seed(batch["seeds"])
                    batch["seeds"].add(forced_seed)
                    log_line(
                        "BATCH MULTI TAKE %s random seed=%d overrides the file seed"
                        % (where, forced_seed)
                    )
                log_line(
                    "BATCH GENERATE %s song=%d/%d name=%r length=%d steps=%d"
                    % (
                        where,
                        batch["made"] + 1,
                        batch["total"],
                        self.song_name_edit.text(),
                        length,
                        int(self.steps_spin.value()),
                    )
                )
                self._launch_job(save_settings=False, forced_seed=forced_seed)
                return

    def _finish_batch(self, message: str, reason: str = "", alert: bool = False) -> None:
        """End the batch, put the user's inputs back, and show the result."""
        batch = self._batch
        if batch is None:
            return
        self._batch = None
        self._restore_batch_inputs(batch["saved"])
        self._eta_total = None
        self._batch_eta_all = None
        self._set_busy(False)
        total = float(batch.get("elapsed_total", 0.0))
        total_text = format_span(total)
        log_line(
            "BATCH END files=%r made=%d total_elapsed=%.1f reason=%s"
            % (batch.get("names", []), batch["made"], total, reason or message)
        )
        self.status_label.setText(
            f"{message} Made {batch['made']} song(s). Total time for all songs: {total_text}."
        )
        if alert:
            self._warn(
                "batch_stopped",
                "Batch stopped",
                f"{message}\n\nTotal time for the songs made: {total_text}.\n\nYour inputs were put back.",
            )

    def _on_batch_song_done(self, batch: dict, result: dict) -> None:
        self._set_busy(False)
        self._eta_total = None
        self.seed_spin.setValue(int(result.get("seed", self.seed_spin.value())))
        path = result.get("path")
        cancelled = bool(result.get("cancelled"))
        seconds = float(result.get("seconds", 0.0))
        elapsed = float(result.get("elapsed", 0.0))
        self.progress.setRange(0, 1000)
        if cancelled or not path:
            self.progress.setValue(0)
            self._finish_batch("Batch stopped. The stopped song was not saved.", "stopped")
            return
        batch["elapsed_total"] = float(batch.get("elapsed_total", 0.0)) + elapsed
        batch["current"] = None
        self._batch_eta_all = None
        self.progress.setValue(1000)
        self._load_song_into_player(path)
        batch["made"] += 1
        log_line(
            "BATCH SONG DONE count=%d seconds=%.1f elapsed=%.1f total_elapsed=%.1f path=%s"
            % (batch["made"], seconds, elapsed, batch["elapsed_total"], path)
        )
        # Learn from this song now, so the next song's estimate is recalibrated.
        ar_seconds = result.get("ar_seconds")
        dit_seconds = result.get("dit_seconds")
        ar_frames = result.get("ar_frames")
        ar_budget = result.get("ar_budget")
        dit_windows = result.get("dit_windows")
        new_guess = add_speed_sample(
            seconds, self._job_steps, elapsed, self._job_backend,
            ar_seconds=ar_seconds, dit_seconds=dit_seconds,
            requested=float(self._job_duration),
            ar_frames=ar_frames, ar_budget=ar_budget, dit_windows=dit_windows,
        )
        if new_guess:
            log_line(
                "SPEED recalibrated for the next song: about %.0f s for %s s at %s steps on %s"
                % (new_guess, self._job_duration, self._job_steps, self._job_backend)
            )
        if ar_seconds and dit_seconds:
            extra = ""
            if ar_frames and ar_budget:
                extra += ", frames %s/%s" % (ar_frames, ar_budget)
            if dit_windows:
                extra += ", windows %s" % dit_windows
            log_line(
                "SPEED stage split for the next song: AR %.1f s, synthesis %.1f s%s"
                % (float(ar_seconds), float(dit_seconds), extra)
            )
        self.status_label.setText(
            f"Batch: saved song {batch['made']} of {batch['total']} "
            f"({seconds:.1f} s of music in {format_elapsed(elapsed)}). "
            f"Total so far: {format_span(batch['elapsed_total'])}. Reading the next command..."
        )
        self._run_batch_step()

    def _open_songs_folder(self) -> None:
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(OUTPUT_DIR)))
        except Exception as exc:
            self._warn("open_folder", "Could not open the folder", str(exc))

    def _open_log(self) -> None:
        try:
            if not LOG_PATH.exists():
                log_line("Log opened before any messages.")
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(LOG_PATH)))
        except Exception as exc:
            self._warn("open_log", "Could not open the log", str(exc))

    def _open_readme(self) -> None:
        try:
            if not README_PATH.is_file():
                raise FileNotFoundError("README.txt was not found in the app folder.")
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(README_PATH)))
        except Exception as exc:
            self._warn("open_readme", "Could not open the README", str(exc))

    def _clear_log(self) -> None:
        """Empty music3.log.  The next message starts a new log."""
        if self._busy or self._batch is not None:
            return
        try:
            with _log_lock:
                with open(LOG_PATH, "w", encoding="utf-8"):
                    pass
        except OSError as exc:
            self._warn("clear_log_failed", "Could not clear the log", str(exc))
            return
        log_line("Log cleared by user.")
        self.status_label.setText("Log file cleared. New messages are added as the app runs.")

    def _default_inputs(self) -> None:
        """Put every box back to the value it had on the first run."""
        self.song_name_edit.clear()
        self.style_edit.clear()
        self.lyrics_edit.clear()
        self.duration_spin.setValue(15)
        self.seed_spin.setValue(42)
        self.randomize_check.setChecked(True)
        self.multi_check.setChecked(False)
        self.multi_spin.setValue(MULTI_TAKE_DEFAULT)
        self._sync_multi_options()
        self.steps_spin.setValue(30)
        self.threads_spin.setValue(default_threads())
        self._set_priority(DEFAULT_PRIORITY)
        self.strength_spin.setValue(STYLE_STRENGTH_DEFAULT)
        self.gpu_check.setChecked(False)
        self._batch_folder = ""

    def _reset_defaults(self) -> None:
        """Delete the settings file and restore the first-run values."""
        if self._busy or self._batch is not None:
            return
        if not self._ask(
            "reset_defaults",
            "Factory defaults",
            "Reset every box and saved setting to its first-run default?\n\n"
            "This deletes music3_settings.json and shows all hidden warnings again. "
            "It does not delete songs in the songs folder.",
        ):
            self.status_label.setText("Factory defaults cancelled.")
            return
        try:
            if SETTINGS_PATH.exists():
                SETTINGS_PATH.unlink()
        except OSError as exc:
            self._warn("reset_failed", "Could not reset the settings", str(exc))
            return
        self._default_inputs()
        self._hidden_warnings.clear()
        log_line("Factory defaults restored. music3_settings.json deleted.")
        self.status_label.setText(
            "Factory defaults restored. All boxes, saved settings, and warnings are back to defaults."
        )

    # ------------------------------------------------------ worker signals

    def _ready_text(self) -> str:
        """The Ready message for the current tick of the Use GPU box."""
        backend = pick_backend(self.gpu_check.isChecked()) or "cpu"
        if backend == "cuda":
            if self.gpu_check.isChecked():
                how = "Ready. Songs will use the GPU (CUDA)."
            else:
                how = "Ready. CPU files are not complete, so songs will use the GPU (CUDA)."
        else:
            if self.gpu_check.isChecked():
                how = "Ready. GPU files are not complete, so songs will use the CPU. Run SETUP_CUDA.bat to add the GPU."
            elif pick_backend(True) == "cuda":
                how = "Ready. Songs will use the CPU. Tick 'Use GPU (CUDA, 8 GB)' to use the NVIDIA card."
            else:
                how = "Ready."
        return (
            how + " Type a style, then click Generate song. Leave Lyrics empty for an instrumental. "
            "On 16 GB, start with 15 seconds."
        )

    def _on_gpu_toggled(self, checked: bool) -> None:
        # The Ready message names the engine for the next song, so update it
        # at once when the Use GPU box is ticked or unticked.
        if not self._ready or self._busy or self._batch is not None:
            return
        self.status_label.setText(self._ready_text())

    def _on_model_ready(self, message: str) -> None:
        self._ready = True
        self._set_busy(False)
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.status_label.setText(self._ready_text())

    def _on_model_failed(self, message: str) -> None:
        self._ready = False
        self._set_busy(False)
        self.status_label.setText("Setup is not complete. See the message and README.txt.")
        self._critical("setup_needed", "Setup needed", message)

    def _on_status(self, message: str) -> None:
        # The per-second timer owns the waiting text while a song is running.
        if not self._busy:
            self.status_label.setText(message)

    def _on_progress(self, state) -> None:
        if self._busy and isinstance(state, dict):
            self._progress_state = state

    def _tick_elapsed(self) -> None:
        if not self._busy:
            return
        elapsed = time.time() - self._started_at
        total = self._eta_total
        batch = self._batch
        tag = self._batch_tag()
        live = progress_now(self._progress_state, time.monotonic())
        live_left = None
        if live is not None and live.get("remaining") is not None:
            live_left = float(live["remaining"])

        stage_word = ""
        if live is not None:
            if live.get("detail"):
                if live.get("stage") == "ar":
                    stage_word = f"frames {live['detail']}"
                else:
                    stage_word = f"synthesis window {live['detail']}"
            elif live.get("stage") == "dit":
                stage_word = "starting synthesis"
            else:
                stage_word = "starting frames"

        if live is not None and live_left is not None:
            # Real engine progress: the bar and the time left come from it.
            all_text = ""
            if (
                batch is not None
                and batch.get("current")
                and self._batch_eta_all
                and elapsed >= ETA_MIN_ELAPSED
            ):
                # The current song uses its real engine progress.  Later songs
                # use the old estimate for their Length and Steps.
                later = max(0.0, self._batch_eta_all - (total or 0.0))
                left_all = live_left + later
                word = "song" if batch["total"] == 1 else "songs"
                all_text = f" (all {batch['total']} {word}: about {format_span(left_all)})"
            percent = min(ETA_MAX_PERCENT, max(0, int(live["fraction"] * 100)))
            self.progress.setRange(0, 1000)
            self.progress.setValue(percent * 10)
            if elapsed >= ETA_MIN_ELAPSED:
                left_text = f"Time left: about {format_span(live_left)}{all_text}."
            else:
                left_text = "Time left: calculating..."
            self.status_label.setText(
                f"Making music on the {self._run_on}{tag}... {percent}% done "
                f"(engine progress: {stage_word}). Elapsed: {format_span(elapsed)}. "
                f"{left_text} You can press Stop."
            )
        elif live is not None:
            # A progress line arrived, but the speed is not known yet (first
            # line of a stage).  Show the real percent and wait for the speed.
            percent = min(ETA_MAX_PERCENT, max(0, int(live["fraction"] * 100)))
            self.progress.setRange(0, 1000)
            self.progress.setValue(percent * 10)
            self.status_label.setText(
                f"Making music on the {self._run_on}{tag}... {percent}% done "
                f"(engine progress: {stage_word}). Elapsed: {format_span(elapsed)}. "
                "Time left: calculating... You can press Stop."
            )
        elif total:
            # No progress line yet: use the rough estimate from earlier songs.
            all_text = ""
            if (
                batch is not None
                and batch.get("current")
                and self._batch_eta_all
                and elapsed >= ETA_MIN_ELAPSED
            ):
                left_all = max(0.0, self._batch_eta_all - elapsed)
                word = "song" if batch["total"] == 1 else "songs"
                all_text = f" (all {batch['total']} {word}: about {format_span(left_all)})"
            percent = min(ETA_MAX_PERCENT, int(elapsed / total * 100))
            self.progress.setRange(0, 1000)
            self.progress.setValue(percent * 10)
            if elapsed >= ETA_MIN_ELAPSED:
                left_text = f"Time left: about {format_span(max(0.0, total - elapsed))}{all_text}."
            else:
                left_text = "Time left: calculating..."
            self.status_label.setText(
                f"Making music on the {self._run_on}{tag}... {percent}% done (estimate). "
                f"Elapsed: {format_span(elapsed)}. {left_text} You can press Stop."
            )
        else:
            self.progress.setRange(0, 0)  # moving bar: no estimate yet
            self.status_label.setText(
                f"Making music on the {self._run_on}{tag}... Elapsed: {format_span(elapsed)}. "
                "Percent and time left will show after the first finished song. You can press Stop."
            )

    def _on_song_done(self, result: dict) -> None:
        if self._batch is not None:
            self._on_batch_song_done(self._batch, result)
            return
        run = self._single_multi
        self._eta_total = None
        self.seed_spin.setValue(int(result.get("seed", self.seed_spin.value())))
        path = result.get("path")
        cancelled = bool(result.get("cancelled"))
        seconds = float(result.get("seconds", 0.0))
        elapsed = float(result.get("elapsed", 0.0))

        self.progress.setRange(0, 1000)
        if not path:
            self.progress.setValue(0)
            self._set_busy(False)
            if run is not None:
                self._single_multi = None
                log_line(
                    "MULTI TAKE END made=%d/%d reason=stopped"
                    % (run["made"], run["total"])
                )
                self.status_label.setText(
                    f"Stopped after {run['made']} of {run['total']} takes. No song was saved."
                )
            else:
                self.status_label.setText("Stopped. No song was saved.")
            return

        if cancelled:
            self.progress.setValue(1000)
            self._load_song_into_player(path)
            self._set_busy(False)
            if run is not None:
                self._single_multi = None
                log_line(
                    "MULTI TAKE END made=%d/%d reason=stopped"
                    % (run["made"], run["total"])
                )
                self.status_label.setText(
                    f"Stopped after {run['made']} of {run['total']} takes. Saved the part made so far: "
                    f"{seconds:.1f} s in {format_elapsed(elapsed)}. Click Play to hear it."
                )
            else:
                self.status_label.setText(
                    f"Stopped. Saved the part made so far: {seconds:.1f} s in {format_elapsed(elapsed)}. "
                    "Click Play to hear it."
                )
            return

        # Learn from this song, so the next estimate is closer.
        ar_seconds = result.get("ar_seconds")
        dit_seconds = result.get("dit_seconds")
        ar_frames = result.get("ar_frames")
        ar_budget = result.get("ar_budget")
        dit_windows = result.get("dit_windows")
        new_guess = add_speed_sample(
            seconds, self._job_steps, elapsed, self._job_backend,
            ar_seconds=ar_seconds, dit_seconds=dit_seconds,
            requested=float(self._job_duration),
            ar_frames=ar_frames, ar_budget=ar_budget, dit_windows=dit_windows,
        )
        if new_guess:
            log_line(
                "SPEED recalibrated for the next song: about %.0f s for %s s at %s steps on %s"
                % (new_guess, self._job_duration, self._job_steps, self._job_backend)
            )
        if ar_seconds and dit_seconds:
            extra = ""
            if ar_frames and ar_budget:
                extra += ", frames %s/%s" % (ar_frames, ar_budget)
            if dit_windows:
                extra += ", windows %s" % dit_windows
            log_line(
                "SPEED stage split for the next song: AR %.1f s, synthesis %.1f s%s"
                % (float(ar_seconds), float(dit_seconds), extra)
            )

        self.progress.setValue(1000)
        self._load_song_into_player(path)
        if run is not None:
            run["made"] += 1
            run["elapsed_total"] = float(run.get("elapsed_total", 0.0)) + elapsed
            if run["made"] < run["total"]:
                next_seed = self._next_multi_seed(run)
                log_line(
                    "MULTI TAKE DONE take=%d/%d seed=%s elapsed=%.1f; next seed=%d"
                    % (run["made"], run["total"], result.get("seed"), elapsed, next_seed)
                )
                self._launch_job(save_settings=False, inputs=run["inputs"], forced_seed=next_seed)
                return
            total = run["total"]
            total_elapsed = run["elapsed_total"]
            self._single_multi = None
            self._set_busy(False)
            log_line(
                "MULTI TAKE END made=%d/%d total_elapsed=%.1f reason=finished"
                % (run["made"], total, total_elapsed)
            )
            self.status_label.setText(
                f"Done: {total} takes with different random seeds. Last song: {seconds:.1f} s of music "
                f"in {format_elapsed(elapsed)}. Seed {result.get('seed')}. "
                f"Total time for all takes: {format_span(total_elapsed)}. Click Play to hear the last one."
            )
            return

        self._set_busy(False)
        self.status_label.setText(
            f"Done: {seconds:.1f} s of music in {format_elapsed(elapsed)}. Seed {result.get('seed')}. "
            "Click Play to hear it."
        )

    def _on_song_failed(self, message: str) -> None:
        self._set_busy(False)
        self._eta_total = None
        run = self._single_multi
        if run is not None:
            self._single_multi = None
            log_line(
                "MULTI TAKE END made=%d/%d reason=song failed"
                % (run["made"], run["total"])
            )
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        if self._batch is not None:
            self._finish_batch("Batch stopped because a song could not be generated.", "song failed")
            self._critical(
                "generation_failed",
                "Generation failed",
                message + "\n\nThe batch stopped. Your inputs were put back.",
            )
            return
        self.status_label.setText("The song could not be generated. See the message and music3.log.")
        self._critical("generation_failed", "Generation failed", message)

    # --------------------------------------------------------------- close

    def closeEvent(self, event) -> None:
        if self._batch is not None:
            # Save the user's own inputs, not the batch values that are in the boxes now.
            self._restore_batch_inputs(self._batch["saved"])
            self._batch = None
        self._save_settings()
        try:
            if self.media_player is not None:
                self.media_player.stop()
        except Exception:
            pass
        self.worker.shutdown()
        log_line("App closed.")
        super().closeEvent(event)


def main() -> int:
    global PYTHON_REPORT

    # Use the portable Python in the "python" subfolder when it is present and
    # can load the window library.  If the restart fails, keep this Python.
    switched = python_check.switch_to_portable()
    if switched == 0:
        return 0

    # Keep the log small: move an old, large log aside at startup.
    try:
        if LOG_PATH.exists() and LOG_PATH.stat().st_size > 2_000_000:
            old = APP_DIR / "music3.old.log"
            if old.exists():
                old.unlink()
            LOG_PATH.replace(old)
    except Exception:
        pass

    PYTHON_REPORT = python_check.build_report()
    python_check.log_report(PYTHON_REPORT, log_line)

    app = QApplication(sys.argv)
    app.setApplicationName("Song AI Generator")
    app.setStyle("Fusion")
    app.setPalette(light_palette())
    window = MainWindow()
    # Start maximized in the normal window frame, so the title bar and the
    # minimize, maximize/restore, and close buttons stay.  Windows keeps the
    # maximized window inside the desktop work area, clear of the taskbar.
    window.showMaximized()
    # After the window is on screen, show any startup warnings, then start loading.
    QTimer.singleShot(150, window.run_startup_checks)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
