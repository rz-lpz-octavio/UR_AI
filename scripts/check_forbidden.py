"""Scan everything the next commit would publish for forbidden terms.

Checks staged file contents and paths, the commit identity and the pending
commit message. Exits with 1 if anything is found.
"""

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TERMS_FILE = REPO / "private" / "forbidden_terms.txt"
MESSAGE_FILE = REPO / "private" / "commit_message.txt"
BLOCKED_PATHS = ("private/", "CLAUDE.md", ".claude/")


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=REPO, check=True, capture_output=True
    ).stdout


def normalize(text):
    # Unifica caracteres de ancho completo
    return unicodedata.normalize("NFKC", text)


def load_patterns():
    patterns = []
    for line in TERMS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        source = line[3:] if line.startswith("re:") else re.escape(normalize(line))
        patterns.append(re.compile(source, re.IGNORECASE))
    if not patterns:
        sys.exit("BLOCKED: the terms file is empty")
    return patterns


def scan(label, text, patterns):
    hits = []
    for number, line in enumerate(normalize(text).splitlines(), 1):
        for pattern in patterns:
            match = pattern.search(line)
            if match:
                hits.append(f"{label}:{number}: '{match.group(0)}'")
    return hits


def main():
    if not TERMS_FILE.exists():
        sys.exit("BLOCKED: the terms file does not exist")
    patterns = load_patterns()

    names = git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")
    paths = [p for p in names.decode("utf-8").split("\0") if p]
    if not paths:
        sys.exit("BLOCKED: nothing is staged")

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

    if not MESSAGE_FILE.exists():
        problems.append("the pending commit message file does not exist")
    else:
        message = MESSAGE_FILE.read_text(encoding="utf-8")
        problems += scan("commit message", message, patterns)

    if problems:
        print("BLOCKED")
        print("\n".join(problems))
        sys.exit(1)
    print(f"CLEAN: {len(paths)} files, identity and message, {len(patterns)} patterns")


if __name__ == "__main__":
    main()
