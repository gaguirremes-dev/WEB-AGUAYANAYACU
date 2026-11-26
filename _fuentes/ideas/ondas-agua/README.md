# Water ripples (WebGL) — parked idea

Not used in the site; kept for reuse in another project. NOT deployed (lives in `_fuentes/`).

`demo-ondas.html`: self-contained WebGL wave-equation simulation (no libraries) that refracts a background image; mouse trail, click drops, optional automatic drops, fallback to static image. Tuning constants (`P`, `STEP`, `SUBSTEPS`, `WATERLINE`) are at the top of the script; each canvas crop is set with `data-crop="y0,y1,cx"`.

Open it through a local server from the repo root (e.g. `python -m http.server 8000`) at `/_fuentes/ideas/ondas-agua/demo-ondas.html`. The image path (`../../../contendio/imagenes/hero-fondo-1920.webp`) must be adjusted when moving the file.
