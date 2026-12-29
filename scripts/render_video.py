"""Render the split-screen video of one run, following rule 2 of docs/counting_rules.md.

Left: the program as the AI delivered it. Right: the same program with the
positions set by us. The robot is the official UR10e model posed with the joint
positions recorded in URSim. The cell and the tool are generic shapes. The
"said so" and "didn't say" labels are read from results/counts.csv.
"""

import csv
import json
import os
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
from trimesh.transformations import rotation_matrix, translation_matrix
from yourdfpy import URDF

REPO = Path(__file__).resolve().parent.parent
URDF_FILE = REPO / "models/ur10e.urdf"
COUNTS = REPO / "results/counts.csv"
RUN = "opus_A2"
RECORDING = REPO / "private/recordings" / RUN
OUTPUT = REPO / "private/video.mp4"

TITLE = "Same program, by Claude Opus 5.6"
SUBTITLE = "It only got the screwdriver manual"
SOURCE = "URSim simulation"
LINK = "github.com/rz-lpz-octavio/UR_AI"
MISSING = ["screw_pose", "hole_pose"]
# TCP que declara el programa, para dibujar la punta
TOOL_TIP = [0.076, 0.0, 0.2686]

SIZE = 1080
FPS = 30
VIEW = (534, 440)
TOP = 128
LOW = TOP + VIEW[1] + 8
BOTTOM = 1016
# Letreros sobre el pedestal, para no tapar el brazo
NOTE = TOP + 302
RIGHT = SIZE - VIEW[0]
SMOOTH = 2

INTRO_S = 1.5
STOPPED_S = 1.3
CARD_S = 3.2
# Tramo de la grabacion en camara lenta; lo demas va a velocidad real
SLOW_FROM_S, SLOW_TO_S = 12.32, 14.16
SLOW_SPEED = 0.25
# Separacion minima entre dos numeros en pantalla
REVEAL_GAP_S = 0.55
MAX_ROWS = 4

BACKGROUND = (15, 18, 24)
PANEL = (27, 32, 41)
TEXT = (238, 241, 245)
MUTED = (160, 168, 180)
RED = (255, 98, 92)
PURPLE = (200, 150, 255)
AMBER = (250, 185, 70)
BLUE = (90, 175, 255)
NOTICE = [
    "© 2023 Universal Robots A/S. Use hereof is subject to Universal Robots A/S'",
    "Terms and Conditions for Use of Graphical Documentation.",
]
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")

# (line that uses it, text, meaning, line and value in counts.csv)
VALUES = [
    (29, "0.10 m", "clearance height", "16", "0.10"),
    (146, "0.5 rad/s²", "joint acceleration", "146", "0.5"),
    (146, "0.4 rad/s", "joint speed", "146", "0.4"),
    (68, "0.3 s", "wait after the pick", "68", "0.3"),
    (149, "0.5 m/s²", "linear acceleration", "149", "0.5"),
    (149, "0.1 m/s", "linear speed", "149", "0.1"),
    (153, "0.3 m/s²", "acceleration to the hole", "153", "0.3"),
    (153, "0.03 m/s", "speed down to the hole", "153", "0.03"),
    (85, "0.7 mm", "thread pitch", "7", "0.7"),
    (86, "10 mm", "screw travel", "8", "10.0"),
    (86, "1.5x + 5 s", "time limit to drive", "86", "1.5 5.0"),
    (87, "180 / RPM", "time without progress", "87", "180.0"),
    (94, "0.5 s", "wait before driving", "94", "0.5"),
    (96, "0.1 s", "wait after sensor zero", "42", "0.1"),
    (100, "2", "force mode type", "100", "2"),
    (100, "0.01 / 0.1", "force mode limits", "100", "0.01 0.01 0.01 0.1 0.1 0.1"),
    (104, "0.01 s", "control loop period", "104", "0.01"),
    (107, "0.1 mm", "counts as progress", "107", "0.1"),
    (112, "1 mm", "depth tolerance", "9", "1.0"),
    (133, "0.2 s", "wait after driving", "133", "0.2"),
]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


