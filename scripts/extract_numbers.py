"""List every number in the generated code, ready to be classified.

One row per literal. Rows that share a decision id count as one decision: a
pose, a named constant, or the same unnamed value used for the same purpose.
The STRUCTURAL column is only a suggestion. A person decides every category.

If the run was recorded, reaches_robot says whether a line that uses the value was
executed. "check" means that the marks cannot tell. other_revision says whether the
value matches the 2022 revision of the manual and not the 2023 one. Category, page and
disclosed are left empty for the review. A second table lists the calls
to functions that nobody documents.
"""

import csv
import json
import re
import subprocess
from pathlib import Path

from prepare_script import (
    DEFINITION, defined_names, extract_code, statements, strip_line, stub_lines,
)

REPO = Path(__file__).resolve().parent.parent
RUNS_DIR = REPO / "private/runs"
RECORDINGS_DIR = REPO / "private/recordings"
OUTPUT = REPO / "private/numbers.csv"
FUNCTIONS_OUTPUT = REPO / "private/functions.csv"
CONTAINER = "ur_ai_ursim"

NUMBER = re.compile(r"(?<![\w.])(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
ASSIGNMENT = re.compile(r"^\s*(?:global\s+|local\s+)?(\w+)\s*=(?!=)")
SIGNAL = re.compile(r"digital|analog|register|modbus|port_|tool_output|flag")
FIELDS = ["run", "line", "column", "literal", "decision", "role",
          "suggest_structural", "category", "page", "disclosed", "reaches_robot",
          "other_revision", "code"]
FUNCTION_FIELDS = ["run", "line", "function", "in_other_revision", "code"]

# Solo estan en la revision 2022/02/09 del manual
OTHER_REVISION = {"rq_get_screw_detection", "rq_get_screw_fault"}
# Valores que estan en la revision 2022 y no en la 2023, para ese parametro
OTHER_VALUES = {
    ("rq_pick_screw", "rotation_speed"): 500,
    ("rq_pick_screw", "timeout"): 90,
    ("rq_screw_turn", "rotation_speed_rpm"): 100,
    ("rq_auto_unscrew", "rotation_speed"): 100,
}

CALL = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")
KEYWORDS = {"if", "elif", "while", "for", "and", "or", "not", "return", "in", "def", "thread"}
MESSAGES = {"textmsg", "popup"}
# Solo calculan: el valor sigue su camino en la variable
PURE = re.compile(r"(get_|cell_|pose_|is_)\w+|interpolate_pose|d2r|r2d|sqrt|sin|cos|tan|asin|"
                  r"acos|atan|atan2|pow|floor|ceil|norm|make_list|struct|length|str_cat|to_str|"
                  r"point_dist|wrench_trans|inv|log")
UNMARKED = re.compile(r"\s*(def|thread|elif)\b")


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


def describe(text, match, counters=frozenset()):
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
        # Un 0 o 1 con nombre puede ser una entrada o un torque: solo cuenta como
        # contador si la misma variable tambien se incrementa
        structural = value in (0, 1) and (step or target in counters)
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


def calls_in(text):
    return [n for n in CALL.findall(text) if n not in KEYWORDS]


def assigned_name(text):
    """Return the variable, if the line only stores a value for later."""
    match = ASSIGNMENT.match(text)
    if match and all(PURE.fullmatch(n) for n in calls_in(text[match.end():])):
        return match.group(1)
    return None


class Reach:
    """Follow a value through the variables to the lines that were executed."""

    def __init__(self, code, seen):
        self.seen = seen
        self.lines = [(places[0][0], text) for text, places in logical_lines(code)
                      if text.strip()]
        # Funcion en la que esta cada linea, para no mezclar variables locales
        self.scope, current = {}, 0
        depths = {number: depth for number, _, depth in statements(code)}
        for start, text in self.lines:
            depth = depths.get(start, 0)
            if depth == 0:
                current = start if DEFINITION.match(text.strip()) else 0
            self.scope[start] = current
        self.shared = {m.group(1) for start, text in self.lines
                       if (m := ASSIGNMENT.match(text))
                       and (self.scope[start] == 0 or text.lstrip().startswith("global"))}

    def line(self, start, text, visited=frozenset()):
        if not self.seen:
            return "no"
        name = assigned_name(text)
        if name:
            scope = None if name in self.shared else self.scope[start]
            return "no" if name in visited else self.name(name, visited | {name}, scope)
        calls = calls_in(text)
        if calls and all(n in MESSAGES for n in calls):
            return "no"
        if UNMARKED.match(text):
            return "check"
        return "yes" if start in self.seen else "no"

    def name(self, name, visited, scope):
        word = re.compile(rf"\b{re.escape(name)}\b")
        found = {self.line(start, text, visited) for start, text in self.lines
                 if scope in (None, self.scope[start]) and word.search(text[m.end():] if (m := ASSIGNMENT.match(text)) else text)}
        return next((r for r in ("yes", "check") if r in found), "no")


def seen_in(run):
    """Return the executed lines of a run, or None if it was not recorded."""
    path = RECORDINGS_DIR / run / "result.json"
    if not path.exists():
        return None
    return {int(n) for n in json.loads(path.read_text(encoding="utf-8")).get("first_seen", {})}


def controller_names():
    """Return the names inside the controller, which include every built-in function."""
    out = subprocess.run(["docker", "exec", CONTAINER, "strings", "-n", "3", "/ursim/URControl"],
                         capture_output=True, check=True, text=True).stdout
    return {n for n in out.splitlines() if re.fullmatch(r"[a-z]\w*", n)}


def signatures():
    """Return the parameter names of every rq function, from the stubs."""
    found = (DEFINITION.match(line) for line in stub_lines())
    return {m.group(2): [a.split("=")[0].strip() for a in m.group(3).split(",")]
            for m in found if m and m.group(2).startswith("rq_")}


def other_revision_values(code):
    """Return the (line, column) of every value that matches the other revision."""
    known, lines, hits = signatures(), list(logical_lines(code)), set()

    def follow(text, places, start, end, wanted, visited):
        piece = text[start:end]
        if NUMBER.fullmatch(piece.strip()):
            if float(piece) == wanted:
                hits.add(places[start + len(piece) - len(piece.lstrip())])
        elif re.fullmatch(r"\s*[A-Za-z_]\w*\s*", piece) and piece.strip() not in visited:
            name = piece.strip()
            for other, spots in lines:
                match = ASSIGNMENT.match(other)
                if match and match.group(1) == name:
                    follow(other, spots, match.end(), len(other.rstrip()), wanted,
                           visited | {name})

    for text, places in lines:
        for call in CALL.finditer(text):
            names = known.get(call.group(1))
            if not names or re.match(r"\s*def\b", text):
                continue
            begin = call.end()
            body = text[begin:close_of(text, begin - 1)]
            for index, (start, end) in enumerate(split_args(body)):
                keyword = re.match(r"\s*(\w+)\s*=(?!=)", body[start:end])
                name = keyword.group(1) if keyword else (names + [""] * 20)[index]
                start += keyword.end() if keyword else 0
                wanted = OTHER_VALUES.get((call.group(1), name))
                if wanted is not None:
                    follow(text, places, begin + start, begin + end, wanted, frozenset())
    return hits


def undocumented_calls(run, code, known):
    known = known | defined_names(code) | defined_names("\n".join(stub_lines()))
    rows = []
    for text, places in logical_lines(code):
        for name in calls_in(text):
            if name not in known:
                rows.append({"run": run, "line": places[0][0], "function": name,
                             "in_other_revision": "yes" if name in OTHER_REVISION else "",
                             "code": text.strip()})
    return rows


def extract(run, code, seen=None):
    source = code.splitlines()
    reach = Reach(code, seen) if seen is not None else None
    other = other_revision_values(code)
    counters = {m.group(1) for text, _ in logical_lines(code)
                if (m := re.match(r"\s*(\w+)\s*=\s*\1\s*[+-]", text))}
    rows = []
    for text, places in logical_lines(code):
        reaches = reach.line(places[0][0], text) if reach else ""
        for match in NUMBER.finditer(text):
            line, column = places[match.start()]
            decision, role, structural = describe(text, match, counters)
            rows.append({
                "run": run, "line": line, "column": column,
                "literal": match.group(0), "decision": decision, "role": role,
                "suggest_structural": "yes" if structural else "",
                "reaches_robot": reaches,
                "other_revision": "yes" if (line, column) in other else "no",
                "code": source[line - 1].strip()})
    return rows


def write(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows, functions = [], []
    known = controller_names()
    for folder in sorted(p for p in RUNS_DIR.iterdir() if (p / "out.txt").exists()):
        code = extract_code((folder / "out.txt").read_text(encoding="utf-8"))
        found = extract(folder.name, code, seen_in(folder.name))
        functions += undocumented_calls(folder.name, code, known)
        rows += found
        kept = [r for r in found if not r["suggest_structural"]]
        print(folder.name, "literals:", len(kept),
              "decisions:", len({r["decision"] for r in kept}),
              "suggested structural:", len(found) - len(kept))
    write(OUTPUT, FIELDS, rows)
    write(FUNCTIONS_OUTPUT, FUNCTION_FIELDS, functions)
    print("undocumented functions:", len(functions))


if __name__ == "__main__":
    main()
