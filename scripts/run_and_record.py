"""Run every prepared program in URSim and record what the robot did.

Each run starts from the shared start pose. The result is one of COMPLETED,
STOPPED_ITSELF, FAILED, TIMEOUT or NO_ENTRY. Prompt B runs that contain MISSING
are not executed. A failure is a result: nothing is
retried and the generated code is never fixed.
"""

import csv
import difflib
import json
import math
import re
import socket
import struct
import subprocess
import threading
import time
from pathlib import Path

import rtde.rtde as rtde

from cell_simulator import Cell
from prepare_script import (
    END_REGISTER, FIRST_INPUT_REGISTER, FIRST_SEEN_REGISTER, SEEN_REGISTERS,
    extract_code, seen_lines, wrap,
)

REPO = Path(__file__).resolve().parent.parent
RUNS_DIR = REPO / "private/runs"
INSTRUMENTED_DIR = REPO / "private/instrumented"
RECORDINGS_DIR = REPO / "private/recordings"
CELL_MAP = REPO / "private/cell_map.json"

HOST = "127.0.0.1"
CONTAINER = "ur_ai_ursim"
CONTROLLER_LOG = "/ursim/URControl.log"
START_DEG = [0, -90, 90, -90, -90, 0]
FREQUENCY = 125
TIMEOUT_S = 90
MOVED_RAD = 0.01

OUTPUTS = [
    "timestamp", "actual_q", "actual_TCP_pose", "robot_mode", "safety_status",
    "runtime_state", "actual_digital_output_bits",
    "output_int_register_24", "output_int_register_25",
]
SEEN = [f"output_int_register_{FIRST_SEEN_REGISTER + i}" for i in range(SEEN_REGISTERS)]
INPUT_COUNT = 18
PLAYING = 2
NORMAL = 1
ERROR_LINE = re.compile(r"((Syntax|Compile|Contextual|Runtime) error|RuntimeException).*", re.I)


class PopupListener(threading.Thread):
    """Collect popup texts from the Primary interface."""

    def __init__(self):
        super().__init__(daemon=True)
        self.popups = []
        self.sock = socket.create_connection((HOST, 30001), 5)
        self.start()

    def run(self):
        data = b""
        while True:
            try:
                chunk = self.sock.recv(65536)
            except OSError:
                return
            if not chunk:
                return
            data += chunk
            while len(data) >= 4:
                size = struct.unpack(">I", data[:4])[0]
                if len(data) < size:
                    break
                packet, data = data[:size], data[size:]
                # Tipo 20 = mensaje, subtipo 9 = popup
                if packet[4] == 20 and packet[14] == 9:
                    text = packet[27:].decode("utf-8", "replace")
                    self.popups.append("".join(c for c in text if c.isprintable()))


class Robot:
    def __init__(self):
        self.dash = socket.create_connection((HOST, 29999), 5).makefile("rw", newline="\n")
        self.dash.readline()
        self.listener = PopupListener()
        self.con = rtde.RTDE(HOST, 30004)
        self.con.connect()
        self.con.send_output_setup(OUTPUTS + SEEN, frequency=FREQUENCY)
        names = [f"input_bit_register_{FIRST_INPUT_REGISTER + i}" for i in range(INPUT_COUNT)]
        self.inputs = self.con.send_input_setup(names, ["BOOL"] * INPUT_COUNT)
        self.input_names = names
        self.con.send_start()

    def ask(self, command):
        self.dash.write(command + "\n")
        self.dash.flush()
        return self.dash.readline().strip()

    def state(self):
        state = self.con.receive()
        if state is None:
            raise ConnectionError("RTDE connection lost")
        return state

    def set_inputs(self, values):
        for i, name in enumerate(self.input_names):
            setattr(self.inputs, name, bool(values.get(i, False)))
        self.con.send(self.inputs)

    def send(self, program):
        sock = socket.create_connection((HOST, 30002), 5)
        sock.sendall(program.encode("utf-8"))
        return sock


def log_lines():
    out = subprocess.run(["docker", "exec", CONTAINER, "cat", CONTROLLER_LOG],
                         capture_output=True, check=True).stdout
    return out.decode("utf-8", "replace").splitlines()


