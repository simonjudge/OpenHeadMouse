import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

import pytest
import yaml

from fitts_law import fitts_settings
from tools.check_publication import _decode_git_output
from tools import smoke_release


@pytest.fixture
def release_bash():
    if sys.platform == "win32":
        git = shutil.which("git")
        if git is None:
            pytest.fail("Release script tests require Git for Windows.")
        bash = Path(git).resolve().parents[1] / "bin" / "bash.exe"
        if not bash.is_file():
            pytest.fail(f"Git Bash was not found at {bash}; WSL Bash is not supported.")
        return str(bash)
    bash = shutil.which("bash")
    if bash is None:
        pytest.fail("Release script tests require Bash.")
    return bash


def test_release_bash_selects_git_bash_instead_of_wsl(tmp_path, monkeypatch, request):
    git_root = tmp_path / "Git"
    git = git_root / "cmd" / "git.exe"
    bash = git_root / "bin" / "bash.exe"
    for executable in (git, bash):
        executable.parent.mkdir(parents=True, exist_ok=True)
        executable.touch()
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(
        shutil, "which",
        lambda name: str(git) if name == "git" else str(tmp_path / "System32" / "bash.exe"),
    )
    assert request.getfixturevalue("release_bash") == str(bash)


@pytest.mark.parametrize(
    ("platform", "environment", "expected"),
    [
        ("win32", {"APPDATA": "C:/Users/user/AppData/Roaming"},
         Path("C:/Users/user/AppData/Roaming/OpenHeadMouse/fitts_settings.json")),
        ("darwin", {}, Path("/home/test/Library/Application Support/OpenHeadMouse/fitts_settings.json")),
        ("linux", {"XDG_CONFIG_HOME": "/home/test/.config"},
         Path("/home/test/.config/OpenHeadMouse/fitts_settings.json")),
    ],
)
def test_frozen_fitts_settings_use_platform_user_config(
    monkeypatch, platform, environment, expected
):
    monkeypatch.setattr(fitts_settings.sys, "platform", platform)
    monkeypatch.setattr(fitts_settings.sys, "frozen", True, raising=False)
    monkeypatch.setattr(Path, "home", lambda: Path("/home/test"))
    for key in ("APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(key, raising=False)
    for key, value in environment.items():
        monkeypatch.setenv(key, value)

    assert fitts_settings._settings_path() == expected


def test_linux_deb_declares_runtime_libraries_for_accessibility_and_qt():
    workflow = Path(".github/workflows/build_release.yml").read_text(encoding="utf-8")

    assert "--depends libatspi2.0-0" in workflow
    for dependency in (
        "libegl1",
        "libgl1",
        "libxcb-cursor0",
        "libxcb-icccm4",
        "libxcb-keysyms1",
        "libxcb-shape0",
        "libxkbcommon-x11-0",
    ):
        assert f"--depends {dependency}" in workflow


@pytest.mark.parametrize("arch", ["arm64", "x86_64"])
def test_macos_release_packages_matching_architecture(tmp_path, arch, release_bash):
    workflow = yaml.safe_load(
        Path(".github/workflows/build_release.yml").read_text(encoding="utf-8")
    )
    build = workflow["jobs"]["build"]
    runner = next(
        entry for entry in build["strategy"]["matrix"]["include"]
        if entry.get("arch") == arch
    )
    assert runner["os"] == ("macos-15" if arch == "arm64" else "macos-15-intel")
    assert runner["platform"] == f"macOS-{arch}"
    step = next(
        step for step in build["steps"]
        if step["name"] == "Build macOS .app bundle and DMG"
    )
    (tmp_path / "dist").mkdir()
    binary = tmp_path / "dist" / f"OpenHeadMouse-macos-{arch}"
    binary.write_bytes(b"packaged executable")
    notices = tmp_path / "build" / "release-notices"
    notices.mkdir(parents=True)
    (notices / "LICENSE").write_text("licence")
    script = (
        'brew() { :; }\n'
        'create-dmg() { printf "%s\\n" "$@" > dmg-arguments.txt; }\n'
        'codesign() { test -f dist/OpenHeadMouse.app/Contents/Info.plist; '
        'printf "%s\\n" "$*" >> codesign-arguments.txt; }\n'
        'zip() { printf "%s\\n" "$@" > zip-arguments.txt; }\n'
        + step["run"].replace("${{ steps.ver.outputs.clean }}", "0.2.0")
    )
    subprocess.run(
        [release_bash, "-e", "-o", "pipefail", "-c", script],
        cwd=tmp_path, env={**os.environ, "MACOS_ARCH": arch}, check=True, timeout=30,
    )
    app = tmp_path / "dmg-root" / "OpenHeadMouse.app" / "Contents"
    assert (app / "MacOS" / "OpenHeadMouse").read_bytes() == binary.read_bytes()
    assert (app / "Resources" / "release-notices" / "LICENSE").read_text() == "licence"
    with (app / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    assert info["CFBundleExecutable"] == "OpenHeadMouse"
    assert info["LSMinimumSystemVersion"] == "14.0"
    assert (tmp_path / "dmg-arguments.txt").read_text().splitlines()[-2:] == [
        f"dist/OpenHeadMouse-macos-{arch}.dmg", "dmg-root",
    ]
    assert (tmp_path / "codesign-arguments.txt").read_text().splitlines() == [
        "--force --sign - dist/OpenHeadMouse.app",
        "--verify --deep --strict --verbose=2 dist/OpenHeadMouse.app",
    ]
    assert (tmp_path / "zip-arguments.txt").read_text().splitlines() == [
        "-j", f"dist/OpenHeadMouse-macos-{arch}.zip",
        f"dist/OpenHeadMouse-macos-{arch}",
    ]


@pytest.mark.parametrize("failure", ["none", "signature", "app", "zip-mode", "portable"])
def test_macos_package_verification_gates_release(tmp_path, release_bash, failure):
    workflow = yaml.safe_load(
        Path(".github/workflows/build_release.yml").read_text(encoding="utf-8")
    )
    step = next(
        step for step in workflow["jobs"]["build"]["steps"]
        if step["name"] == "Verify macOS release downloads"
    )
    executable = (
        tmp_path / "temp" / "openheadmouse-package-test" / "mount"
        / "OpenHeadMouse.app" / "Contents" / "MacOS" / "OpenHeadMouse"
    )
    executable.parent.mkdir(parents=True)
    executable.write_text('#!/bin/sh\n[ "$FAILURE" != app ]\n')
    executable.chmod(0o755)
    binary = tmp_path / "dist" / "OpenHeadMouse-macos-x86_64"
    binary.parent.mkdir()
    binary.touch()
    script = """
hdiutil() { printf '%s\\n' "$1" >> hdiutil-calls.txt; }
codesign() { [ "$FAILURE" != signature ]; }
unzip() {
  touch "$4/OpenHeadMouse-macos-x86_64"
  if [ "$FAILURE" != zip-mode ]; then chmod +x "$4/OpenHeadMouse-macos-x86_64"; fi
}
python() {
  if [ "$3" = --app ]; then
    "$2/Contents/MacOS/OpenHeadMouse"
  else
    [ "$FAILURE" != portable ]
  fi
}
""" + step["run"]
    result = subprocess.run(
        [release_bash, "-e", "-o", "pipefail", "-c", script],
        cwd=tmp_path,
        env={
            **os.environ, "MACOS_ARCH": "x86_64", "FAILURE": failure,
            "RUNNER_TEMP": str(tmp_path / "temp"),
        },
        capture_output=True, text=True, timeout=30,
    )
    assert (result.returncode == 0) == (failure == "none"), result.stderr
    assert binary.exists() == (failure != "none")
    assert (tmp_path / "hdiutil-calls.txt").read_text().splitlines() == [
        "attach", "detach",
    ]


@pytest.mark.parametrize("app", [False, True])
def test_smoke_release_passes_config_and_timeout(tmp_path, monkeypatch, app):
    if app:
        target = tmp_path / "OpenHeadMouse.app"
        executable = target / "Contents" / "MacOS" / "OpenHeadMouse"
    else:
        target = tmp_path
        executable = target / "OpenHeadMouse-macos-x86_64"
    executable.parent.mkdir(parents=True, exist_ok=True)
    executable.touch()
    arguments = ["smoke_release", str(target), "--expected-count", "1", "--timeout", "300"]
    if app:
        arguments.append("--app")
    monkeypatch.setattr(sys, "argv", arguments)
    calls = []

    def run(command, *, env, check, timeout):
        assert Path(command[-1]).is_file()
        calls.append((command[:-1], check, timeout))

    monkeypatch.setattr(smoke_release.subprocess, "run", run)
    smoke_release.main()
    assert calls == [([str(executable.resolve()), "--smoke-test", "--config"], True, 300)]


@pytest.mark.parametrize(
    ("runner_os", "arch", "filename"),
    [
        ("Windows", "", "OpenHeadMouse-windows-amd64.exe"),
        ("Linux", "", "OpenHeadMouse-linux-amd64"),
        ("macOS", "arm64", "OpenHeadMouse-macos-arm64"),
        ("macOS", "x86_64", "OpenHeadMouse-macos-x86_64"),
    ],
)
def test_release_builds_only_full_application(tmp_path, runner_os, arch, filename, release_bash):
    workflow = yaml.safe_load(
        Path(".github/workflows/build_release.yml").read_text(encoding="utf-8")
    )
    step = next(
        step for step in workflow["jobs"]["build"]["steps"]
        if step["name"] == "Build full OpenHeadMouse"
    )
    script = """
python() {
  printf "%s\\n" "$@" >> pyinstaller-arguments.txt
  if [ "$RUNNER_OS" = Windows ]; then
    touch dist/OpenHeadMouse.exe
  else
    touch dist/OpenHeadMouse
  fi
}
xvfb-run() { shift; "$@"; }
uname() { printf "%s\\n" "$MACOS_ARCH"; }
lipo() { printf "%s\\n" "$MACOS_ARCH"; }
""" + step["run"]
    subprocess.run(
        [release_bash, "-e", "-o", "pipefail", "-c", script],
        cwd=tmp_path,
        env={**os.environ, "RUNNER_OS": runner_os, "MACOS_ARCH": arch},
        check=True, timeout=30,
    )
    assert sorted(path.name for path in (tmp_path / "dist").iterdir()) == [filename]
    arguments = (tmp_path / "pyinstaller-arguments.txt").read_text().splitlines()
    assert arguments[:2] == ["-m", "PyInstaller"]
    assert arguments[-1] == "main.py"
    assert "--exclude-module" not in arguments
    assert arguments.count("--name") == 1
    if runner_os == "macOS":
        assert arguments[arguments.index("--target-architecture") + 1] == arch
    assert ("--windowed" in arguments) == (runner_os == "Windows")


def test_git_path_output_decodes_utf8_independently_of_windows_locale():
    path = "sessions/participant-é.json"

    assert _decode_git_output(path.encode("utf-8") + b"\0") == path + "\0"


@pytest.mark.parametrize("launcher", ["session", "fitts"])
def test_standalone_launchers_share_opengl_contexts_before_app_creation(launcher):
    script = """
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
assert QApplication.instance() is None
if sys.argv[1] == "session":
    from session_viewer.__main__ import main
    assert main(["--smoke-test"]) == 0
else:
    from fitts_law.fitts_test import launch_fitts_test
    window = launch_fitts_test()
    window.close()
assert QApplication.testAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
from PySide6.QtGui import QOpenGLContext
assert QOpenGLContext.globalShareContext() is not None
"""
    result = subprocess.run(
        [sys.executable, "-c", script, launcher],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
