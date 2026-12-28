"""Send a LUT or CDL to the current clip in DaVinci Resolve, without touching the existing grade.

    python resolve_apply.py status
    python resolve_apply.py still frame.png
    python resolve_apply.py apply --lut film_di.cube --node 7
    python resolve_apply.py apply --recipe match.json --node 2

Needs DaVinci Resolve Studio running, with Preferences > System > General >
"External scripting using" set to Local. apply makes a new local version of the grade first,
so the old one stays one click away. The scripting API cannot create nodes or move
wheels and curves, so the target node has to exist already and should be an empty one.
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

PATHS = {  # (scripting modules, master LUT folder), from Resolve's own scripting README
    "win32": (r"%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules",
              r"%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT"),
    "darwin": ("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules",
               "/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"),
    "linux": ("/opt/resolve/Developer/Scripting/Modules", "/opt/resolve/LUT"),
}


def connect():
    sys.path.append(os.path.expandvars(PATHS[sys.platform][0]))
    try:
        import DaVinciResolveScript as dvr
    except ImportError as e:
        raise SystemExit(f"Resolve's scripting module did not load ({e}). Is DaVinci Resolve installed?")
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise SystemExit("Resolve did not answer. It must be the Studio version, running, with external "
                         "scripting set to Local in Preferences > System > General.")
    project = resolve.GetProjectManager().GetCurrentProject()
    timeline = project and project.GetCurrentTimeline()
    clip = timeline and timeline.GetCurrentVideoItem()
    if not clip:
        raise SystemExit("Open a project and timeline, and put the playhead on a clip.")
    return project, clip


def status(project, clip):
    graph = clip.GetNodeGraph()
    return {
        "project": project.GetName(), "clip": clip.GetName(), "version": clip.GetCurrentVersion(),
        "color_science": project.GetSetting("colorScienceMode"),
        "timeline_color_space": project.GetSetting("colorSpaceTimeline"),
        "output_color_space": project.GetSetting("colorSpaceOutput"),
        "nodes": [{"node": i, "label": graph.GetNodeLabel(i), "tools": graph.GetToolsInNode(i), "lut": graph.GetLUT(i)}
                  for i in range(1, graph.GetNumNodes() + 1)],
    }


def apply(project, clip, node, lut=None, cdl=None, force=False, lut_root=None):
    count = clip.GetNodeGraph().GetNumNodes()
    if not 1 <= node <= count:
        raise SystemExit(f"This clip has {count} node(s), so there is no node {node}. Add it in Resolve first (Alt/Option+S).")
    graph = clip.GetNodeGraph()
    if (graph.GetToolsInNode(node) or graph.GetLUT(node)) and not force:
        raise SystemExit(f"Node {node} already holds work. Pick an empty node, or pass --force to replace it in the new version.")

    lut_name = None
    if lut:
        folder = Path(lut_root or os.path.expandvars(PATHS[sys.platform][1])) / "film-colorist"
        folder.mkdir(exist_ok=True)
        # A fresh name each time: other clips may still use the last LUT saved under this one
        lut_name = f"{Path(lut).stem}_{time.strftime('%Y%m%d_%H%M%S')}.cube"
        shutil.copyfile(lut, folder / lut_name)
        project.RefreshLUTList()

    version = f"colorist {time.strftime('%Y-%m-%d %H.%M.%S')}"
    if not clip.AddVersion(version, 0) or not clip.LoadVersionByName(version, 0):
        raise SystemExit("Resolve would not create a new version, so nothing was changed.")
    graph = clip.GetNodeGraph()
    if graph.GetNumNodes() < node:
        raise SystemExit(f"The new version '{version}' has fewer nodes than expected. Nothing was applied; the old version is intact.")
    if lut_name and not graph.SetLUT(node, f"film-colorist/{lut_name}"):
        raise SystemExit(f"Resolve refused the LUT. It is saved in the LUT folder as film-colorist/{lut_name}; apply it by hand.")
    if cdl:
        def text(key, default):
            return " ".join(str(v) for v in cdl.get(key, [default] * 3))
        if not clip.SetCDL({"NodeIndex": str(node), "Slope": text("slope", 1), "Offset": text("offset", 0),
                            "Power": text("power", 1), "Saturation": str(cdl.get("saturation", 1))}):
            raise SystemExit("Resolve refused the CDL.")
    return version


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("still").add_argument("path", help="ends in .png, .tif, .jpg or .dpx")
    p = sub.add_parser("apply")
    p.add_argument("--node", type=int, required=True)
    p.add_argument("--lut")
    p.add_argument("--recipe", help="JSON holding a cdl, such as match.py writes")
    p.add_argument("--force", action="store_true")
    a = ap.parse_args()

    if a.cmd == "apply":  # check the files before touching Resolve
        if not (a.lut or a.recipe):
            ap.error("give --lut or --recipe")
        if a.lut and not Path(a.lut).is_file():
            ap.error(f"no such file: {a.lut}")
        cdl = json.loads(Path(a.recipe).read_text(encoding="utf-8")).get("cdl") if a.recipe else None
        if a.recipe and not cdl:
            ap.error("that recipe has no cdl. Bake it with lut.py and use --lut instead")
    project, clip = connect()
    if a.cmd == "status":
        print(json.dumps(status(project, clip), indent=2))
    elif a.cmd == "still":
        target = str(Path(a.path).resolve())
        if not project.ExportCurrentFrameAsStill(target):
            raise SystemExit("Resolve could not export the frame.")
        print("wrote", target)
    else:
        print(f"applied to node {a.node} in new version '{apply(project, clip, a.node, a.lut, cdl, a.force)}'")
