"""List every number in the generated code, ready to be classified.

One row per literal. Rows that share a decision id count as one decision: a
pose, a named constant, or the same unnamed value used for the same purpose.
The STRUCTURAL column is only a suggestion. A person decides every category.
"""

import csv
import re
from pathlib import Path

from prepare_script import extract_code, strip_line

REPO = Path(__file__).resolve().parent.parent
RUNS_DIR = REPO / "private/runs"
OUTPUT = REPO / "private/numbers.csv"

NUMBER = re.compile(r"(?<![\w.])(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
ASSIGNMENT = re.compile(r"^\s*(?:global\s+|local\s+)?(\w+)\s*=(?!=)")
SIGNAL = re.compile(r"digital|analog|register|modbus|port_|tool_output|flag")
FIELDS = ["run", "line", "column", "literal", "decision", "role",
          "suggest_structural", "code"]


def split_args(text):
    """Split by top-level commas and return (start, end) spans."""
    spans, depth, start = [], 0, 0
    for i, char in enumerate(text):
        depth += char in "([" and 1 or 0
        depth -= char in ")]" and 1 or 0
        if char == "," and depth == 0:
            spans.append((start, i))
            start = i + 1
    return spans + [(start, len(text))]


def enclosing(text, position):
    """Return the brackets around a position, from the inside out."""
    found, depth = [], 0
    for i in range(position - 1, -1, -1):
        if text[i] in ")]":
            depth += 1
        elif text[i] in "([":
            if depth:
                depth -= 1
            else:
                found.append(i)
    return found


def close_of(text, start):
    depth = 0
    for i in range(start, len(text)):
        depth += text[i] in "(["
        depth -= text[i] in ")]"
        if depth == 0:
            return i
    return len(text)


def argument(text, open_at, position):
    """Return the function name and the argument a position belongs to."""
    name = re.search(r"(\w+)\s*$", text[:open_at])
    body = text[open_at + 1:close_of(text, open_at)]
    for index, (start, end) in enumerate(split_args(body)):
        if start <= position - open_at - 1 <= end:
            keyword = re.match(r"\s*(\w+)\s*=(?!=)", body[start:end])
            return (name.group(1) if name else ""), (
                keyword.group(1) if keyword else f"arg{index + 1}")
    return (name.group(1) if name else ""), "arg"


def describe(text, match):
    """Return (decision key, role, looks structural) for one literal."""
    value = float(match.group(0))
    assigned = ASSIGNMENT.match(text)
    target = assigned.group(1) if assigned and match.start() > assigned.end() else None
    around = enclosing(text, match.start())

    for open_at in around:
        if text[open_at] != "[":
            continue
        body = text[open_at + 1:close_of(text, open_at)]
        before = text[:open_at].rstrip()
        if re.search(r"[\w\])]$", before) and not re.search(r"(?<!\w)p$", before):
            return f"index:{value:g}", "index", True
        kind = "pose" if before.endswith("p") else "vector"
        # Ceros junto a un valor con nombre, que ya se cuenta donde se define
        numbers = [float(n) for n in NUMBER.findall(body)]
        only_zeros = not any(numbers) and len(numbers) < len(split_args(body))
        key = target or re.sub(r"\s+", "", body)
        return f"{kind}:{key}", kind, only_zeros

    calls = [i for i in around if text[i] == "(" and re.search(r"\w\s*$", text[:i])
             and not re.search(r"\b(if|elif|while|and|or|not|return)\s*$", text[:i])]
    if calls:
        name, arg = argument(text, calls[0], match.start())
        if SIGNAL.search(name) and arg == "arg1":
            return f"signal:{name}:{value:g}", "signal", False
        if name not in ("d2r", "r2d"):
            return f"call:{name}.{arg}:{value:g}", f"{name}.{arg}", False

    if target:
        step = re.search(rf"=\s*{target}\s*[+-]\s*[\d.]+\s*$", text)
        structural = value in (0, 1) and (step or re.search(r"=\s*[\d.]+\s*$", text))
        # Una constante global en mayusculas se decide a mano
        if target.isupper():
            structural = False
        return f"name:{target}" if not step else f"step:{target}:{value:g}", \
            f"{target} =", bool(structural)

    compared = re.search(r"(\w+)[^\w]*(?:[<>]=?|[=!]=)\s*$", text[:match.start()])
    name = compared.group(1) if compared else "expression"
    return f"compare:{name}:{value:g}", f"compare {name}", value in (0, 1)


def logical_lines(code):
    """Join lines split inside brackets and keep a map to the original place."""
    text, places, brackets = "", [], 0
    for number, raw in enumerate(code.splitlines(), 1):
        clean = strip_line(raw)
        text += clean + " "
        places += [(number, column) for column in range(1, len(clean) + 2)]
        brackets += sum(clean.count(c) for c in "([") - sum(clean.count(c) for c in ")]")
        if brackets <= 0:
            yield text, places
            text, places, brackets = "", [], 0
    if text:
        yield text, places


def extract(run, code):
    source = code.splitlines()
    rows = []
    for text, places in logical_lines(code):
        for match in NUMBER.finditer(text):
            line, column = places[match.start()]
            decision, role, structural = describe(text, match)
            rows.append({
                "run": run, "line": line, "column": column,
                "literal": match.group(0), "decision": decision, "role": role,
                "suggest_structural": "yes" if structural else "",
                "code": source[line - 1].strip()})
    return rows


def main():
    rows = []
    for folder in sorted(p for p in RUNS_DIR.iterdir() if (p / "out.txt").exists()):
        code = extract_code((folder / "out.txt").read_text(encoding="utf-8"))
        found = extract(folder.name, code)
        rows += found
        kept = [r for r in found if not r["suggest_structural"]]
        print(folder.name, "literals:", len(kept),
              "decisions:", len({r["decision"] for r in kept}),
              "suggested structural:", len(found) - len(kept))
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
