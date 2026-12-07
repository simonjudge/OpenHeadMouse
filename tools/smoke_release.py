"""Bounded startup checks for newly built, no-input-control release executables."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import shutil
import tempfile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--expected-count", type=int, default=4)
    parser.add_argument("--app", action="store_true", help="Test the executable in a macOS app bundle")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    if args.app:
        executable = args.dist / "Contents" / "MacOS" / "OpenHeadMouse"
        executables = [executable] if executable.is_file() else []
    else:
        executables = sorted(
            path for path in args.dist.iterdir()
            if path.is_file()
            and path.name.startswith(("OpenHeadMouse-", "DwellClick-", "SessionViewer-"))
            and path.suffix in ("", ".exe")
            and not path.name.endswith("-setup.exe")
        )
    if len(executables) != args.expected_count:
        raise RuntimeError(
            f"Expected {args.expected_count} release executables, found {len(executables)}"
        )
    with tempfile.TemporaryDirectory(prefix="openheadmouse-smoke-") as temporary:
        env = dict(os.environ)
        env.setdefault("QT_QPA_PLATFORM", "offscreen")
        config = Path(temporary) / "config.json"
        shutil.copyfile(Path(__file__).resolve().parents[1] / "config.json", config)
        for path in executables:
            command = [str(path.resolve()), "--smoke-test"]
            if args.app or path.name.startswith("OpenHeadMouse-"):
                command += ["--config", str(config)]
            subprocess.run(command, env=env, check=True, timeout=args.timeout)
            print(f"Startup passed: {path.name}")


if __name__ == "__main__":
    main()
