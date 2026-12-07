#!/usr/bin/env python3
"""On-demand Mill 3000 USDZ service (stdlib only + pxr).

Rebuilt Dec 6, 2026 from the Dec 3, 2026 original
(~/workspace/your_files/swrl-website-ideas/colour-switcher/trash-can/usdz_service.py).
Patch logic is unchanged; only the hosting surface changed:
  - binds $PORT (default 8765) on 0.0.0.0, HOST/PORT overridable by env
  - GET /health -> 200 (Render health check)
  - GET /ar/mill3000-<lid>-<skirt>-<can>.usdz (iOS Quick Look needs
    .usdz in the path) in addition to the original query route
  - GET /ar/mill1000-<lid>-<can>.usdz and GET /usdz1000?lid=&can=
    (Mill 1000: two sections only, Lid + Can — same patch logic,
    different base file and section list)
  - GET /ar/mill4000-<lid>-<skirt>-<can>.usdz and
    GET /usdz4000?lid=&skirt=&can=
    (Mill 4000 Bear Resistant WITH SKIRT: three sections Lid + Skirt
    + Can, plus a stainless Door mesh, never recoloured — the 4000's
    model is now the 3000 body + skirt with the 4000 bear lid/door;
    the old 2-section tall 4000 and the mill3000bear route were
    retired Dec 7, 2026 — Dean: "its not a hybrid, its just us
    creating an image of the 4000 with skirt")
  - GET /ar/mill500-<lid>-<skirt>-<can>.usdz and
    GET /usdz500?lid=&skirt=&can=
    (Mill 500 Above-Ground Trash Can: three sections Lid + Skirt
    + Can — reuses the 3000's geometry and base file verbatim,
    Dec 7, 2026, Dean: "use the same 2000/3000 model we already have")

Matte finish (Dec 6, 2026 — same treatment as the planter rollout):
  - the 12 standard colours -> roughness 0.90 + the colour's own
    pre-tinted fine-sand texture + its fine-sand normal map
    (Sobel strength 2.0, wraparound), diffuse white
  - sandstone -> roughness 0.90 + stone speckle texture + the
    speckle-derived normal map, diffuse white
  - the other 4 stones -> roughness 0.52, speckle texture, no normal map
  - any other (custom) hex -> flat matte: roughness 0.90, linearised
    hex, no texture, no normal map
The base USDZs carry the texture prims (scope /root/_materials/
MatteTextures) and the texture files; generate() only switches
connections and values per request, never re-exports from Blender.

GET /usdz?lid=<hex|stone-slug>&skirt=...&can=...
  flat colour: bare 6-hex without '#', e.g. 3d8274 (any hex allowed —
  the pickers also take custom colours)
  stone: stone-<slug>, e.g. stone-millstone
  missing/invalid param -> chart black #21252e

Per request: copy the base USDZ to temp, open the .usdc with pxr, patch
the 3 materials' diffuseColor (flat: set linearised hex, clear any
connection; stone: diffuse white (1,1,1) + connect to that stone's
UsdUVTexture rgb output), save, re-zip with ZIP_STORED and .usdc first,
return bytes as application/octet-stream (Quick Look accepts it).
Never re-exports from Blender per request (too slow) — patch only.

Run locally: ~/workspace/.venv-tools/bin/python usdz_service.py
  (or PORT=8123 ... python usdz_service.py)
On Render: startCommand `python usdz_service.py` (binds $PORT).
Logs each request (params + generation ms) to stdout.
"""
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from pxr import Gf, Sdf, Usd, UsdShade

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "trash-can-mill3000.usdz")
BASE1000 = os.path.join(HERE, "trash-can-mill1000.usdz")
BASE4000 = os.path.join(HERE, "trash-can-mill4000.usdz")
BASE500 = os.path.join(HERE, "trash-can-mill500.usdz")
MODELS = {
    "mill3000": {"base": BASE, "sections": ("Lid", "Skirt", "Can")},
    "mill1000": {"base": BASE1000, "sections": ("Lid", "Can")},
    "mill4000": {"base": BASE4000, "sections": ("Lid", "Skirt", "Can")},
    "mill500": {"base": BASE500, "sections": ("Lid", "Skirt", "Can")},
}
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8765"))

