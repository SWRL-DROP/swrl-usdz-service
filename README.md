# Mill 3000 on-demand USDZ service

Builds a Mill 3000 in-ground trash can USDZ in the exact colours requested,
on the fly — one base file covers all 17^3 = 4,913 Lid x Skirt x Can
combinations. No pre-baked files, no Blender re-export per request:
each request patches the base USDZ's three materials and re-zips it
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

- `GET /` → 200 `mill3000-usdz ok`
- `GET /health` → 200 `ok` (Render health check)
- `GET /usdz?lid=<hex|stone-slug>&skirt=...&can=...`
- `GET /ar/mill3000-<lid>-<skirt>-<can>.usdz` — same thing, with
  `.usdz` in the path (iOS Quick Look needs it). Example:
  `/ar/mill3000-3d8274-stone-millstone-1487d8.usdz`

Colour values: flat = bare 6-hex without `#` (any hex, custom colours
allowed), stone = `stone-<slug>` where slug is one of
`greystone`, `sandstone`, `millstone`, `greenstone`, `bluestone`.
Missing or invalid values default to chart black `#21252e`.

Response: `application/octet-stream`, `Content-Disposition: inline`,
`Access-Control-Allow-Origin: *`.

## Deploy (Render, free tier)

Deploy this repo as a Python web service (see `render.yaml` — Blueprint).
`startCommand: python usdz_service.py`; the service binds `$PORT`.
Free tier sleeps after 15 min idle — keep it warm with a periodic
request to `/health` (first request after a sleep takes ~30–60 s to wake).

## Files

- `usdz_service.py` — the service (stdlib http.server + pxr)
- `trash-can-mill3000.usdz` — base file, all-black with stone textures
  embedded (6,700,993 bytes, MD5 `d66e6579bc2d41e2163ad4b3dd12b086`)
- `stone-textures/` — 5 stone speckle PNGs (task chart hexes)
- `validate_service_output.py` — pxr validator for generated output
- `requirements.txt` — `usd-core==26.11`
- `render.yaml` — Render Blueprint (free tier, `healthCheckPath: /health`)

## Self-contained

The base USDZ + textures live in this repo, so the service has no
runtime dependency on GitHub Pages or any other host.