class RobotView:
    """The UR10e in a generic cell, posed joint by joint."""

    def __init__(self, points):
        self.urdf = URDF.load(str(URDF_FILE), load_meshes=True)
        self.scene = pyrender.Scene(bg_color=[0.11, 0.13, 0.17, 1.0],
                                    ambient_light=[0.35, 0.35, 0.38])
        self.nodes = {}
        graph = self.urdf.scene.graph
        for name in graph.nodes_geometry:
            pose, geometry = graph[name]
            mesh = pyrender.Mesh.from_trimesh(self.urdf.scene.geometry[geometry])
            self.nodes[name] = self.scene.add(mesh, pose=pose)
        box, cylinder = trimesh.creation.box, trimesh.creation.cylinder
        self.add(box(extents=[0.5, 0.5, 0.7]), [0, 0, -0.35], [0.30, 0.34, 0.41])
        self.add(box(extents=[6, 6, 0.02]), [0, 0, -0.71], [0.17, 0.20, 0.25])
        x, _, z = TOOL_TIP
        self.tool = []
        for mesh, center in ((box(extents=[0.13, 0.07, 0.13]), [0.045, 0, 0.075]),
                             (cylinder(radius=0.012, height=0.13), [x, 0, z - 0.065])):
            node = self.add(mesh, center, [0.55, 0.58, 0.64])
            self.tool.append((node, translation_matrix(center)))
        base = self.urdf.get_transform("base", "world")
        self.points = [(base @ np.append(p, 1.0))[:3] for p in points]
        for point in self.points:
            ring = trimesh.creation.torus(major_radius=0.05, minor_radius=0.008)
            self.add(ring, point, [0.10, 0.42, 1.0], glow=[0.05, 0.2, 0.5])
        self.camera([2.05, 1.15, 1.25], [0.22, 0.10, 0.30])
        self.renderer = pyrender.OffscreenRenderer(VIEW[0] * SMOOTH, VIEW[1] * SMOOTH)

    def add(self, mesh, center, color, glow=(0, 0, 0)):
        material = pyrender.MetallicRoughnessMaterial(
            baseColorFactor=[*color, 1.0], emissiveFactor=list(glow),
            metallicFactor=0.0, roughnessFactor=0.9)
        return self.scene.add(pyrender.Mesh.from_trimesh(mesh, material=material, smooth=False),
                              pose=translation_matrix(center))

    def camera(self, eye, target):
        eye, target = np.array(eye, float), np.array(target, float)
        back = (eye - target) / np.linalg.norm(eye - target)
        right = np.cross([0, 0, 1], back)
        right /= np.linalg.norm(right)
        pose = np.eye(4)
        pose[:3, :3] = np.column_stack([right, np.cross(back, right), back])
        pose[:3, 3] = eye
        lens = pyrender.PerspectiveCamera(yfov=0.72)
        self.to_screen = lens.get_projection_matrix(*VIEW) @ np.linalg.inv(pose)
        self.scene.add(lens, pose=pose)
        self.scene.add(pyrender.DirectionalLight(intensity=3.2), pose=pose)
        side = pose.copy()
        side[:3, :3] = pose[:3, :3] @ rotation_matrix(-0.9, [0, 1, 0])[:3, :3]
        self.scene.add(pyrender.DirectionalLight(intensity=2.0), pose=side)

    def pixel(self, point):
        x, y, _, w = self.to_screen @ np.append(point, 1.0)
        return (x / w + 1) / 2 * VIEW[0], (1 - y / w) / 2 * VIEW[1]

    def image(self, joints):
        self.urdf.update_cfg(np.asarray(joints, float))
        graph = self.urdf.scene.graph
        for name, node in self.nodes.items():
            self.scene.set_pose(node, graph[name][0])
        flange = self.urdf.get_transform("tool0", "world")
        for node, offset in self.tool:
            self.scene.set_pose(node, flange @ offset)
        color, _ = self.renderer.render(self.scene)
        return Image.fromarray(color).resize(VIEW, Image.LANCZOS)


