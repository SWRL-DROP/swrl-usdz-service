# Mill 3000 / 1000 / 4000 / 500 on-demand USDZ service

Builds a Mill 3000, Mill 1000, Mill 4000, or Mill 500 trash can USDZ in the exact
colours requested, on the fly — one base file per model covers all
combinations. No pre-baked files, no Blender re-export per request:
each request patches the base USDZ's materials and re-zips it
(all entries STORED, `.usdc` first).

Rebuilt Dec 6, 2026 from the Dec 3, 2026 original. The patch logic is
unchanged; the hosting surface was adapted for Render (binds `$PORT`,
`/health` endpoint, `.usdz` path route for iOS Quick Look).

## Run locally

```sh
~/workspace/.venv-tools/bin/python usdz_service.py        # port 8765
PORT=8123 ~/workspace/.venv-tools/bin/python usdz_service.py
```

## URL patterns

- `GET /` → 200 `swrl-usdz ok`
- `GET /health` → 200 `ok` (Render health check)
- Mill 3000 (3 sections: Lid, Skirt, Can):
  - `GET /usdz?lid=<hex|stone-slug>&skirt=...&can=...`
  - `GET /ar/mill3000-<lid>-<skirt>-<can>.usdz` — same thing, with
    `.usdz` in the path (iOS Quick Look needs it). Example:
    `/ar/mill3000-3d8274-stone-millstone-1487d8.usdz`
- Mill 1000 (2 sections: Lid, Can):
  - `GET /usdz1000?lid=<hex|stone-slug>&can=...`
  - `GET /ar/mill1000-<lid>-<can>.usdz` — example:
    `/ar/mill1000-stone-greenstone-21252e.usdz`
- Mill 4000 Bear Resistant WITH SKIRT (3 sections: Lid, Skirt, Can;
  plus a stainless Door mesh, never recoloured):
  - `GET /usdz4000?lid=<hex|stone-slug>&skirt=...&can=...`
  - `GET /ar/mill4000-<lid>-<skirt>-<can>.usdz` — example:
    `/ar/mill4000-21252e-929dbd-21252e.usdz` (default Black lid /
    Grey skirt / Black can). The 4000's model is the 3000 body + skirt
    with the 4000 bear lid/door — Dec 7, 2026, Dean: "its not a
    hybrid, its just us creating an image of the 4000 with skirt".
    The old 2-section tall 4000 and the mill3000bear route were
    retired the same day; the bogus "3000 Bear Resistant" CMS item
    was deleted.
- Mill 500 Above-Ground Trash Can (3 sections: Lid, Skirt, Can):
  - `GET /usdz500?lid=<hex|stone-slug>&skirt=...&can=...`
  - `GET /ar/mill500-<lid>-<skirt>-<can>.usdz` — example:
    `/ar/mill500-21252e-stone-greystone-21252e.usdz` (default Black lid /
    Greystone skirt / Black can). Reuses the 3000's geometry and base
    file verbatim — Dec 7, 2026, Dean: "use the same 2000/3000 model
    we already have".

Colour values: flat = bare 6-hex without `#` (any hex, custom colours
allowed), stone = `stone-<slug>` where slug is one of
`greystone`, `sandstone`, `millstone`, `greenstone`, `bluestone`.
Missing or invalid values default to chart black `#21252e`.

## Matte finish (Dec 6, 2026 — same treatment as the planters)

- The 12 standard colours are textured matte: roughness 0.90 + the
  colour's own pre-tinted fine-sand texture + its fine-sand normal map
  (Sobel strength 2.0, wraparound), diffuse white. The orange fine-sand
  texture is tinted to the trash-can chart `#e42c0f` (same generator and
  grain as the planter `#b92f15` texture).
- Sandstone is matte stone: roughness 0.90 + speckle texture + the
  speckle-derived normal map. The other 4 stones stay roughness 0.52
  with the speckle texture and no normal map.
- Any other (custom) hex is flat matte: roughness 0.90, linearised hex,
  no texture, no normal map.
- Chart hexes updated Dec 6, 2026: dark-green `#2e4744`, sandstone
  `#a48a70` (was `#1c3532` / `#c4b68b`).
- The base USDZs carry the texture prims (scope
  `/root/_materials/MatteTextures`: 12 fine-sand diffuse + 12 normal
  maps + the sandstone normal map) and the texture files (30 PNGs under
  `textures/`), and are themselves the treated default combo (Black lid
  / Greystone skirt / Black base for the 3000; Black / Black for the 1000;
  Black lid / Grey skirt / Black can for the 4000).
  `generate()` only switches connections and values per request.
  The 4000 base is itself the treated default combo (Black lid /
  Grey skirt / Black can).

Response: `application/octet-stream`, `Content-Disposition: inline`,
`Access-Control-Allow-Origin: *`.

## Deploy (Render, free tier)

Deploy this repo as a Python web service (see `render.yaml` — Blueprint).
`startCommand: python usdz_service.py`; the service binds `$PORT`.
Free tier sleeps after 15 min idle — keep it warm with a periodic
request to `/health` (first request after a sleep takes ~30–60 s to wake).

