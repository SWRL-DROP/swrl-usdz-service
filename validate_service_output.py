"""Validate a service-generated USDZ: zip (usdc first, ALL entries STORED),
materials match the requested picks, orientation Y-up, and the Dec 6, 2026
matte finish:
  - standard hex -> textured matte: diffuse white + fine-sand texture
    (mean within 20 of the chart hex) + fine-sand normal map, roughness 0.9
  - custom hex -> flat matte: linearised hex, no connections, roughness 0.9
  - sandstone -> speckle texture + speckle normal map, roughness 0.9
  - other stone -> speckle texture, no normal map, roughness 0.52

CHART must match usdz_service.CHART (dark-green #2e4744, sandstone
#a48a70 are the Dec 6, 2026 approved hexes)."""
import io
import os
import sys
import zipfile

import numpy as np
from PIL import Image
from pxr import Usd, UsdGeom, UsdShade

CHART = {
    "black": "#21252e", "grey": "#929dbd", "dark-green": "#2e4744",
    "lime-green": "#01a14b", "dark-blue": "#0a2c5c", "recycle-blue": "#1487d8",
    "teal": "#25bfbd", "red": "#910a1e", "orange": "#e42c0f",
    "dark-brown": "#563e37", "tan": "#ac6645", "magenta": "#b136a0",
    "greystone": "#b7b6b1", "sandstone": "#a48a70", "millstone": "#94938b",
    "greenstone": "#3d8274", "bluestone": "#3067a7",
}
STANDARD = {"black", "grey", "dark-green", "lime-green", "dark-blue",
            "recycle-blue", "teal", "red", "orange", "dark-brown",
            "tan", "magenta"}
HEX_TO_SLUG = {CHART[s].lstrip("#").lower(): s for s in STANDARD}
TOL_TEX = 20  # sRGB mean tolerance vs the hex (same as the planter validators)


