#!/usr/bin/env python3
"""Read-only search for original AEVRIX repositories and build archives."""
import argparse
import json
import os
import re
from pathlib import Path

MATCH = re.compile(r"aeverix|aevrix", re.I)
SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv"}
SUFFIX = (".zip", ".tar", ".tar.gz", ".tgz", ".bundle", ".exe", ".msi", ".deb", ".wasm")

def contains_marker(path):
    try:
        with path.open("rb") as f:
            return bool(MATCH.search(f.read(65536).decode("utf-8", "replace")))
    except OSError:
        return False

def repository_marker(base):
    git = base / ".git"
    if git.is_dir():
        return MATCH.search(base.name) or contains_marker(git / "config")
    if git.is_file():
        try:
            with git.open("r", encoding="utf-8") as f:
                line = f.read(4096).strip()
            if line.startswith("gitdir: "):
                gd = (base / line[8:]).resolve()
                common = gd / "commondir"
                if common.is_file():
                    with common.open("r", encoding="utf-8") as f:
                        gd = (gd / f.read(4096).strip()).resolve()
                return MATCH.search(base.name) or contains_marker(gd / "config")
        except (OSError, UnicodeError, RuntimeError):
            pass
    return False

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    found = set()
    errors = []
    for root in args.roots:
        if not root.is_dir():
            errors.append({"path": str(root), "error": "not a directory"})
            continue
        for folder, dirs, files in os.walk(root, followlinks=False,
                                          onerror=lambda e: errors.append({"path": e.filename, "error": str(e)})):
            base = Path(folder)
            if repository_marker(base):
                found.add(("git_worktree", str(base)))
            if "HEAD" in files and "objects" in dirs and "config" in files:
                if MATCH.search(base.name) or contains_marker(base / "config"):
                    found.add(("git_bare_candidate", str(base)))
            if "go.mod" in files and contains_marker(base / "go.mod"):
                found.add(("go_module_candidate", str(base)))
            for name in files:
                if MATCH.search(name) and name.lower().endswith(SUFFIX):
                    found.add(("archive_or_binary_candidate", str(base / name)))
            dirs[:] = [d for d in dirs if d not in SKIP and not (base / d).is_symlink()]
    print(json.dumps({"candidates": [{"type": t, "path": p} for t, p in sorted(found)],
                      "errors": errors}, indent=2, ensure_ascii=False))
    return 0 if not errors else 2

if __name__ == "__main__":
    raise SystemExit(main())