CHART = {
    "black": "#21252e", "grey": "#929dbd", "dark-green": "#2e4744",
    "lime-green": "#01a14b", "dark-blue": "#0a2c5c", "recycle-blue": "#1487d8",
    "teal": "#25bfbd", "red": "#910a1e", "orange": "#e42c0f",
    "dark-brown": "#563e37", "tan": "#ac6645", "magenta": "#b136a0",
    "greystone": "#b7b6b1", "sandstone": "#a48a70", "millstone": "#94938b",
    "greenstone": "#3d8274", "bluestone": "#3067a7",
}
STONES = {"greystone", "sandstone", "millstone", "greenstone", "bluestone"}
STANDARD = {"black", "grey", "dark-green", "lime-green", "dark-blue",
            "recycle-blue", "teal", "red", "orange", "dark-brown",
            "tan", "magenta"}
# bare 6-hex (lowercase, no '#') -> standard slug, for the textured
# matte path. The fine-sand textures are tinted to these chart hexes
# (orange is the trash-can chart #e42c0f, re-tinted from the planter
# #b92f15 with the same generator — same grain, trash tint).
HEX_TO_SLUG = {CHART[s].lstrip("#").lower(): s for s in STANDARD}
MATTE_SCOPE = "/root/_materials/MatteTextures"
STONE_SCOPE = "/root/_materials/StoneTextures"
BLACK_LIN = (0.01521, 0.01850, 0.02732)  # linearised #21252e

HEX_RE = re.compile(r"^[0-9a-fA-F]{6}$")
STONE_RE = re.compile(r"^stone-(greystone|sandstone|millstone|greenstone|bluestone)$")
AR_PATH_RE = re.compile(r"^/ar/mill3000-(.+)\.usdz$")
AR1000_PATH_RE = re.compile(r"^/ar/mill1000-(.+)\.usdz$")
AR4000_PATH_RE = re.compile(r"^/ar/mill4000-(.+)\.usdz$")
AR500_PATH_RE = re.compile(r"^/ar/mill500-(.+)\.usdz$")

_lock = threading.Lock()
_base_names = {}  # base path -> zip entry order of that base file


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def parse_param(raw):
    """-> ('flat', 6-hex string, lowercase) | ('stone', slug).

    Missing/invalid -> ('flat', '21252e') (chart black)."""
    if not raw:
        return ("flat", "21252e")
    raw = raw.strip()
    m = STONE_RE.match(raw)
    if m:
        return ("stone", m.group(1))
    if HEX_RE.match(raw):
        return ("flat", raw.lower())
    return ("flat", "21252e")


def parse_ar_segment(segment, count=3):
    """Parse the <lid>-<skirt>-<can> (or <lid>-<can>) part of an /ar/...usdz path.

    Token-by-token, so stone-<slug> values (which contain a hyphen)
    are consumed as one value. Returns count raw strings; anything
    unparseable comes back as "" and parse_param() then defaults it
    to chart black.
    """
    tokens = segment.split("-")
    values = []
    i = 0
    while i < len(tokens) and len(values) < count:
        tok = tokens[i]
        if tok == "stone" and i + 1 < len(tokens):
            values.append(f"stone-{tokens[i + 1]}")
            i += 2
        elif HEX_RE.match(tok):
            values.append(tok)
            i += 1
        else:
            values.append("")
            i += 1
    while len(values) < count:
        values.append("")
    return tuple(values[:count])


def _prim_slug(slug):
    """USD prim names cannot contain '-'; the texture prim for a slug
    uses '_' (e.g. finesand_dark_green). File names keep the '-'."""
    return slug.replace("-", "_")


