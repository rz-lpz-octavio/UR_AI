"""Check the URSim link: power on, move and read the motion back.

Powers on and releases the brakes through the Dashboard, sends two movej programs
to the Secondary interface and confirms each change in actual_q through RTDE.
"""

import math
import socket
import sys
import time

import rtde.rtde as rtde

HOST = "127.0.0.1"
DASHBOARD_PORT = 29999
SECONDARY_PORT = 30002
RTDE_PORT = 30004

# Dos poses, para que siempre haya movimiento que medir
TARGETS_DEG = [
    [20, -80, 80, -90, -90, 0],
    [0, -90, 90, -90, -90, 0],
]
JOINT_ACCEL = 0.8
JOINT_SPEED = 0.6
TOLERANCE_RAD = 0.001
MIN_MOVE_RAD = 0.01
TIMEOUT_S = 40

OUTPUTS = [
    "timestamp", "actual_q", "actual_TCP_pose",
    "robot_mode", "safety_status", "runtime_state",
]
MODE_RUNNING = 7
SAFETY_NORMAL = 1
RUNTIME_PLAYING = 2


class Dashboard:
    def __init__(self):
        self.sock = socket.create_connection((HOST, DASHBOARD_PORT), 5)
        self.file = self.sock.makefile("rw", newline="\n")
        self.file.readline()

    def ask(self, command):
        self.file.write(command + "\n")
        self.file.flush()
        reply = self.file.readline().strip()
        print(f"  dashboard: {command} -> {reply}")
        return reply


def read_state(con):
    state = con.receive()
    if state is None:
        sys.exit("FAIL: RTDE connection lost")
    return state


def wait_for(con, condition, what):
    end = time.monotonic() + TIMEOUT_S
    while time.monotonic() < end:
        state = read_state(con)
        if condition(state):
            return state
    sys.exit(f"FAIL: timeout waiting for {what}")


def degrees(q):
    return [round(math.degrees(v), 2) for v in q]


def check_move(con, target_deg):
    before = read_state(con)
    target = [math.radians(d) for d in target_deg]
    # Un def completo reemplaza lo que este corriendo
    program = (
        "def check_move():\n"
        f"  movej({target}, a={JOINT_ACCEL}, v={JOINT_SPEED})\n"
        "end\n"
    )
    # El socket queda abierto hasta que el programa arranca
    with socket.create_connection((HOST, SECONDARY_PORT), 5) as s:
        s.sendall(program.encode("utf-8"))
        wait_for(con, lambda x: x.runtime_state == RUNTIME_PLAYING, "program start")
    after = wait_for(
        con, lambda x: x.runtime_state != RUNTIME_PLAYING, "program end"
    )

    moved = max(abs(a - b) for a, b in zip(after.actual_q, before.actual_q))
    error = max(abs(a - t) for a, t in zip(after.actual_q, target))
    print(f"  actual_q before: {degrees(before.actual_q)}")
    print(f"  actual_q after:  {degrees(after.actual_q)}")
    print(f"  tcp pose after:  {[round(v, 4) for v in after.actual_TCP_pose]}")
    print(f"  moved {moved:.4f} rad, error {error:.6f} rad, "
          f"{after.timestamp - before.timestamp:.2f} s")

    if after.safety_status != SAFETY_NORMAL:
        sys.exit(f"FAIL: safety status {after.safety_status}")
    if moved < MIN_MOVE_RAD:
        sys.exit("FAIL: the robot did not move")
    if error > TOLERANCE_RAD:
        sys.exit("FAIL: the target was not reached")


def main():
    dashboard = Dashboard()
    dashboard.ask("PolyscopeVersion")
    dashboard.ask("get robot model")
    if dashboard.ask("is in remote control") != "true":
        sys.exit("FAIL: the robot is not in Remote Control")

    con = rtde.RTDE(HOST, RTDE_PORT)
    con.connect()
    if not con.send_output_setup(OUTPUTS, frequency=125) or not con.send_start():
        sys.exit("FAIL: RTDE setup rejected")

    if read_state(con).robot_mode != MODE_RUNNING:
        dashboard.ask("power on")
        dashboard.ask("brake release")
    wait_for(con, lambda s: s.robot_mode == MODE_RUNNING, "robot mode RUNNING")

    for target_deg in TARGETS_DEG:
        check_move(con, target_deg)

    con.send_pause()
    con.disconnect()
    dashboard.ask("robotmode")
    dashboard.ask("safetystatus")
    print("PASS")


if __name__ == "__main__":
    main()
