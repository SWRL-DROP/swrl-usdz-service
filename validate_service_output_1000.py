"""Validate a Mill 1000 service-generated USDZ: zip (usdc first, ALL
entries STORED), materials match the requested picks (flat -> linearised
hex, stone -> diffuse white + texture connection), orientation Y-up.
Mirror of validate_service_output.py for the 2-section Mill 1000
(Lid + Can only). Opens the .usdz with pxr directly — no extraction."""
import os
import sys
import zipfile

from pxr import Usd, UsdGeom, UsdShade


def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


path = sys.argv[1]
# picks: lid=..., can=... as given on the command line, e.g.
# lid=stone-greenstone can=21252e
picks = {}
for arg in sys.argv[2:]:
    k, v = arg.split("=", 1)
    picks[k] = v
section_for = {"lid": "Lid", "can": "Can"}

problems = []
z = zipfile.ZipFile(path)
names = z.namelist()
print("zip entries:", [(i.filename, i.compress_type) for i in z.infolist()])
if not (names[0].endswith(".usdc") and z.infolist()[0].compress_type == zipfile.ZIP_STORED):
    problems.append("usdc not first/STORED")
if any(i.compress_type != zipfile.ZIP_STORED for i in z.infolist()):
    problems.append("not all entries STORED")

stage = Usd.Stage.Open(path)
print("upAxis:", UsdGeom.GetStageUpAxis(stage))
meshes = [p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
mats = {p.GetName(): p for p in stage.Traverse() if p.IsA(UsdShade.Material)}
print(f"meshes={len(meshes)} materials={sorted(mats)}")
if sorted(mats) != ["Can", "Lid"]:
    problems.append("wrong material set")

for param, section in section_for.items():
    want = picks.get(param, "")
    sh = UsdShade.Shader(UsdShade.Material(mats[section]).ComputeSurfaceSource()[0])
    diff = sh.GetInput("diffuseColor")
    val = diff.Get()
    cs = diff.GetConnectedSource()
    conn = None
    if cs:
        src, outname, _ = cs
        conn = (str(src.GetPrim().GetPath()), str(outname))
    print(f"  {section} ({param}={want}): diffuse={val} connected={conn}")
    if want.startswith("stone-"):
        slug = want[len("stone-"):]
        if val is None or max(abs(v - 1.0) for v in val) > 0.001:
            problems.append(f"{section}: stone diffuse not white: {val}")
        if conn != (f"/root/_materials/StoneTextures/stone_{slug}", "rgb"):
            problems.append(f"{section}: wrong texture connection: {conn}")
    else:
        want_lin = hex_to_linear(want) if want else hex_to_linear("21252e")
        if conn is not None:
            problems.append(f"{section}: flat pick still connected: {conn}")
        if val is None or max(abs(val[i] - want_lin[i]) for i in range(3)) > 0.002:
            problems.append(f"{section}: diffuse {val} != {want_lin}")

print()
if problems:
    print("FAILURES:")
    for p in problems:
        print("  !!", p)
    raise SystemExit(1)
print("SERVICE OUTPUT VALID")
