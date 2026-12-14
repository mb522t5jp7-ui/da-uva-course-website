# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "jupyterlab>=4",
#     "pandas",
#     "matplotlib",
# ]
# ///
"""
Course helper for students.

    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py          # sync + open JupyterLab
    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py sync     # only get latest material
    uv run https://mb522t5jp7-ui.github.io/da-uva-course-website/course.py lab      # only open JupyterLab

Sync rules (your work is never overwritten):
  * new files from the course are added
  * files you have NOT changed are updated to the latest version
  * files you HAVE changed are kept; the new course version is saved next to
    them as  <name>_NEW.<ext>  so you can compare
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
import urllib.request
import zipfile
from pathlib import Path

# ---- Instructor settings ---------------------------------------------------
REPO = "mb522t5jp7-ui/da-uva-course-website"        # GitHub owner/name
BRANCH = "main"
CONTENT_DIR_PATTERN = r"^\d+_"              # top-level folders with course weeks, e.g. 1_DA1
EXCLUDE = [                                 # never sent to students
    "*_SOLVED.ipynb", "*_Solved.ipynb",
    "*.qmd", ".DS_Store", "*/.ipynb_checkpoints/*",
]
DEFAULT_DIR = Path.home() / "DA-course"
# ----------------------------------------------------------------------------

MANIFEST = ".course-sync.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def excluded(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in EXCLUDE)


def wanted(rel: str) -> bool:
    top = rel.split("/", 1)[0]
    return "/" in rel and re.match(CONTENT_DIR_PATTERN, top) is not None and not excluded(rel)


def load_course_files(source: str | None) -> dict[str, bytes]:
    """Return {relative path: bytes} for every course file in the source."""
    if source and Path(source).is_dir():           # local folder (for testing)
        root = Path(source)
        return {
            p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*")
            if p.is_file() and wanted(p.relative_to(root).as_posix())
        }

    if source and Path(source).is_file():          # local zip
        raw = Path(source).read_bytes()
    else:                                          # GitHub (default) or URL
        url = source or f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
        print(f"Downloading latest course material from {url} …")
        with urllib.request.urlopen(url, timeout=120) as r:
            raw = r.read()

    files: dict[str, bytes] = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = info.filename.split("/", 1)[-1]   # strip "<repo>-<branch>/"
            if wanted(rel):
                files[rel] = z.read(info)
    return files


def sync(dest: Path, source: str | None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = dest / MANIFEST
    manifest: dict[str, str] = (
        json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    )
    files = load_course_files(source)
    if not files:
        sys.exit("No course files found. Check REPO/BRANCH in course.py.")

    added, updated, kept, same = [], [], [], 0
    for rel, data in sorted(files.items()):
        target = dest / rel
        new_hash = sha(data)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            added.append(rel)
        else:
            local_hash = sha(target.read_bytes())
            if local_hash == new_hash:
                same += 1
            elif manifest.get(rel) == local_hash:          # untouched by student
                target.write_bytes(data)
                updated.append(rel)
            else:                                           # student changed it
                if manifest.get(rel) != new_hash:           # and course changed too
                    new_copy = target.with_name(f"{target.stem}_NEW{target.suffix}")
                    new_copy.write_bytes(data)
                    kept.append(rel)
        manifest[rel] = new_hash          # last course version we delivered

    manifest_path.write_text(json.dumps(manifest, indent=1))

    print(f"\nCourse folder: {dest}")
    for label, items in (("Added", added), ("Updated", updated)):
        for rel in items:
            print(f"  {label:8} {rel}")
    for rel in kept:
        print(f"  Kept     {rel}  (you edited it; latest version saved as *_NEW)")
    print(f"\n{len(added)} added, {len(updated)} updated, {len(kept)} kept, {same} already up to date.")


def lab(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    print(f"Opening JupyterLab in {dest} … (press Ctrl+C here to stop it)")
    subprocess.run([sys.executable, "-m", "jupyterlab", f"--notebook-dir={dest}"])


def main() -> None:
    ap = argparse.ArgumentParser(description="Digital Analytics course helper")
    ap.add_argument("command", nargs="?", default="start",
                    choices=["start", "sync", "lab"],
                    help="start = sync + lab (default)")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR,
                    help=f"course folder (default: {DEFAULT_DIR})")
    ap.add_argument("--source", help=argparse.SUPPRESS)  # local folder/zip for testing
    args = ap.parse_args()

    if args.command in ("start", "sync"):
        sync(args.dir.expanduser(), args.source)
    if args.command in ("start", "lab"):
        lab(args.dir.expanduser())


if __name__ == "__main__":
    main()
