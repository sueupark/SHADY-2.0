#!/usr/bin/env python3
"""Report the machine state for SHADY 2.0.

Stdlib only. Run with Python 3.9 or newer:

    python3 scripts/check_env.py

Exit code is 0 when the report was printed. A non-zero count of blockers
is printed in the report; this script does not install anything.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ROS_DISK_GIB = 8.0
PERCEPTION_DISK_GIB = 2.0


def _run(argv: list[str]) -> str:
    try:
        completed = subprocess.run(
            argv,
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"error: {exc}"
    text = (completed.stdout or completed.stderr or "").strip()
    if completed.returncode != 0:
        return f"exit {completed.returncode}: {text.splitlines()[0] if text else 'no output'}"
    return text.splitlines()[0] if text else "(no output)"


def _which(name: str) -> str:
    found = shutil.which(name)
    return found if found else "not found"


def _disk(path: Path) -> tuple[float, float, float]:
    usage = shutil.disk_usage(path)
    gib = 1024 ** 3
    return usage.total / gib, usage.used / gib, usage.free / gib


def _python_version(executable: str) -> str:
    if not Path(executable).exists() and shutil.which(executable) is None:
        return "not found"
    return _run([executable, "-c", "import sys; print(sys.version.split()[0])"])


def main() -> int:
    total, used, free = _disk(ROOT)
    blockers: list[str] = []
    notes: list[str] = []

    print("SHADY 2.0 environment")
    print(f"root: {ROOT}")
    print(f"os: {platform.platform()}")
    print(f"machine: {platform.machine()}")
    print(f"disk total/used/free GiB: {total:.1f} / {used:.1f} / {free:.1f}")
    if free < PERCEPTION_DISK_GIB:
        blockers.append(
            f"free disk {free:.1f} GiB is below {PERCEPTION_DISK_GIB:.0f} GiB; "
            "do not install the perception requirements"
        )
    elif free < ROS_DISK_GIB:
        notes.append(
            f"free disk {free:.1f} GiB is below {ROS_DISK_GIB:.0f} GiB; "
            "ROS 2, Gazebo, and Docker stay uninstalled"
        )

    venv_python = ROOT / ".venv" / "bin" / "python"
    interpreters = {
        "sys.executable": sys.executable,
        "system python3": "/usr/bin/python3",
        "conda base": "/opt/anaconda3/bin/python",
        "conda env cv": "/opt/anaconda3/envs/cv/bin/python",
        "project venv": str(venv_python),
    }
    print("interpreters:")
    for label, path in interpreters.items():
        print(f"  {label}: {_python_version(path)} ({path})")

    system_ver = _python_version("/usr/bin/python3")
    if system_ver.startswith("3.9"):
        notes.append("Apple CLT python3 is 3.9.6. Do not install project packages into it.")
    base_ver = _python_version("/opt/anaconda3/bin/python")
    if base_ver.startswith("3.14") or base_ver.startswith("3.13"):
        notes.append(
            f"conda base is Python {base_ver}. Confirm PyTorch and Ultralytics wheels "
            "before using it for Phase 1. Prefer a dedicated 3.11 env, or the existing cv env (3.10)."
        )

    print("tools:")
    for name in ("git", "node", "npm", "brew", "conda", "docker", "ros2", "cmake", "gcc"):
        print(f"  {name}: {_which(name)}")
    if shutil.which("docker") is None:
        blockers.append("docker is not installed; Gazebo/ROS 2 containers are unavailable")
    if shutil.which("ros2") is None:
        blockers.append("ros2 is not on PATH; RTAB-Map SLAM is not runnable on this machine yet")

    print("project venv imports:")
    if venv_python.exists():
        probe = _run(
            [
                str(venv_python),
                "-c",
                "import importlib.metadata as m\n"
                "mods=['numpy','cv2','matplotlib','pandas','yaml','torch','ultralytics']\n"
                "import importlib\n"
                "for name in mods:\n"
                "    try:\n"
                "        mod=importlib.import_module(name)\n"
                "        ver=getattr(mod,'__version__',None)\n"
                "        if ver is None and name=='yaml':\n"
                "            ver=m.version('PyYAML')\n"
                "        print(f'{name} {ver}')\n"
                "    except Exception as exc:\n"
                "        print(f'{name} MISSING {type(exc).__name__}')\n",
            ]
        )
        print(probe)
    else:
        print("  .venv is not created")
        notes.append("project venv is missing; run make install")

    print("conda env list:")
    conda = shutil.which("conda") or "/opt/anaconda3/bin/conda"
    if Path(conda).exists():
        print(subprocess.run([conda, "env", "list"], check=False, capture_output=True, text=True).stdout)
    else:
        print("  conda not found")

    print("blockers:")
    if blockers:
        for item in blockers:
            print(f"  - {item}")
    else:
        print("  - none")
    print("notes:")
    if notes:
        for item in notes:
            print(f"  - {item}")
    else:
        print("  - none")
    print(f"blocker_count: {len(blockers)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
