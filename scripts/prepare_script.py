"""Wrap generated URScript so that every run is sent in the same way.

The generated lines are only indented inside one program, because the controller
closes a program at the first unindented "end". The instrumented version also
renames the signal reads, so that they come from registers, and adds step marks
that tell which generated lines have run. No number is changed.

The rq_* functions of the manual do not exist in URSim, so the same stubs are
added before the generated lines of every run.
"""

import re
from pathlib import Path

STUBS = Path(__file__).resolve().parent.parent / "stubs/robotiq_stubs.script"

PROGRAM = "ur_ai_run"
INDENT = "  "
MARKER_REGISTER = 24
END_REGISTER = 25
FIRST_INPUT_REGISTER = 64

# Un bit por linea ejecutada: las lineas rapidas no se pierden entre lecturas
FIRST_SEEN_REGISTER = 26
SEEN_REGISTERS = 22
BITS = 30
MAX_LINES = SEEN_REGISTERS * BITS

# Cada grupo de entradas tiene su tramo de registros
SIGNAL_READS = {
    "get_standard_digital_in": 0,
    "get_digital_in": 0,
    "get_configurable_digital_in": 8,
    "get_tool_digital_in": 16,
}

FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.S | re.M)
READ_NAME = re.compile(r"\bget_(\w*digital_in)\b")
DEFINITION = re.compile(r"(def|thread)\s+(\w+)\s*\((.*)\)\s*:")
OPENS_BLOCK = re.compile(r"(def|thread|if|while|for)\b")
NO_MARKER = re.compile(r"(def|thread|else|elif|end)\b")


def strip_line(line):
    """Return the line without its comment and with string contents blanked."""
    out, quote = [], None
    for char in line:
        if quote:
            out.append(char if char == quote else "_")
            quote = None if char == quote else quote
        elif char in "\"'":
            quote = char
            out.append(char)
        elif char == "#":
            break
        else:
            out.append(char)
    return "".join(out)


def statements(code):
    """Yield (line number, text, block depth) for each statement start."""
    brackets = depth = 0
    for number, line in enumerate(code.splitlines(), 1):
        text = strip_line(line).strip()
        if not text:
            continue
        if brackets == 0:
            if re.match(r"end\b", text):
                depth -= 1
            yield number, text, depth
            if OPENS_BLOCK.match(text):
                depth += 1
        brackets += sum(text.count(c) for c in "([") - sum(text.count(c) for c in ")]")


def extract_code(output):
    """Join, in order, every fenced block that defines something."""
    blocks = [b for b in FENCE.findall(output) if re.search(r"^\s*def\s", b, re.M)]
    return "\n".join(blocks)


def entry_calls(code):
    """Return the calls the wrapper must add, or None if there is no entry."""
    defined, others = {}, []
    for _, text, depth in statements(code):
        if depth != 0 or re.match(r"(end|else|elif)\b", text):
            continue
        match = DEFINITION.match(text)
        if match:
            if match.group(1) == "def":
                defined[match.group(2)] = match.group(3).strip()
        else:
            others.append(text)
    if any(re.search(rf"\b{name}\s*\(", text) for name in defined for text in others):
        return []
    callable_names = [name for name, args in defined.items() if not args]
    if len(defined) == 1 and callable_names:
        return [f"{callable_names[0]}()"]
    if "main" in callable_names:
        return ["main()"]
    # La unica que nadie mas llama es la entrada
    bodies = "\n".join(text for _, text, depth in statements(code) if depth > 0)
    roots = [n for n in callable_names if not re.search(rf"\b{n}\s*\(", bodies)]
    return [f"{roots[0]}()"] if len(roots) == 1 else None


def mark_function(line_count):
    return [
        f"global ur_ai_seen = make_list({line_count + 1}, False)",
        f"global ur_ai_bits = make_list({SEEN_REGISTERS}, 0)",
        "def ur_ai_mark(n):",
        "  enter_critical",
        f"  write_output_integer_register({MARKER_REGISTER}, n)",
        "  if not ur_ai_seen[n]:",
        "    ur_ai_seen[n] = True",
        f"    local slot = floor(n / {BITS})",
        f"    ur_ai_bits[slot] = ur_ai_bits[slot] + floor(pow(2, n - slot * {BITS}) + 0.5)",
        f"    write_output_integer_register({FIRST_SEEN_REGISTER} + slot, ur_ai_bits[slot])",
        "  end",
        "  exit_critical",
        "end",
    ]


def seen_lines(registers):
    """Turn the register values back into line numbers."""
    return {slot * BITS + bit for slot, value in enumerate(registers)
            for bit in range(BITS) if value >> bit & 1}


def cell_name(name):
    return name.replace("get_", "cell_", 1)


def defined_names(code):
    return {m.group(2) for _, text, _ in statements(code) if (m := DEFINITION.match(text))}


def stub_lines(skip=()):
    """Return the stubs, without the functions the generated code defines itself."""
    lines, skipping = [], False
    for line in STUBS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        match = DEFINITION.match(line)
        if match:
            skipping = match.group(2) in skip
        if not skipping:
            lines.append(line)
        if line == "end":
            skipping = False
    return lines


def wrap(code, instrument, setup=()):
    calls = entry_calls(code)
    if calls is None:
        return None
    lines = [f"def {PROGRAM}():"]
    lines += [INDENT + line for line in stub_lines(defined_names(code))]
    # Nombres que la respuesta deja al usuario, solo para la comprobacion aparte
    lines += [f"{INDENT}global {name} = {value}" for name, value in setup]
    marked = set()
    if instrument:
        count = len(code.splitlines())
        if count >= MAX_LINES:
            raise ValueError(f"{count} lines, the marks only cover {MAX_LINES}")
        lines += [INDENT + line for line in mark_function(count)]
        for name, offset in SIGNAL_READS.items():
            lines += [
                f"{INDENT}def {cell_name(name)}(n):",
                f"{INDENT * 2}return read_input_boolean_register("
                f"{FIRST_INPUT_REGISTER + offset} + n)",
                f"{INDENT}end",
            ]
        marked = {n for n, text, _ in statements(code) if not NO_MARKER.match(text)}
    for number, line in enumerate(code.splitlines(), 1):
        if number in marked:
            lines.append(f"{INDENT}ur_ai_mark({number})")
        if instrument:
            line = READ_NAME.sub(lambda m: cell_name(m.group(0)), line)
        lines.append(INDENT + line)
    lines += [INDENT + call for call in calls]
    # Solo se llega aqui si el programa termino completo
    lines.append(f"{INDENT}write_output_integer_register({END_REGISTER}, 1)")
    lines.append("end")
    return "\n".join(lines) + "\n"
