# Mill 3000 + Mill 1000 on-demand USDZ service

Builds a Mill 3000 or Mill 1000 in-ground trash can USDZ in the exact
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
- Mill 4000 Bear Resistant (2 sections: Lid, Can):
  - `GET /usdz4000?lid=<hex|stone-slug>&can=...`
  - `GET /ar/mill4000-<lid>-<can>.usdz` — example:
    `/ar/mill4000-stone-greenstone-21252e.usdz`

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
  / Greystone skirt / Black base for the 3000; Black / Black for the 1000
  and the 4000).
  `generate()` only switches connections and values per request.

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
- `trash-can-mill1000.usdz` — Mill 1000 base file (2 sections: Lid, Can),
  treated default combo (Black / Black) with the matte textures embedded
  (10,789,208 bytes, MD5 `b240c8d1e72c1a4a74349c7704e34abb`).
  Lid-hole smoothing Dec 7, 2026: shade-smooth-by-angle 45 deg + Lid
  decimate 0.50 (rim ~119 segments, was 60) — the eDrawings STL fan
  triangulation around the lid opening no longer shows facet lines.
- `trash-can-mill4000.usdz` — Mill 4000 Bear Resistant base file
  (2 sections: Lid, Can), treated default combo (Black / Black) with the
  matte textures embedded (12,207,438 bytes,
  MD5 `9db692347b962374ae8f3f78793cbadc`). Built Dec 7, 2026 from Dean's
  Mill_4000.stl (89,366 tris, metres, 34" x 39" x 109.2" tall); split
  Lid / Can at z=95.00" (collar belongs to the Can); shade-smooth-by-angle
  45 deg; Lid decimate 0.50 / Can 0.30.
- `trash-can-mill3000.glb` — Mill 3000 viewer GLB (lid-hole smoothed,
  matte; staged here so Wix Media Manager can fetch it; the live copy
  is on Wix: `d478b2_922d58fbcf9d4f43a887f0de0c1e7cfc.glb`,
  2,630,468 bytes, MD5 `e0863cc0d605249ea542babe87085330`)
- `trash-can-mill1000.glb` — Mill 1000 viewer GLB (lid-hole smoothed,
  matte; staged here so Wix Media Manager can fetch it; the live copy
  is on Wix: `d478b2_49fed1e8245448b2b39a50a9ae0e166e.glb`,
  1,032,960 bytes, MD5 `4c971c18c5d98c43277167877477a00a`)
- `trash-can-mill4000.glb` — Mill 4000 Bear Resistant viewer GLB
  (matte; staged here so Wix Media Manager can fetch it; the live copy
  is on Wix: `d478b2_bf552d4085604575b7b791742bddebf6.glb`,
  1,568,524 bytes, MD5 `0311e9bdd421df0be7fb69a0980c1890`)
- `stone-textures/` — 5 stone speckle PNGs (sandstone is the Dec 6, 2026
  `#a48a70` texture)
- `validate_service_output.py` — pxr validator for generated Mill 3000 output
- `validate_service_output_1000.py` — pxr validator for generated Mill 1000 output
- `requirements.txt` — `usd-core==26.11`
- `render.yaml` — Render Blueprint (free tier, `healthCheckPath: /health`)

## Self-contained

The base USDZ + textures live in this repo, so the service has no
runtime dependency on GitHub Pages or any other host.