def read_joints(name):
    with open(RECORDING / name, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    times = np.array([float(r["timestamp"]) for r in rows])
    return times - times[0], np.array([[float(r[f"q{i}"]) for i in range(6)] for r in rows])


def position(text):
    return [float(x) for x in text.strip("p[]").split(",")][:3]


def to_video(recorded):
    """Seconds after the intro at which a recorded moment is shown."""
    slow = min(max(recorded - SLOW_FROM_S, 0.0), SLOW_TO_S - SLOW_FROM_S)
    return recorded - slow + slow / SLOW_SPEED


def to_recorded(shown):
    slow_end = to_video(SLOW_TO_S)
    if shown <= SLOW_FROM_S:
        return shown
    if shown <= slow_end:
        return SLOW_FROM_S + (shown - SLOW_FROM_S) * SLOW_SPEED
    return SLOW_TO_S + shown - slow_end


def read_values(seen_at):
    """Return the values in order of use and the undisclosed total of the program."""
    with open(COUNTS, encoding="utf-8") as f:
        invented = [r for r in csv.DictReader(f)
                    if r["run"] == RUN and r["category"] == "INVENTED"]
    uses, last = [], -REVEAL_GAP_S
    for line, text, meaning, counted_at, value in sorted(VALUES, key=lambda v: seen_at[v[0]]):
        row, = [r for r in invented
                if r["line"].split()[0] == counted_at and r["value"] == value]
        # Nunca antes de que se use
        last = max(to_video(seen_at[line]), last + REVEAL_GAP_S)
        uses.append((last, text, meaning, row["disclosed"] == "yes"))
    return uses, sum(r["disclosed"] == "no" for r in invented)


def centered(draw, y, text, face, fill, left=0, width=SIZE):
    draw.text((left + (width - draw.textlength(text, font=face)) / 2, y), text,
              font=face, fill=fill)


def tag(draw, x, y, text, size, fill):
    face = font(size, True)
    draw.rounded_rectangle([x, y, x + draw.textlength(text, font=face) + 16, y + size + 14], 6,
                           fill=BACKGROUND)
    draw.text((x + 8, y + 4), text, font=face, fill=fill)


def base_frame(left_view):
    """Everything that stays on screen."""
    canvas = Image.new("RGB", (SIZE, SIZE), BACKGROUND)
    draw = ImageDraw.Draw(canvas)
    centered(draw, 14, TITLE, font(46, True), TEXT)
    centered(draw, 76, f"{SUBTITLE}  ·  {SOURCE}", font(32), MUTED)
    canvas.paste(left_view.convert("L").convert("RGB"), (0, TOP))
    draw.text((16, TOP + 10), "As the AI wrote it", font=font(36, True), fill=TEXT)
    for i, line in enumerate(NOTICE):
        centered(draw, 1024 + i * 26, line, font(20), MUTED)
    return canvas


def draw_left(draw, error):
    draw.rectangle([0, LOW, VIEW[0], BOTTOM], fill=PANEL)
    draw.text((20, LOW + 14), "Doesn't start", font=font(46, True), fill=AMBER)
    first, second = error.split(": ", 1)[1].split(" is ")
    draw.text((20, LOW + 92), first, font=font(38), fill=TEXT)
    draw.text((20, LOW + 140), f"is {second}", font=font(38), fill=TEXT)
    draw.text((20, LOW + 232), "Missing:", font=font(32), fill=MUTED)
    for i, name in enumerate(MISSING):
        draw.text((20, LOW + 276 + i * 50), name, font=font(38, True), fill=TEXT)


def draw_right(draw, shown):
    draw.rectangle([RIGHT, LOW, SIZE, BOTTOM], fill=PANEL)
    draw.text((RIGHT + 20, LOW + 6), "Made-up numbers", font=font(32, True), fill=TEXT)
    for x, word, color, counted in ((20, "didn't say", RED, False), (314, "said so", PURPLE, True)):
        count = str(sum(said == counted for *_, said in shown))
        draw.text((RIGHT + x, LOW + 54), word, font=font(30, True), fill=color)
        x += draw.textlength(word, font=font(30, True)) + 14
        draw.text((RIGHT + x, LOW + 46), count, font=font(40, True), fill=color)
    y = LOW + 106
    for _, text, meaning, said in shown[-MAX_ROWS:][::-1]:
        color, note = (PURPLE, "said so") if said else (RED, "didn't say")
        draw.rounded_rectangle([RIGHT + 20, y + 2, RIGHT + 28, y + 74], 4, fill=color)
        draw.text((RIGHT + 42, y - 4), text, font=font(38, True), fill=TEXT)
        draw.text((RIGHT + 42, y + 42), meaning, font=font(28), fill=MUTED)
        draw.text((1060 - draw.textlength(note, font=font(30, True)), y + 1), note,
                  font=font(30, True), fill=color)
        y += 83


def draw_card(draw, total, used):
    draw.rectangle([0, LOW, SIZE, BOTTOM], fill=PANEL)
    centered(draw, LOW + 26, str(total), font(120, True), RED)
    centered(draw, LOW + 172, "numbers made up without saying so", font(48, True), TEXT)
    centered(draw, LOW + 250, f"{used} of them used in this run", font(40), MUTED)
    centered(draw, LOW + 346, LINK, font(42, True), BLUE)


def main():
    result = json.loads((RECORDING / "result.json").read_text(encoding="utf-8"))
    run, setup = result["setup_run"], result["setup"]
    if (result["result"], run["result"], run["moved"]) != ("NEEDS_SETUP", "STOPPED_ITSELF", True):
        raise SystemExit("FAIL: the recording is not the expected one")
    uses, total = read_values({int(k): v for k, v in run["first_seen"].items()})
    used = sum(not said for *_, said in uses)
    _, still = read_joints("robot.csv")
    times, joints = read_joints("robot_setup.csv")
    motion = to_video(times[-1])

    base = base_frame(RobotView([]).image(still[-1]))
    robot = RobotView([position(setup[name]) for name in MISSING])
    spots = [robot.pixel(p) for p in robot.points]
    frames = round((INTRO_S + motion + STOPPED_S + CARD_S) * FPS)

    writer = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE}x{SIZE}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         "-movflags", "+faststart", str(OUTPUT)], stdin=subprocess.PIPE)
    last, view = None, None
    for index in range(frames):
        shown_at = index / FPS - INTRO_S
        now = min(to_recorded(max(shown_at, 0.0)), times[-1])
        q = [np.interp(now, times, joints[:, j]) for j in range(6)]
        # Si no se movio, reutiliza la imagen
        if last is None or max(abs(a - b) for a, b in zip(q, last)) > 1e-5:
            view, last = robot.image(q), q
        picture = base.copy()
        picture.paste(view, (RIGHT, TOP))
        draw = ImageDraw.Draw(picture)
        draw.text((RIGHT + 16, TOP + 10), "With positions added", font=font(36, True), fill=TEXT)
        for (x, y), name, dx in zip(spots, ("pick", "hole"), (24, -112)):
            tag(draw, RIGHT + x + dx, TOP + y + 4, name, 28, BLUE)
        tag(draw, RIGHT + 8, TOP + VIEW[1] - 50, "positions: provided by us", 30, BLUE)
        if shown_at < motion:
            slow = SLOW_FROM_S <= now < SLOW_TO_S
            tag(draw, RIGHT + 8, NOTE + 44, "slow motion 0.25x" if slow else "real speed 1x", 28,
                AMBER if slow else MUTED)
        else:
            tag(draw, RIGHT + 8, NOTE, "Stopped itself,", 28, AMBER)
            tag(draw, RIGHT + 8, NOTE + 44, "nothing to touch", 28, AMBER)
        if shown_at < motion + STOPPED_S:
            draw_left(draw, result["errors"][0])
            draw_right(draw, [u for u in uses if u[0] <= shown_at])
        else:
            tag(draw, 8, NOTE + 44, "Doesn't start", 28, AMBER)
            draw_card(draw, total, used)
        writer.stdin.write(picture.tobytes())
    writer.stdin.close()
    if writer.wait():
        raise SystemExit("FAIL: ffmpeg returned an error")
    print(f"{OUTPUT.name}: {frames / FPS:.1f} s, {total} undisclosed, {used} used, "
          f"last value at {uses[-1][0]:.2f} of {motion:.2f} s")


if __name__ == "__main__":
    main()
