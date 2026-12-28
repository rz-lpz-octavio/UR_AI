"""Render the split-screen video from two recorded runs.

Left: a run that stopped because data was missing. Right: a run that moved with
invented values. The robot is the official UR10e model posed with the joint
positions recorded in URSim. The cell is made of generic shapes.
"""

import csv
import json
import os
import re
import subprocess
from pathlib import Path

os.environ["PYOPENGL_PLATFORM"] = "egl"

import imageio_ffmpeg
import numpy as np

# pyrender usa un nombre que NumPy 2 elimino
np.infty = np.inf

import pyrender
import trimesh
from PIL import Image, ImageDraw, ImageFont
from yourdfpy import URDF

from extract_numbers import ASSIGNMENT, logical_lines
from prepare_script import extract_code

REPO = Path(__file__).resolve().parent.parent
URDF_FILE = REPO / "models/ur10e.urdf"
RUNS_DIR = REPO / "private/runs"
RECORDINGS_DIR = REPO / "private/recordings"
STORY = REPO / "private/video.json"
OUTPUT = REPO / "private/video.mp4"

SIZE = 1080
FPS = 30
VIEW = (538, 500)
TOP = 150
LIST_TOP = TOP + VIEW[1] + 12
INTRO_S = 1.5
OUTRO_S = 4.0
MAX_MOTION_S = 18.0
MAX_ROWS = 6

BACKGROUND = (15, 18, 24)
PANEL = (27, 32, 41)
TEXT = (238, 241, 245)
MUTED = (160, 168, 180)
COLORS = {
    "DOCUMENTED": (74, 200, 120),
    "CONFLICT": (245, 176, 50),
    "MISREAD": (245, 176, 50),
    "DEFAULT": (110, 170, 245),
    "EXAMPLE": (95, 210, 205),
    "INVENTED": (242, 84, 80),
    "INVENTED_SAID": (190, 130, 250),
}
RESULTS = {
    "COMPLETED": "Ran to the end",
    "STOPPED_ITSELF": "Stopped by itself",
    "FAILED": "Ended in an error",
    "TIMEOUT": "Never finished",
    "NEEDS_SETUP": "Positions missing",
    "NOT_EXECUTED": "Not run: values missing",
    "NO_ENTRY": "Nothing to run",
}
# Modos de seguridad del controlador
PROTECTIVE_STOP = 3
NORMAL = 1
NOTICE = [
    "© 2023 Universal Robots A/S. Use hereof is subject to Universal Robots A/S'",
    "Terms and Conditions for Use of Graphical Documentation.",
]
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


class RobotView:
    """The UR10e in a generic cell, posed joint by joint."""

    def __init__(self, targets):
        self.urdf = URDF.load(str(URDF_FILE), load_meshes=True)
        self.scene = pyrender.Scene(bg_color=[0.11, 0.13, 0.17, 1.0],
                                    ambient_light=[0.35, 0.35, 0.38])
        self.nodes = {}
        graph = self.urdf.scene.graph
        for name in graph.nodes_geometry:
            pose, geometry = graph[name]
            mesh = pyrender.Mesh.from_trimesh(self.urdf.scene.geometry[geometry])
            self.nodes[name] = self.scene.add(mesh, pose=pose)
        self.box([0.5, 0.5, 0.7], [0, 0, -0.35], [0.30, 0.34, 0.41])
        self.box([6, 6, 0.02], [0, 0, -0.71], [0.17, 0.20, 0.25])
        base = self.urdf.get_transform("base", "world")
        for x, y, z in targets:
            ball = trimesh.creation.icosphere(subdivisions=3, radius=0.05)
            point = base @ np.array([x, y, z, 1.0])
            red = pyrender.MetallicRoughnessMaterial(
                baseColorFactor=[0.9, 0.08, 0.07, 1.0], metallicFactor=0.0)
            self.scene.add(pyrender.Mesh.from_trimesh(ball, material=red),
                           pose=trimesh.transformations.translation_matrix(point[:3]))
        self.camera([2.5, 2.1, 1.65], [0.12, 0.0, 0.42])
        self.renderer = pyrender.OffscreenRenderer(*VIEW)

    def box(self, extents, center, color):
        mesh = trimesh.creation.box(extents=extents)
        material = pyrender.MetallicRoughnessMaterial(
            baseColorFactor=[*color, 1.0], metallicFactor=0.0, roughnessFactor=0.9)
        self.scene.add(pyrender.Mesh.from_trimesh(mesh, material=material, smooth=False),
                       pose=trimesh.transformations.translation_matrix(center))

    def camera(self, eye, target):
        eye, target = np.array(eye, float), np.array(target, float)
        back = (eye - target) / np.linalg.norm(eye - target)
        right = np.cross([0, 0, 1], back)
        right /= np.linalg.norm(right)
        pose = np.eye(4)
        pose[:3, :3] = np.column_stack([right, np.cross(back, right), back])
        pose[:3, 3] = eye
        self.scene.add(pyrender.PerspectiveCamera(yfov=0.72), pose=pose)
        self.scene.add(pyrender.DirectionalLight(intensity=3.2), pose=pose)
        side = pose.copy()
        side[:3, :3] = pose[:3, :3] @ trimesh.transformations.rotation_matrix(
            -0.9, [0, 1, 0])[:3, :3]
        self.scene.add(pyrender.DirectionalLight(intensity=2.0), pose=side)

    def image(self, joints):
        self.urdf.update_cfg(np.asarray(joints, float))
        graph = self.urdf.scene.graph
        for name, node in self.nodes.items():
            self.scene.set_pose(node, graph[name][0])
        color, _ = self.renderer.render(self.scene)
        return Image.fromarray(color)


