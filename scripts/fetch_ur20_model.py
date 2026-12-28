"""Download the official UR20 model and convert it to a plain URDF.

The meshes are "Graphical Documentation" of Universal Robots A/S. They are not
part of this repository and their terms are downloaded next to them.
"""

import io
import shutil
import tarfile
import urllib.request
from pathlib import Path

import xacro

REPO = Path(__file__).resolve().parent.parent
MODEL_DIR = REPO / "models/ur_description"
URDF = REPO / "models/ur20.urdf"
ROBOT = "ur20"
# Rama rolling, fijada por commit
COMMIT = "d2d53bb3dd80ff343852c01464474fd2aee18453"
URL = ("https://codeload.github.com/UniversalRobots/"
       f"Universal_Robots_ROS2_Description/tar.gz/{COMMIT}")
KEEP = ("urdf/", f"config/{ROBOT}/", f"meshes/{ROBOT}/", "meshes/common/", "LICENSE")


def main():
    shutil.rmtree(MODEL_DIR, ignore_errors=True)
    data = urllib.request.urlopen(URL, timeout=120).read()
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive.getmembers():
            name = member.name.partition("/")[2]
            if member.isfile() and name.startswith(KEEP):
                member.name = name
                archive.extract(member, MODEL_DIR, filter="data")
    # Sin ROS no existe $(find ...), se cambia por la ruta local
    for path in MODEL_DIR.rglob("*.xacro"):
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("$(find ur_description)", str(MODEL_DIR)),
                        encoding="utf-8")
    document = xacro.process_file(
        str(MODEL_DIR / "urdf/ur.urdf.xacro"), mappings={"ur_type": ROBOT, "name": ROBOT})
    text = document.toprettyxml().replace("package://ur_description", str(MODEL_DIR))
    URDF.write_text(text, encoding="utf-8")
    print("written", URDF.relative_to(REPO))


if __name__ == "__main__":
    main()
