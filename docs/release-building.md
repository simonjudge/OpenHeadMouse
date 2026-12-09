# Building Windows executables and installers locally

Install [Inno Setup 6](https://jrsoftware.org/isdl.php) and install the Python dependencies
and PyInstaller into your build environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-windows-py312.lock
.\build-release.ps1 -Version 0.2.0-rc.4
```

Run these commands in PowerShell from the project root. If script execution is blocked,
use `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build-release.ps1 -Version 0.2.0-rc.4`.
The script builds all four editions without console windows, then compiles their installers.
Executables and `*-setup.exe` installers are written to `dist`. Generated specs and Inno Setup
definitions go under `build/local-release`, leaving existing root-level specs untouched.
The script downloads missing pinned model assets, verifies their SHA-256 hashes,
exports dependency versions and discovered licence files, and smoke-tests each EXE
without starting tracking or clicking. Frozen HeadMouse smoke tests also verify and load
both bundled OpenSeeFace models using ONNX Runtime without downloading them.
It also writes checksums and a notices ZIP.

By default, the script uses `.venv\Scripts\python.exe` if present, otherwise `python` on PATH.
Use `-Python "C:\path\to\python.exe"` or `-Iscc "C:\path\to\ISCC.exe"` to override the tools.
It does not install Python dependencies. Installers are unsigned. Single-file binary
publication is deferred pending the [LGPL/model review](../THIRD_PARTY_NOTICES.md).

The shared default configuration does not contain a recordings folder. Choose one
in the application when prompted; existing recordings are not moved or deleted.

## GitHub Actions release packages

The release workflow builds only the full OpenHeadMouse application for Windows
x64, Linux x64 and both macOS chip architectures. The local Windows script above
continues to build all four editions.

macOS builds run natively on separate macOS 15 runners: `macos-15` for Apple Silicon
(`arm64`) and `macos-15-intel` for Intel (`x86_64`). Each job verifies the executable
architecture and produces its own executable ZIP, DMG, notices ZIP and checksums so
merged release assets do not overwrite each other. The DMGs contain
`OpenHeadMouse.app`; choose the download matching the Mac's processor. The app bundle
is ad-hoc signed after assembly, but is not Developer ID signed or notarized. The
workflow verifies its signature and smoke-tests the app from the mounted DMG and
the executable extracted from the ZIP. macOS will warn users and require approval in
Privacy & Security.

Non-Windows release builds require a prebuilt SentencePiece wheel rather than
compiling it from source. Compatibility with macOS 14 must still be checked on
each architecture before claiming support.

### Preflight and recovery

Before creating a release tag, run `python main.py --version` in the release
environment and confirm it exactly matches the intended tag without its leading
`v`. Before tagging, run the **Build and Release Executables** workflow manually
on a branch whose tip is the intended commit. A branch run builds and smoke-tests
all four platforms without creating a release, but does not validate the
tag/version match. Do not select a tag for this preflight: a run on a tag can
create a draft release.

If a tagged run fails, inspect the failed job and its annotations before retrying.
For a transient hosted-runner failure such as lost communication, use **Re-run
failed jobs** in GitHub Actions (or `gh run rerun RUN_ID --failed`); this reuses
the successful jobs' artifacts. A retry uses the original tagged commit and
workflow, so code or workflow fixes require a new commit and a new version/tag.
Do not move an existing release tag.

Release artifacts expire after seven days. If any successful platform's artifacts
have expired, rerun all jobs on the original run (`gh run rerun RUN_ID`) rather
than only the failed jobs, subject to GitHub's 30-day rerun limit. The release
job checks that all expected assets are present before creating a draft. Always
inspect the draft, its checksums and the release checklist; a passing build is
not approval to publish.