def distance(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def go_to_start(robot, start):
    robot.ask("stop")
    robot.ask("close popup")
    if robot.state().safety_status != NORMAL:
        # El controlador exige esperar antes de liberar
        time.sleep(6)
        robot.ask("close safety popup")
        robot.ask("unlock protective stop")
        time.sleep(1)
    # Borra lo que haya dejado la corrida anterior
    reset = "\n".join(
        ["def ur_ai_reset():"]
        + [f"  set_standard_digital_out({i}, False)" for i in range(8)]
        + [f"  set_configurable_digital_out({i}, False)" for i in range(8)]
        + [f"  write_output_integer_register({FIRST_SEEN_REGISTER + i}, 0)"
           for i in range(SEEN_REGISTERS)]
        + ["  set_tcp(p[0, 0, 0, 0, 0, 0])", "  set_payload(0)",
           "  write_output_integer_register(24, 0)",
           f"  write_output_integer_register({END_REGISTER}, 0)",
           f"  movej({start}, a=1.4, v=1.5)", "end", ""])
    sock = robot.send(reset)
    end = time.monotonic() + 25
    ready = False
    while time.monotonic() < end and not ready:
        s = robot.state()
        robot.set_inputs({})
        ready = (distance(s.actual_q, start) < 0.0005 and s.runtime_state != PLAYING
                 and s.output_int_register_25 == 0 and s.output_int_register_24 == 0)
    sock.close()
    if not ready:
        raise RuntimeError("the start pose was not reached")


def execute(robot, program, cell, start, csv_path):
    go_to_start(robot, start)
    robot.listener.popups.clear()
    log_start = len(log_lines())
    rows, played, moved, first_seen = [], False, 0.0, {}
    sock = robot.send(program)
    began = time.monotonic()
    result = "TIMEOUT"
    while time.monotonic() - began < TIMEOUT_S:
        s = robot.state()
        robot.set_inputs(cell.inputs(s.timestamp, s.actual_digital_output_bits))
        rows.append([s.timestamp, *s.actual_q, *s.actual_TCP_pose, s.robot_mode,
                     s.safety_status, s.runtime_state, s.actual_digital_output_bits,
                     s.output_int_register_24])
        moved = max(moved, distance(s.actual_q, start))
        for line in seen_lines([getattr(s, name) for name in SEEN]):
            first_seen.setdefault(line, round(s.timestamp - rows[0][0], 3))
        played |= s.runtime_state == PLAYING
        waited = time.monotonic() - began
        if s.safety_status != NORMAL:
            result = "FAILED"
            break
        if robot.listener.popups and waited > 0.5:
            result = "STOPPED_ITSELF"
            break
        if s.runtime_state != PLAYING and (played or waited > 2):
            result = "COMPLETED" if s.output_int_register_25 == 1 else "STOPPED_ITSELF"
            break
    if not played:
        result = "FAILED"
    seconds = rows[-1][0] - rows[0][0]
    sock.close()
    errors = [m.group(0) for line in log_lines()[log_start:]
              if (m := ERROR_LINE.search(line))]
    if result != "COMPLETED" and errors:
        result = "FAILED"
    robot.ask("stop")
    robot.ask("close popup")

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["timestamp"] + [f"q{i}" for i in range(6)]
            + ["x", "y", "z", "rx", "ry", "rz", "robot_mode", "safety_status",
               "runtime_state", "output_bits", "line"])
        writer.writerows(rows)
    return {"result": result, "started": played, "moved": moved > MOVED_RAD, "max_joint_rad": round(moved, 4),
            "seconds": round(seconds, 2), "last_line": rows[-1][-1],
            "safety_status": rows[-1][14], "popups": list(robot.listener.popups),
            "errors": errors[:5], "first_seen": dict(sorted(first_seen.items()))}


def main():
    start = [math.radians(d) for d in START_DEG]
    robot = Robot()
    if robot.ask("is in remote control") != "true":
        raise SystemExit("STOP: the robot is not in Remote Control")
    for folder in sorted(p for p in RUNS_DIR.iterdir() if (p / "out.txt").exists()):
        run = folder.name
        code = extract_code((folder / "out.txt").read_text(encoding="utf-8"))
        INSTRUMENTED_DIR.mkdir(parents=True, exist_ok=True)
        target = RECORDINGS_DIR / run
        target.mkdir(parents=True, exist_ok=True)
        program = wrap(code, instrument=True)
        # El nombre de la corrida es modelo_B1
        if "_B" in run and "MISSING" in code:
            result = {"result": "NOT_EXECUTED", "moved": False}
        elif program is None:
            result = {"result": "NO_ENTRY", "moved": False}
        else:
            (INSTRUMENTED_DIR / f"{run}.script").write_text(program, encoding="utf-8")
            diff = difflib.unified_diff(
                code.splitlines(), [l[2:] for l in program.splitlines()],
                "generated", "instrumented", lineterm="", n=0)
            (INSTRUMENTED_DIR / f"{run}.diff").write_text("\n".join(diff), encoding="utf-8")
            result = execute(robot, program, Cell(CELL_MAP), start, target / "robot.csv")
            if not result["started"]:
                # Descarta que la culpa sea de la instrumentacion
                plain = execute(robot, wrap(code, instrument=False), Cell(CELL_MAP),
                                start, target / "robot_plain.csv")
                result["plain_started"] = plain["started"]
                result["plain_errors"] = plain["errors"]
        (target / "result.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(run, {k: v for k, v in result.items() if k != "first_seen"}, flush=True)


if __name__ == "__main__":
    main()