def _set_normal(stage, sh, tex_path):
    """Connect the shader's normal input to tex_path's rgb output, or
    remove the normal input entirely when tex_path is None.

    The input is created on demand (the base only authors it where the
    default combo needs it) and removed when unneeded, so a generated
    file never carries an empty inputs:normal attribute."""
    prim = sh.GetPrim()
    nrm = sh.GetInput("normal")
    if tex_path is None:
        if nrm:
            prim.RemoveProperty("inputs:normal")
        return
    if not nrm:
        nrm = sh.CreateInput("normal", Sdf.ValueTypeNames.Normal3f)
    tex = UsdShade.Shader(stage.GetPrimAtPath(tex_path))
    nrm.ConnectToSource(tex.GetOutput("rgb"))


def apply_pick(stage, mats, section, kind, val):
    """Apply one section pick to an open stage (matte treatment, Dec 6, 2026).

    kind/val are parse_param() output: ('flat', 6-hex) or ('stone', slug).
    - standard hex -> textured matte: diffuse white + fine-sand texture
      + fine-sand normal map, roughness 0.90
    - custom hex -> flat matte: linearised hex, no connections, 0.90
    - sandstone -> matte stone: speckle texture + speckle normal, 0.90
    - other stone -> speckle texture, no normal map, roughness 0.52
    Metallic 0.0 / specular 0.5 are set explicitly on every pick."""
    mat = UsdShade.Material(mats[section])
    sh = UsdShade.Shader(mat.ComputeSurfaceSource()[0])
    diff = sh.GetInput("diffuseColor")
    sh.GetInput("metallic").Set(0.0)
    sh.GetInput("specular").Set(0.5)
    if kind == "flat":
        slug = HEX_TO_SLUG.get(val)
        if slug:
            diff.Set(Gf.Vec3f(1.0, 1.0, 1.0))
            pname = _prim_slug(slug)
            tex = UsdShade.Shader(
                stage.GetPrimAtPath(f"{MATTE_SCOPE}/finesand_{pname}"))
            diff.ConnectToSource(tex.GetOutput("rgb"))
            _set_normal(stage, sh, f"{MATTE_SCOPE}/finesand_{pname}_normal")
            sh.GetInput("roughness").Set(0.9)
        else:
            diff.GetAttr().ClearConnections()
            diff.Set(Gf.Vec3f(*hex_to_linear(val)))
            _set_normal(stage, sh, None)
            sh.GetInput("roughness").Set(0.9)
    else:
        diff.Set(Gf.Vec3f(1.0, 1.0, 1.0))
        tex = UsdShade.Shader(
            stage.GetPrimAtPath(f"{STONE_SCOPE}/stone_{val}"))
        diff.ConnectToSource(tex.GetOutput("rgb"))
        if val == "sandstone":
            _set_normal(stage, sh, f"{MATTE_SCOPE}/stone_sandstone_normal")
            sh.GetInput("roughness").Set(0.9)
        else:
            _set_normal(stage, sh, None)
            sh.GetInput("roughness").Set(0.52)


