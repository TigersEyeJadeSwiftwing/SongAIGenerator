"""Find the Python that runs MiniMax Music 3.

The app looks for a portable Python in the "python" subfolder of the app
folder first.  If that portable Python runs and can load PySide6, the app
uses it.  If not, the app uses the Python that is running it, which setup
made from a Python installed on the computer.

This module has no third-party imports, so the batch files and the app can
share the same rules.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PORTABLE_DIR = APP_DIR / "python"
PORTABLE_PYTHON = PORTABLE_DIR / "python.exe"
PORTABLE_PYTHONW = PORTABLE_DIR / "pythonw.exe"

SUPPORTED_TEXT = "Python 3.11 to 3.13 (64-bit)"
RELAUNCH_FLAG = "MM3_PORTABLE_RELAUNCHED"
PROBE_CODE = (
    "import sys,struct;"
    "ok=(3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8;"
    "print('.'.join(map(str,sys.version_info[:3])) if ok else '')"
)
PYSIDE_CODE = "import PySide6; print(PySide6.__version__)"
INSTALLED_COMMANDS = (
    ["py", "-3.12"],
    ["py", "-3.13"],
    ["py", "-3.11"],
    ["python"],
)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(args, timeout: int = 30):
    """Run a probe command and return the finished process, or None."""
    try:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except Exception:
        return None


def _last_line(text: str) -> str:
    for line in reversed((text or "").splitlines()):
        line = line.strip()
        if line:
            return line
    return ""


def portable_status() -> dict | None:
    """Check the Python in the "python" subfolder.

    Returns None when there is no python\\python.exe.  Otherwise returns a
    dict with "version" (for example "v3.13.7" or None when unusable) and
    "pyside" (the PySide6 version, or None when it cannot be imported).
    "app_usable" is True only when the portable Python runs and can load
    PySide6, which the window needs.
    """
    if not PORTABLE_PYTHON.is_file():
        return None
    info = {
        "present": True,
        "path": str(PORTABLE_PYTHON),
        "version": None,
        "pyside": None,
        "app_usable": False,
    }
    done = _run([str(PORTABLE_PYTHON), "-c", PROBE_CODE])
    if done is None or done.returncode != 0:
        return info
    version = _last_line(done.stdout)
    if not version or not PORTABLE_PYTHONW.is_file():
        return info
    info["version"] = "v" + version
    pyside = _run([str(PORTABLE_PYTHON), "-c", PYSIDE_CODE])
    if pyside is not None and pyside.returncode == 0:
        info["pyside"] = _last_line(pyside.stdout) or "installed"
        info["app_usable"] = True
    return info


def find_installed() -> list[dict]:
    """List the installed Python versions this computer has (3.11 to 3.13)."""
    found = []
    seen = set()
    for command in INSTALLED_COMMANDS:
        done = _run(command + ["-c", PROBE_CODE])
        if done is None or done.returncode != 0:
            continue
        version = _last_line(done.stdout)
        if not version:
            continue
        exe_done = _run(command + ["-c", "import sys; print(sys.executable)"])
        exe = _last_line(exe_done.stdout) if exe_done is not None else ""
        key = (version, exe.lower())
        if key in seen:
            continue
        seen.add(key)
        found.append(
            {
                "command": " ".join(command),
                "version": "v" + version,
                "path": exe,
            }
        )
    return found


def python_in_use() -> dict:
    """Describe the Python process that is running now."""
    exe = sys.executable or ""
    portable = False
    try:
        if exe:
            exe_path = Path(exe).resolve()
            portable = exe_path.parent == PORTABLE_DIR.resolve()
    except Exception:
        portable = False
    return {
        "source": "portable" if portable else "installed",
        "version": "v" + platform.python_version(),
        "path": exe,
    }


def build_report() -> dict:
    """Return what was found and which Python is in use."""
    portable = portable_status()
    return {
        "portable_file": PORTABLE_PYTHON.is_file(),
        "portable": portable,
        "installed": find_installed(),
        "in_use": python_in_use(),
    }


def usable_python_found(report: dict) -> bool:
    """True when a usable portable Python or an installed Python was found.

    A portable Python counts only when it can run and load PySide6, because
    the window needs PySide6.  An installed Python counts when find_installed
    found a supported 64-bit version (3.11 to 3.13).
    """
    portable = report.get("portable") or {}
    if portable.get("app_usable"):
        return True
    return bool(report.get("installed"))


def subtitle_sentence(report: dict) -> str:
    """Short text for the top of the window."""
    use = report.get("in_use") or {}
    version = use.get("version", "v" + platform.python_version())
    if use.get("source") == "portable":
        return 'Using portable python %s in subfolder "python".' % version
    return "Using installed python %s." % version


def log_report(report: dict, log_line) -> None:
    """Write the found versions and the Python in use to music3.log."""
    portable = report.get("portable")
    if portable and portable.get("version"):
        if portable.get("pyside"):
            log_line(
                'Python check: found portable Python %s in subfolder "python" with '
                "PySide6 %s. The app can use it."
                % (portable["version"], portable["pyside"])
            )
        else:
            log_line(
                'Python check: found portable Python %s in subfolder "python", but it '
                "cannot load PySide6. The app cannot use it."
                % portable["version"]
            )
    elif portable:
        log_line(
            'Python check: the "python" subfolder has python.exe, but it is not a '
            "usable %s." % SUPPORTED_TEXT
        )
    elif report.get("portable_file"):
        log_line(
            'Python check: the "python" subfolder was found, but it is not a '
            "usable %s." % SUPPORTED_TEXT
        )
    else:
        log_line('Python check: no portable Python was found in subfolder "python".')

    installed = report.get("installed") or []
    for item in installed:
        log_line(
            "Python check: found installed Python %s (command: %s)."
            % (item.get("version"), item.get("command"))
        )
    if not installed:
        log_line(
            'Python check: no installed %s was found with "py" or "python".'
            % SUPPORTED_TEXT
        )

    use = report.get("in_use") or {}
    version = use.get("version", "?")
    if use.get("source") == "portable":
        log_line(
            'Python in use: portable Python %s in subfolder "python" (%s).'
            % (version, use.get("path", ""))
        )
    else:
        log_line(
            "Python in use: installed Python %s (%s)." % (version, use.get("path", ""))
        )


def switch_to_portable() -> int | None:
    """Restart the app with the portable Python in "python" when it can be used.

    Returns 0 when the portable copy ran the app and the app should exit now.
    Returns None when the current Python must keep running the app.
    """
    if os.environ.get(RELAUNCH_FLAG) == "1":
        return None
    if python_in_use().get("source") == "portable":
        return None
    info = portable_status()
    if not info or not info.get("app_usable"):
        return None
    env = os.environ.copy()
    env[RELAUNCH_FLAG] = "1"
    script = Path(__file__).resolve().with_name("MiniMaxMusic3.py")
    try:
        done = subprocess.run(
            [str(PORTABLE_PYTHONW), str(script)] + sys.argv[1:],
            env=env,
            creationflags=_NO_WINDOW,
        )
    except Exception:
        return None
    if done.returncode == 0:
        return 0
    return None
