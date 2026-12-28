"""Scan the whole git history and every tracked file for forbidden terms.

Covers file contents, paths, messages and identities of every commit on every
branch. Prints who wrote the commits and which files would be published.
Exits with 1 if anything is found.
"""

import sys

from check_forbidden import BLOCKED_PATHS, git, load_patterns, scan

MESSAGE_TERMS = ("claude", "anthropic", "co-authored-by")


def check_content(label, path, data, patterns):
    problems = scan(f"{label} path", path, patterns)
    if path.startswith(BLOCKED_PATHS):
        problems.append(f"{label}: must never be committed")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        return problems + [f"{label}: binary file, needs a manual review"]
    return problems + scan(label, text, patterns)


def main():
    patterns = load_patterns()
    problems, seen, authors = [], set(), {}
    commits = git("rev-list", "--all").decode().split()
    for commit in commits:
        short = commit[:7]
        fields = git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", commit)
        author, committer, message = fields.decode("utf-8").split("\n", 2)
        for person in {author, committer}:
            authors[person] = authors.get(person, 0) + 1
            problems += scan(f"{short} identity", person, patterns)
        problems += scan(f"{short} message", message, patterns)
        problems += [f"{short} message: '{term}'" for term in MESSAGE_TERMS
                     if term in message.lower()]
        for entry in git("ls-tree", "-r", "-z", commit).decode("utf-8").split("\0"):
            if not entry:
                continue
            info, path = entry.split("\t", 1)
            blob = info.split()[2]
            # Cada version de un archivo se revisa una sola vez
            if (blob, path) not in seen:
                seen.add((blob, path))
                problems += check_content(
                    f"{short}:{path}", path, git("cat-file", "blob", blob), patterns)

    files = [f for f in git("ls-files", "-z").decode("utf-8").split("\0") if f]
    for path in files:
        problems += check_content(f"index:{path}", path, git("show", f":{path}"), patterns)

    print("Identities:", *(f"  {n} commits  {who}" for who, n in authors.items()), sep="\n")
    print("Files to publish:", *(f"  {f}" for f in files), sep="\n")
    if problems:
        print("BLOCKED", *problems, sep="\n")
        sys.exit(1)
    print(f"CLEAN: {len(commits)} commits, {len(seen)} file versions, "
          f"{len(files)} files, {len(patterns)} patterns")


if __name__ == "__main__":
    main()
