#!/usr/bin/env python3
"""Copy the test's copy of the Radiance checkout into the build's source tree by content: write only the files whose
bytes differ (so ninja rebuilds just those), remove the ones the copy no longer has.

  sync_tree.py SRC DST

Python on purpose: Hyperloom tells whether a test ran its own copy of the checkout (not the operator's checkout) from
the files Python processes open (an audit hook its runner installs through PYTHONPATH), and rsync is not Python. Every
file of the copy is read here, so the patched ones are too, and what gets built is exactly what was read.
Prints the number of files that differed.
"""
import os, sys
from pathlib import Path

SKIP = {".git", "build"}


def files(root: Path):
    for d, dirs, names in os.walk(root):
        rel = Path(d).relative_to(root)
        if rel == Path("."):
            dirs[:] = [x for x in dirs if x not in SKIP]
        for n in names:
            yield rel / n
        for n in dirs:                      # symlinked directories are entries, not walked
            if (Path(d) / n).is_symlink():
                yield rel / n


def main(src: Path, dst: Path) -> int:
    seen, changed = set(), 0
    for rel in files(src):
        seen.add(rel)
        s, t = src / rel, dst / rel
        if s.is_symlink():
            target = os.readlink(s)
            if not (t.is_symlink() and os.readlink(t) == target):
                if t.is_symlink() or t.exists():
                    t.unlink()
                t.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(target, t)
                changed += 1
            continue
        with open(s, "rb") as f:
            data = f.read()
        try:
            if not t.is_symlink():
                with open(t, "rb") as f:
                    if f.read() == data:
                        continue
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            pass
        if t.is_symlink():
            t.unlink()
        t.parent.mkdir(parents=True, exist_ok=True)
        with open(t, "wb") as f:
            f.write(data)
        os.chmod(t, s.stat().st_mode & 0o777)
        changed += 1
    for rel in list(files(dst)):
        if rel not in seen and not (dst / rel).is_dir():
            (dst / rel).unlink()
            changed += 1
    return changed


if __name__ == "__main__":
    print(main(Path(sys.argv[1]), Path(sys.argv[2])))
