# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#     "jupyterlab>=4",
#     "pandas",
#     "pytz",            # older course pickles need it; pandas 3 no longer installs it
#     "numpy",
#     "openpyxl",
#     "matplotlib",
#     "seaborn",
#     "scikit-learn",
#     "statsmodels",
#     "nltk",
#     "langdetect",
#     "lime",
#     "shap",
#     "ollama",
#     "truststore",
#     "certifi",
# ]
# ///
"""
Digital Analytics course helper for students.

    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py          # sync + open JupyterLab
    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py sync     # only get latest material
    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py lab      # only open JupyterLab

Sync rules (your work is never overwritten):
  * new files from the course are added
  * files you have NOT changed are updated to the latest version
  * files you HAVE changed are kept; the new course version is saved next to
    them as  <name>_NEW.<ext>  so you can compare
Only files that changed since your last sync are downloaded.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

# Use the computer's own certificate store for HTTPS. Without this, Python
# from python.org on a Mac fails with CERTIFICATE_VERIFY_FAILED.
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    try:
        import os, certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:
        pass

# ---- Instructor settings ---------------------------------------------------
REPO = "mb522t5jp7-ui/da-uva-course-website"   # GitHub owner/name
BRANCH = "main"
# Top-level folders that are NOT course material (website machinery).
SKIP_TOP = {"_extensions", "_filters", "_site", ".github", ".quarto", ".claude"}
EXCLUDE = [                                     # never sent to students
    "*.qmd", ".DS_Store", "*/.ipynb_checkpoints/*", "*.quarto_ipynb",
]
SOLUTION = re.compile(r"sol(ved|ution)", re.IGNORECASE)
DEFAULT_DIR = Path.home() / "DA-course"
# ----------------------------------------------------------------------------

MANIFEST = ".course-sync.json"
UA = {"User-Agent": "da-course-sync"}


def blob_sha(data: bytes) -> str:
    """Git's blob hash, so local files can be compared with GitHub's file list."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def wanted(rel: str) -> bool:
    if "/" not in rel:
        return False                                  # top-level files are site files
    top, name = rel.split("/", 1)[0], rel.rsplit("/", 1)[-1]
    if top in SKIP_TOP or top.startswith((".", "_")):
        return False
    if name.endswith(".ipynb") and SOLUTION.search(name):
        return False
    return not any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in EXCLUDE)


def http_get(url: str, timeout: int = 300) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


Remote = dict[str, tuple[str, Callable[[], bytes]]]   # path -> (blob sha, fetch)


def remote_from_github() -> Remote:
    """File list with hashes from GitHub; contents are fetched only when needed."""
    api = f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1"
    tree = json.loads(http_get(api, 60))
    raw = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/"
    out: Remote = {}
    for item in tree.get("tree", []):
        if item["type"] == "blob" and wanted(item["path"]):
            url = raw + urllib.parse.quote(item["path"])
            out[item["path"]] = (item["sha"], lambda u=url: http_get(u))
    return out


def remote_from_zip(raw: bytes) -> Remote:
    out: Remote = {}
    z = zipfile.ZipFile(io.BytesIO(raw))
    for info in z.infolist():
        rel = info.filename.split("/", 1)[-1]          # strip "<repo>-<branch>/"
        if not info.is_dir() and wanted(rel):
            data = z.read(info)
            out[rel] = (blob_sha(data), lambda d=data: d)
    return out


def remote_from_dir(root: Path) -> Remote:
    out: Remote = {}
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and wanted(rel):
            data = p.read_bytes()
            out[rel] = (blob_sha(data), lambda d=data: d)
    return out


def load_remote(source: str | None) -> Remote:
    if source and Path(source).is_dir():
        return remote_from_dir(Path(source))
    if source and Path(source).is_file():
        return remote_from_zip(Path(source).read_bytes())
    if source:
        return remote_from_zip(http_get(source))
    try:
        return remote_from_github()
    except urllib.error.HTTPError as e:                # e.g. API rate limit: fall back
        print(f"(GitHub file list unavailable: {e.code}; downloading full archive instead)")
        url = f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
        return remote_from_zip(http_get(url))


def sync(dest: Path, source: str | None, only: str | None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = dest / MANIFEST
    manifest: dict[str, str] = (
        json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    )
    print("Checking for new course material …")
    remote = load_remote(source)
    if only:
        remote = {k: v for k, v in remote.items() if k.startswith(only.rstrip("/") + "/")}
    if not remote:
        sys.exit("No course files found. Check REPO/BRANCH in course.py (or --only).")

    added, updated, kept, same = [], [], [], 0
    try:
        for rel, (sha, fetch) in sorted(remote.items()):
            target = dest / rel
            delivered = manifest.get(rel)
            if not target.exists():
                print(f"  ↓ {rel}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(fetch())
                added.append(rel)
            else:
                local = blob_sha(target.read_bytes())
                if local == sha:
                    same += 1
                elif local == delivered:                   # untouched by student
                    print(f"  ↓ {rel}")
                    target.write_bytes(fetch())
                    updated.append(rel)
                elif delivered != sha:                     # student edited + course changed
                    print(f"  ↓ {rel} (as _NEW)")
                    target.with_name(f"{target.stem}_NEW{target.suffix}").write_bytes(fetch())
                    kept.append(rel)
                else:                                      # student edited, nothing new
                    same += 1
            manifest[rel] = sha                            # last course version delivered
    finally:
        manifest_path.write_text(json.dumps(manifest, indent=1))

    print(f"\nCourse folder: {dest}")
    for rel in kept:
        print(f"  Kept your version of {rel} (latest course version saved as *_NEW)")
    print(f"{len(added)} added, {len(updated)} updated, {len(kept)} kept, {same} already up to date.")


def lab(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    print(f"\nOpening JupyterLab in {dest} … (press Ctrl+C here to stop it)")
    subprocess.run([sys.executable, "-m", "jupyterlab", f"--notebook-dir={dest}"])


def main() -> None:
    ap = argparse.ArgumentParser(description="Digital Analytics course helper")
    ap.add_argument("command", nargs="?", default="start",
                    choices=["start", "sync", "lab"],
                    help="start = sync + lab (default)")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR,
                    help=f"course folder (default: {DEFAULT_DIR})")
    ap.add_argument("--only", help="only sync one folder, e.g. --only 3_DA3")
    ap.add_argument("--source", help=argparse.SUPPRESS)   # local folder/zip for testing
    args = ap.parse_args()

    if args.command in ("start", "sync"):
        sync(args.dir.expanduser(), args.source, args.only)
    if args.command in ("start", "lab"):
        lab(args.dir.expanduser())


if __name__ == "__main__":
    main()