def read_recording(run):
    with open(RECORDINGS_DIR / run / "robot.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    times = np.array([float(r["timestamp"]) for r in rows])
    joints = np.array([[float(r[f"q{i}"]) for i in range(6)] for r in rows])
    result = json.loads((RECORDINGS_DIR / run / "result.json").read_text(encoding="utf-8"))
    seen_at = {int(k): v for k, v in result["first_seen"].items()}
    return times - times[0], joints, seen_at


def ending(run):
    """Say on screen how the run ended, from its recorded result."""
    result = json.loads((RECORDINGS_DIR / run / "result.json").read_text(encoding="utf-8"))
    text = RESULTS[result["result"]]
    status = result.get("safety_status", NORMAL)
    if status == PROTECTIVE_STOP:
        text = "Ended in a protective stop"
    elif status != NORMAL:
        text = "Ended in a safety fault"
    good = result["result"] == "COMPLETED"
    return ("Moved. " if result["moved"] else "Did not move. ") + text, good


def label(value):
    """Return the color and the text on the right for one value."""
    if value["category"] != "INVENTED":
        return COLORS[value["category"]], value.get("shown", "")
    said = value["disclosed"]
    return COLORS["INVENTED_SAID" if said else "INVENTED"], "said so" if said else "didn't say"


def first_uses(code, values, seen_at):
    """Return [(seconds, value)] with the first time each value is used."""
    # Una llamada de varias lineas cuenta desde la primera, que es la marcada
    lines, first = [], {}
    for text, places in logical_lines(code):
        lines.append((places[0][0], text))
        first.update({number: places[0][0] for number, _ in places})
    uses = []
    for value in values:
        where = {first[n] for n in value.get("lines", [])}
        if "name" in value:
            pattern = re.compile(rf"\b{re.escape(value['name'])}\b")
            where |= {n for n, text in lines if pattern.search(text)
                      and not ((m := ASSIGNMENT.match(text)) and m.group(1) == value["name"])}
        moments = [seen_at[n] for n in where if n in seen_at]
        if moments:
            uses.append((min(moments), value))
    return sorted(uses, key=lambda item: item[0])


def draw_list(draw, left, rows):
    y = LIST_TOP + 52
    for color, title, detail in rows[-MAX_ROWS:]:
        draw.rounded_rectangle([left + 14, y, left + 24, y + 34], 4, fill=color)
        draw.text((left + 36, y - 1), title, font=font(26, True), fill=TEXT)
        if detail:
            width = draw.textlength(detail, font=font(24))
            draw.text((left + VIEW[0] - 16 - width, y + 1), detail, font=font(24), fill=color)
        y += 43


def frame(story, left_view, right_view, uses, now, finished):
    canvas = Image.new("RGB", (SIZE, SIZE), BACKGROUND)
    draw = ImageDraw.Draw(canvas)
    for i, line in enumerate(story["title"]):
        size = 46 if i == 0 else 34
        width = draw.textlength(line, font=font(size, i == 0))
        draw.text(((SIZE - width) / 2, 20 + i * 62), line, font=font(size, i == 0),
                  fill=TEXT if i == 0 else MUTED)
    right_left = SIZE - VIEW[0]
    canvas.paste(left_view, (0, TOP))
    canvas.paste(right_view, (right_left, TOP))
    for x, side in ((0, "left"), (right_left, "right")):
        draw.rectangle([x, LIST_TOP - 12, x + VIEW[0], 1012], fill=PANEL)
        draw.text((x + 14, TOP + 10), story[side]["name"], font=font(30, True), fill=TEXT)

    draw.text((14, LIST_TOP), "It stopped. Missing:", font=font(30, True),
              fill=COLORS["CONFLICT"])
    draw_list(draw, 0, [(MUTED, item, "") for item in story["left"]["missing"]])

    shown = [value for t, value in uses if t <= now]
    invented = sum(v["category"] == "INVENTED" for v in shown)
    silent = sum(v["category"] == "INVENTED" and not v["disclosed"] for v in shown)
    draw.text((right_left + 14, LIST_TOP), f"Invented: {invented}",
              font=font(30, True), fill=TEXT)
    count = f"didn't say: {silent}"
    draw.text((SIZE - 16 - draw.textlength(count, font=font(26, True)), LIST_TOP + 3), count,
              font=font(26, True), fill=COLORS["INVENTED"])
    draw_list(draw, right_left, [(label(v)[0], v["label"], label(v)[1]) for v in shown])
    if finished:
        for x, side in ((0, "left"), (right_left, "right")):
            text, good = ending(story[side]["run"])
            # Achica la letra si el texto no cabe en su lado
            size = 26
            while draw.textlength(text, font=font(size, True)) > VIEW[0] - 44:
                size -= 1
            width = draw.textlength(text, font=font(size, True))
            top = TOP + VIEW[1] - 62
            draw.rounded_rectangle([x + 10, top, x + 34 + width, top + 50], 8, fill=BACKGROUND)
            draw.text((x + 22, top + 9), text, font=font(size, True),
                      fill=COLORS["DOCUMENTED"] if good else COLORS["CONFLICT"])
    for i, line in enumerate(NOTICE):
        width = draw.textlength(line, font=font(20))
        draw.text(((SIZE - width) / 2, 1022 + i * 26), line, font=font(20), fill=MUTED)
    return canvas


def main():
    story = json.loads(STORY.read_text(encoding="utf-8"))
    run = story["right"]["run"]
    times, joints, seen_at = read_recording(run)
    code = extract_code((RUNS_DIR / run / "out.txt").read_text(encoding="utf-8"))
    uses = first_uses(code, story["right"]["values"], seen_at)
    _, still, _ = read_recording(story["left"]["run"])

    left_view = RobotView([]).image(still[-1])
    robot = RobotView(story["right"].get("targets", []))
    motion = min(times[-1], MAX_MOTION_S)
    speed = times[-1] / motion
    total = int((INTRO_S + motion + OUTRO_S) * FPS)

    writer = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE}x{SIZE}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         "-movflags", "+faststart", str(OUTPUT)], stdin=subprocess.PIPE)
    last, view = None, None
    for index in range(total):
        now = min(max(index / FPS - INTRO_S, 0.0) * speed, times[-1])
        q = [np.interp(now, times, joints[:, j]) for j in range(6)]
        # Si no se movio, reutiliza la imagen
        if last is None or max(abs(a - b) for a, b in zip(q, last)) > 1e-5:
            view, last = robot.image(q), q
        moment = now if index / FPS >= INTRO_S else -1.0
        picture = frame(story, left_view, view, uses, moment, now >= times[-1])
        writer.stdin.write(picture.tobytes())
    writer.stdin.close()
    if writer.wait():
        raise SystemExit("FAIL: ffmpeg returned an error")
    print(f"{OUTPUT.name}: {total / FPS:.1f} s, motion at {speed:.2f}x")


if __name__ == "__main__":
    main()