def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def srgb_of(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


path = sys.argv[1]
# picks: lid=..., skirt=..., can=... as given on the command line, e.g.
# lid=3d8274 skirt=stone-millstone can=1487d8
picks = {}
for arg in sys.argv[2:]:
    k, v = arg.split("=", 1)
    picks[k] = v
section_for = {"lid": "Lid", "skirt": "Skirt", "can": "Can"}

problems = []
z = zipfile.ZipFile(path)
names = z.namelist()
print("zip entries:", len(names), "usdc first:",
      names[0].endswith(".usdc") and z.infolist()[0].compress_type == zipfile.ZIP_STORED)
if not (names[0].endswith(".usdc") and z.infolist()[0].compress_type == zipfile.ZIP_STORED):
    problems.append("usdc not first/STORED")
if any(i.compress_type != zipfile.ZIP_STORED for i in z.infolist()):
    problems.append("not all entries STORED")

stage = Usd.Stage.Open(path)
print("upAxis:", UsdGeom.GetStageUpAxis(stage))
meshes = [p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
mats = {p.GetName(): p for p in stage.Traverse() if p.IsA(UsdShade.Material)}
print(f"meshes={len(meshes)} materials={sorted(mats)}")
if len(meshes) != 4 or sorted(mats) != ["Can", "Lid", "Skirt"]:
    problems.append("wrong mesh/material counts")


def check_texture_mean(zipnames, want_file, hexstr, label):
    if not any(n.endswith(want_file) for n in zipnames):
        problems.append(f"{label}: texture {want_file} missing from zip")
        return
    dfile = next(n for n in zipnames if n.endswith(want_file))
    img = np.asarray(Image.open(io.BytesIO(z.read(dfile))).convert("RGB")).astype(float)
    mean = tuple(img.reshape(-1, 3).mean(axis=0))
    target = srgb_of(hexstr)
    print(f"    {label}: {want_file} mean RGB="
          f"({mean[0]:.0f},{mean[1]:.0f},{mean[2]:.0f}) vs {hexstr} {target}")
    if max(abs(mean[i] - target[i]) for i in range(3)) > TOL_TEX:
        problems.append(f"{label}: texture mean too far from hex {hexstr}: {mean}")


for param, section in section_for.items():
    want = picks.get(param, "") or "21252e"
    sh = UsdShade.Shader(UsdShade.Material(mats[section]).ComputeSurfaceSource()[0])
    prim = sh.GetPrim()
    diff = sh.GetInput("diffuseColor")
    val = diff.Get()
    cs = diff.GetConnectedSource()
    conn = None
    if cs:
        src, outname, _ = cs
        conn = (str(src.GetPrim().GetPath()), str(outname))
    rough = sh.GetInput("roughness").Get()
    metal = sh.GetInput("metallic").Get()
    spec = sh.GetInput("specular").Get()
    nrm = sh.GetInput("normal")
    ncs = nrm.GetConnectedSource() if nrm else None
    nconn = None
    if ncs:
        nsrc, nout, _ = ncs
        nconn = (str(nsrc.GetPrim().GetPath()), str(nout))
    has_normal_attr = prim.HasProperty("inputs:normal")
    print(f"  {section} ({param}={want}): diffuse={val} conn={conn} "
          f"rough={rough:.2f} metal={metal} spec={spec} normal={nconn}")
    if metal != 0.0 or spec != 0.5:
        problems.append(f"{section}: metallic {metal} / specular {spec} (want 0.0 / 0.5)")
    if want.startswith("stone-"):
        slug = want[len("stone-"):]
        if val is None or max(abs(v - 1.0) for v in val) > 0.001:
            problems.append(f"{section}: stone diffuse not white: {val}")
        if conn != (f"/root/_materials/StoneTextures/stone_{slug}", "rgb"):
            problems.append(f"{section}: wrong texture connection: {conn}")
        check_texture_mean(names, f"stone-{slug}.png", CHART[slug], section)
        if slug == "sandstone":
            if rough is None or abs(rough - 0.9) > 0.02:
                problems.append(f"{section}: sandstone roughness {rough} want 0.9")
            if nconn != ("/root/_materials/MatteTextures/stone_sandstone_normal", "rgb"):
                problems.append(f"{section}: sandstone normal not connected: {nconn}")
            elif not any(n.endswith("stone-sandstone-normal.png") for n in names):
                problems.append(f"{section}: stone-sandstone-normal.png missing from zip")
        else:
            if rough is None or abs(rough - 0.52) > 0.02:
                problems.append(f"{section}: stone roughness {rough} want 0.52")
            if ncs:
                problems.append(f"{section}: stone must not carry a normal map: {nconn}")
            if has_normal_attr:
                problems.append(f"{section}: empty inputs:normal attribute left behind")
    else:
        slug = HEX_TO_SLUG.get(want.lower())
        if slug:
            if val is None or max(abs(v - 1.0) for v in val) > 0.001:
                problems.append(f"{section}: standard diffuse not white: {val}")
            pname = slug.replace("-", "_")
            if conn != (f"/root/_materials/MatteTextures/finesand_{pname}", "rgb"):
                problems.append(f"{section}: wrong fine-sand connection: {conn}")
            check_texture_mean(names, f"fine-sand-{slug}.png", CHART[slug], section)
            if rough is None or abs(rough - 0.9) > 0.02:
                problems.append(f"{section}: roughness {rough} want 0.9")
            if nconn != (f"/root/_materials/MatteTextures/finesand_{pname}_normal", "rgb"):
                problems.append(f"{section}: normal map not connected: {nconn}")
            elif not any(n.endswith(f"fine-sand-{slug}-normal.png") for n in names):
                problems.append(f"{section}: fine-sand-{slug}-normal.png missing from zip")
        else:
            want_lin = hex_to_linear(want)
            if conn is not None:
                problems.append(f"{section}: custom-hex pick still connected: {conn}")
            if val is None or max(abs(val[i] - want_lin[i]) for i in range(3)) > 0.002:
                problems.append(f"{section}: diffuse {val} != {want_lin}")
            if rough is None or abs(rough - 0.9) > 0.02:
                problems.append(f"{section}: custom-hex roughness {rough} want 0.9")
            if ncs:
                problems.append(f"{section}: custom-hex pick must not carry a normal map: {nconn}")
            if has_normal_attr:
                problems.append(f"{section}: empty inputs:normal attribute left behind")

print()
if problems:
    print("FAILURES:")
    for p in problems:
        print("  !!", p)
    raise SystemExit(1)
print("SERVICE OUTPUT VALID")