def generate(picks, base, sections):
    """picks: {'Lid': ('flat'|'stone', value), ...} -> USDZ bytes.

    Patches only the given sections of the given base file."""
    global _base_names
    t0 = time.time()
    tmpdir = tempfile.mkdtemp()
    try:
        z = zipfile.ZipFile(base)
        if base not in _base_names:
            _base_names[base] = z.namelist()
        names = _base_names[base]
        usdc = [n for n in names if n.endswith(".usdc")][0]
        z.extractall(tmpdir)
        z.close()
        usdc_path = os.path.join(tmpdir, usdc)
        stage = Usd.Stage.Open(usdc_path)
        mats = {p.GetName(): p for p in stage.Traverse()
                if p.IsA(UsdShade.Material)}
        for section in sections:
            kind, val = picks[section]
            apply_pick(stage, mats, section, kind, val)
        stage.GetRootLayer().Save()
        stage = None
        out = os.path.join(tmpdir, "out.usdz")
        with zipfile.ZipFile(out, "w") as zo:
            zo.write(usdc_path, usdc, compress_type=zipfile.ZIP_STORED)
            for n in names:
                if n == usdc:
                    continue
                zo.write(os.path.join(tmpdir, n), n,
                         compress_type=zipfile.ZIP_STORED)
        data = open(out, "rb").read()
        ms = (time.time() - t0) * 1000.0
        return data, ms
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep stdout clean; we log ourselves
        pass

    def _serve_usdz(self, raw, model="mill3000"):
        cfg = MODELS[model]
        picks = {s: parse_param(raw.get(s.lower(), ""))
                 for s in cfg["sections"]}
        t0 = time.time()
        try:
            with _lock:  # pxr stage work is serialised
                data, gen_ms = generate(picks, cfg["base"], cfg["sections"])
        except Exception as e:  # noqa: BLE001
            print(f"[{time.strftime('%H:%M:%S')}] ERROR {model} {raw} {e!r}",
                  flush=True)
            self.send_error(500, f"generation failed: {e}")
            return
        total_ms = (time.time() - t0) * 1000.0
        print(f"[{time.strftime('%H:%M:%S')}] {model} {raw} -> {len(data)} bytes "
              f"gen {gen_ms:.0f}ms total {total_ms:.0f}ms", flush=True)
        fname = ("trash-can-" + model + "-"
                 + "-".join(raw.get(s.lower(), "") or "21252e"
                            for s in cfg["sections"]) + ".usdz")
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", f'inline; filename="{fname}"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            body = b"swrl-usdz ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if u.path == "/health":
            body = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        m = AR_PATH_RE.match(u.path)
        if m:
            lid, skirt, can = parse_ar_segment(m.group(1), 3)
            self._serve_usdz({"lid": lid, "skirt": skirt, "can": can})
            return
        m1000 = AR1000_PATH_RE.match(u.path)
        if m1000:
            lid, can = parse_ar_segment(m1000.group(1), 2)
            self._serve_usdz({"lid": lid, "can": can}, "mill1000")
            return
        m4000 = AR4000_PATH_RE.match(u.path)
        if m4000:
            lid, skirt, can = parse_ar_segment(m4000.group(1), 3)
            self._serve_usdz({"lid": lid, "skirt": skirt, "can": can},
                             "mill4000")
            return
        m500 = AR500_PATH_RE.match(u.path)
        if m500:
            lid, skirt, can = parse_ar_segment(m500.group(1), 3)
            self._serve_usdz({"lid": lid, "skirt": skirt, "can": can},
                             "mill500")
            return
        if u.path == "/usdz":
            q = parse_qs(u.query)
            raw = {k: q.get(k, [""])[0] for k in ("lid", "skirt", "can")}
            self._serve_usdz(raw)
            return
        if u.path == "/usdz1000":
            q = parse_qs(u.query)
            raw = {k: q.get(k, [""])[0] for k in ("lid", "can")}
            self._serve_usdz(raw, "mill1000")
            return
        if u.path == "/usdz4000":
            q = parse_qs(u.query)
            raw = {k: q.get(k, [""])[0] for k in ("lid", "skirt", "can")}
            self._serve_usdz(raw, "mill4000")
            return
        if u.path == "/usdz500":
            q = parse_qs(u.query)
            raw = {k: q.get(k, [""])[0] for k in ("lid", "skirt", "can")}
            self._serve_usdz(raw, "mill500")
            return
        self.send_error(404, "not found")


if __name__ == "__main__":
    for _name, _cfg in MODELS.items():
        if not os.path.exists(_cfg["base"]):
            print(f"base USDZ missing: {_cfg['base']}", file=sys.stderr)
            sys.exit(1)
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"swrl-usdz listening on {HOST}:{PORT} bases={list(MODELS)}",
          flush=True)
    srv.serve_forever()
