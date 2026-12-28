"""Scan everything the next commit would publish for forbidden terms.

Checks staged file contents and paths, and the commit identity. The commit
message is checked by the commit-msg hook. Exits with 1 if anything is found.
"""

import re
import subprocess
import sys
import unicodedata
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TERMS_FILE = REPO / "private" / "forbidden_terms.txt"
EXCEPT = "except:"
BLOCKED_PATHS = ("private/", "CLAUDE.md", ".claude/")


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=REPO, check=True, capture_output=True
    ).stdout


def normalize(text):
    # Unifica caracteres de ancho completo
    return unicodedata.normalize("NFKC", text)


def read_terms():
    lines = (l.strip() for l in TERMS_FILE.read_text(encoding="utf-8").splitlines())
    return [l for l in lines if l and not l.startswith("#")]


@cache
def load_exceptions():
    return [re.compile(l[len(EXCEPT):]) for l in read_terms() if l.startswith(EXCEPT)]


def load_patterns():
    patterns = []
    for line in read_terms():
        if line.startswith(EXCEPT):
            continue
        source = line[3:] if line.startswith("re:") else re.escape(normalize(line))
        patterns.append(re.compile(source, re.IGNORECASE))
    if not patterns:
        sys.exit("BLOCKED: the terms file is empty")
    return patterns


def scan(label, text, patterns):
    hits = []
    for number, line in enumerate(normalize(text).splitlines(), 1):
        allowed = {m.span() for e in load_exceptions() for m in e.finditer(line)}
        for pattern in patterns:
            # Solo se perdona si la coincidencia es exactamente la excepcion
            match = next((m for m in pattern.finditer(line) if m.span() not in allowed), None)
            if match:
                hits.append(f"{label}:{number}: '{match.group(0)}'")
    return hits


def main():
    if not TERMS_FILE.exists():
        sys.exit("BLOCKED: the terms file does not exist")
    patterns = load_patterns()

    names = git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")
    paths = [p for p in names.decode("utf-8").split("\0") if p]

    problems = []
    for path in paths:
        if any(path == b or path.startswith(b) for b in BLOCKED_PATHS):
            problems.append(f"{path}: must never be committed")
        problems += scan(f"path {path}", path, patterns)
        data = git("show", f":{path}")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        # Un binario no se puede revisar por texto
        if text is None or "\0" in text:
            problems.append(f"{path}: binary file, needs a manual review")
            continue
        problems += scan(path, text, patterns)

    for role in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        problems += scan(role, git("var", role).decode("utf-8"), patterns)

    if problems:
        print("BLOCKED")
        print("\n".join(problems))
        sys.exit(1)
    print(f"CLEAN: {len(paths)} files and identity, {len(patterns)} patterns")


if __name__ == "__main__":
    main()