## Files

- `usdz_service.py` — the service (stdlib http.server + pxr)
- `trash-can-mill3000.usdz` — Mill 3000 base file, treated default
  combo (Black lid / Greystone skirt / Black base) with the matte
  textures embedded (15,677,114 bytes, MD5 `d42f8e731d0664f1fb3f24b381fb89df`).
  Lid-hole smoothing Dec 7, 2026: shade-smooth-by-angle 45 deg + Lid
  decimate 0.50 (rim ~102 segments, was 53) — the eDrawings STL fan
  triangulation around the lid opening no longer shows facet lines.
- `trash-can-mill500.usdz` — Mill 500 Above-Ground Trash Can base file,
  byte-identical to the Mill 3000 base (15,677,114 bytes, MD5
  `d42f8e731d0664f1fb3f24b381fb89df`): same geometry, sections
  (Lid, Skirt, Can) and treated default combo (Black lid / Greystone
  skirt / Black base). The 500 reuses the 3000's viewer GLB too
  (`d478b2_922d58fbcf9d4f43a887f0de0c1e7cfc.glb`), so no separate
  mill500 GLB is staged here.
- `trash-can-mill1000.usdz` — Mill 1000 base file (2 sections: Lid, Can),
  treated default combo (Black / Black) with the matte textures embedded
  (11,148,578 bytes, MD5 `558c1e944799db503835bf7b97c8d9a5`).
  Lid-hole smoothing Dec 7, 2026: shade-smooth-by-angle 45 deg + Lid
  decimate 0.50 (rim ~119 segments, was 60) — the eDrawings STL fan
  triangulation around the lid opening no longer shows facet lines.
  Collar fix Dec 7, 2026 (Dean: can colour went up onto the lid): split
  back to z=46.00" (collar belongs to the Lid); Can decimate 0.30 -> 0.50
  (vertical shaft lines gone).
- `trash-can-mill4000.usdz` — Mill 4000 Bear Resistant WITH SKIRT base
  file (3 sections: Lid, Skirt, Can; plus a stainless Door mesh, never
  recoloured), treated default combo (Black lid / Grey skirt `#929dbd` /
  Black can) with the matte textures embedded (16,407,496 bytes, MD5
  `ac0979def384ff3df9fb331f8c5832f3`). Built Dec 7, 2026 from the 3000
  body + skirt with the 4000 bear lid/door (the Lid/Door -58.93" drop is
  an object transform in the GLB, baked into the mesh for the base
  build); the collar's bottom 1.5" strip belongs to the Can (Dean: the
  strip reads as the can, so it follows the Can pick) and the rest of
  the collar stays Lid. Total height 50.25" = stock 3000. The bear-proof
  door assembly is a separate "Door" mesh in brushed stainless
  (metallic 1.0, roughness 0.32), excluded from the Lid pick in both
  the GLB and the service USDZ. Door-frame v4 Dec 7, 2026 (Dean: expand
  ~1" to the raised edge on the base outside trim): the frame is cut
  from the hood shell out to the measured raised edge (x ±8.00",
  z 37.51–49.51" on the skirt version), ~1.3" wide, and joined into
  the Door. Replaces the tall 2-section 4000 base (12,938,053 bytes,
  MD5 `03dbdb31ada7a9a10e4a4ce88fe3f225`, backed up in
  `~/workspace/mill4000-skirt-service/`).
- `trash-can-mill4000.glb` — Mill 4000 Bear Resistant WITH SKIRT viewer
  GLB (matte, stainless door; staged here so Wix Media Manager can fetch
  it; the live copy is on Wix:
  `d478b2_7ce36b0e87b64ddfa3463efa9e55acbb.glb`,
  3,194,712 bytes, MD5 `0bdfefa124f673eb69c2ebd0eadcb976`)
- `trash-can-mill3000.glb` — Mill 3000 viewer GLB (lid-hole smoothed,
  matte; staged here so Wix Media Manager can fetch it; the live copy
  is on Wix: `d478b2_922d58fbcf9d4f43a887f0de0c1e7cfc.glb`,
  2,630,468 bytes, MD5 `e0863cc0d605249ea542babe87085330`)
- `trash-can-mill1000.glb` — Mill 1000 viewer GLB (lid-hole smoothed,
  matte; staged here so Wix Media Manager can fetch it; the live copy
  is on Wix: `d478b2_2fd874775de14558a3c4ab967a1f7572.glb`,
  1,183,976 bytes, MD5 `20d003466cf22281c4bb746f22d0426f`)
- `stone-textures/` — 5 stone speckle PNGs (sandstone is the Dec 6, 2026
  `#a48a70` texture)
- `validate_service_output.py` — pxr validator for generated Mill 3000 output
- `validate_service_output_1000.py` — pxr validator for generated Mill 1000 output
- `requirements.txt` — `usd-core==26.11`
- `render.yaml` — Render Blueprint (free tier, `healthCheckPath: /health`)

## Self-contained

The base USDZ + textures live in this repo, so the service has no
runtime dependency on GitHub Pages or any other host.
