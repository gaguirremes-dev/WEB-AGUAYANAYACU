# Agua Yana Yacu — sitio web

Static site (HTML + Tailwind CDN + GSAP on the home; inner pages are plain HTML + `site.css`, no Tailwind/GSAP) with a PHP complaints book. Host: cPanel (LiteSpeed). Canonical URL: `https://aguayanayacu.com`.

## Structure

```
/                              Public web root (URLs must not change: they are indexed)
├── index.html                 Home
├── bidones-de-agua.html       SEO landing pages
├── agua-alcalina.html
├── agua-en-caja.html
├── distribuidores.html
├── delivery-agua-chiclayo.html
├── politica-de-privacidad.html  Legal pages (linked from every footer)
├── terminos-y-condiciones.html
├── libro-de-reclamaciones.php Complaints book (PHP, SMTP + PDF)
├── config.smtp.example.php    Template. The real config.smtp.php lives only on the server (gitignored)
├── robots.txt · sitemap.xml · .htaccess
├── favicon* · apple-touch-icon.png
├── contendio/                 Site assets
│   ├── css/site.css           Shared design system ("Cielo luminoso"), linked by index.html and the inner pages
│   ├── imagenes/              Optimized images (WebP): products, hero-*, og-image.jpg (also the poster/fallback of the 3D viewers)
│   ├── js/model3d.js          Lazy 3D product viewers (see "3D product viewers")
│   ├── modelos3d/             Web GLBs: bottle-625ml, bidon-7l, bidon-20l, lata, caja-20l (0.9-1.8 MB each)
│   ├── vendor/model-viewer.min.js  @google/model-viewer 3.5.0 (self-hosted, loaded lazily)
│   ├── logo/                  yana-yacu-logo.png (white), yana-yacu-logo-azul.webp (navy, navbar)
│   └── video/                 Web-optimized videos (*-web.mp4) + hero-agua.{webm,mp4} (hero background loop)
├── Libro-reclamaciones/       PDFs and card images for the complaints book
└── reclamaciones/             Runtime data of the complaints book (records are gitignored)

_fuentes/                      Master files. NOT deployed
├── productos-originales/      Original product PNGs (black background)
├── videos-originales/         Original uncompressed videos
└── hero/                      Hero masters: background PNG (river + waterfall) and approved mockup
docs/                          Internal documentation. NOT deployed (SEO-AUDIT.md)
```

## Hero (index.html, `#inicio`)

Background `hero-fondo-1920.webp` / `-960.webp` and three bottles share one aspect-ratio "art board" (1672/941), so the bottles stay on the rock at every viewport. To change the bottles, replace these transparent WebP files keeping the names: `contendio/imagenes/hero-botella-centro.webp`, `hero-botella-izq.webp`, `hero-botella-der.webp` (currently copies of real product images). Fine-tune position/size/tilt with `--x --b --w --r` on each `.hb` in the HTML. Masters live in `_fuentes/hero/`.

**Hero motion (video, desktop only).** `contendio/video/hero-agua.webm` (VP9) and `hero-agua.mp4` (H.264), 1920x1080, 6 s seamless loop, hold ONLY the moving water (waterfall falling + river flowing left to right) over the background photo; everything else in each frame is bit-identical to `hero-fondo-1920.webp`. The `<video class="hero-bg-video">` sits right after `<img class="hero-bg">` with the same box and `scale: 1.03`, above the photo and below bottles and rock, so the photo stays the poster/LCP element and the bottles are live layers on top. JS (end of `index.html`) loads it only after `load` + idle, at >=1024px, without `prefers-reduced-motion` or `saveData`; it fades in (1 s) once playing, pauses when the hero is off-screen or the tab is hidden, and on any error the poster simply stays. Below 1024px no video is requested (`preload="none"`, `display:none`).
To regenerate (if the background photo changes): masks + water layers come from AI clips (`_fuentes/hero/clips-ia/`), registered to the still with ECC, composited only inside feathered water masks, and the waterfall is a downward-scrolling detail texture. Keep outputs <= ~1.2 MB (crf 21 H.264 / VP9 crf 34). The old CSS-only plan B (`.hero-fx`) is archived in `_fuentes/ideas/hero-fx-css/`.

## 3D product viewers (home product cards + modal; also the related-product cards of `agua-alcalina`, `agua-en-caja`, `bidones-de-agua`)

`contendio/js/model3d.js` puts a `<model-viewer>` over the product image of every stage marked `data-model="<key>"` (keys: `essential`, `bidon7`, `bidon20`, `lata`, `caja`; the product modal calls `Y3D.mount(stage, key)` after each render). The `<img>` stays in the HTML as poster, no-JS content and fallback.
- **Interaction:** drag/touch orbit only. `disable-zoom`, `disable-pan`, no controls; the wheel is not captured and `touch-action: pan-y` keeps vertical touch scrolling. The polar angle is limited so the model cannot flip under the floor. **Exception:** in the home product carousel below 900 px the viewer has no camera-controls (it only auto-rotates) so a horizontal swipe scrolls the carousel; drag-to-orbit stays in the modal and on desktop.
- **Loading:** nothing is requested at page load (hero / LCP untouched). model-viewer (`contendio/vendor/`, 0.9 MB) and a GLB load when a stage is within 300 px of the viewport; a viewer far off-screen is removed after 4 s to free its WebGL context. Skipped on `saveData` / 2g and when WebGL is missing; `prefers-reduced-motion` disables auto-rotation. Load error or a 25 s timeout puts the image back.
- **Water in the bottles:** the 625 ml, 7 L and 20 L GLBs show clear blue water up to the shoulder. A transparent mesh *inside* a transmissive PET is hidden by the PET's depth write, and an opaque one looks milky, so the water is a thin alpha-blended shell (vertex colour + alpha: deeper blue toward the bottom) lying 0.16 mm *outside* the PET, with the label ring (+2 px) above it so labels stay opaque and untinted, plus a thin, soft meniscus band (alpha fades to 0 at both edges, no hard ring) on its own node. The glTF clip `water` (4 s seamless loop: tilt + bob of the band, no textures) always plays; the amplitude is bounded by the container radius (band edge moves at most ~0.6 mm vertically, tilt = 0.6 mm / radius, capped at 1.1 deg) so the band can never cross the wall; the drag speed-up only changes playback speed; right after a drag it runs up to 3x faster for ~1.5 s and settles back. With `prefers-reduced-motion` it is paused on frame 0. The can and the box have no water. Fill level and look per model: `water=dict(row=..., look="D")` in `CFG` of `_fuentes/modelos-3d/replicas/build/build_round.py` (row = front-photo row; looks in `WATER_LOOKS` of `parts_more.py`).
- **20 L box (`caja`):** the model is the open box with the refill bag. A pulsing hand button (`.y-cue`, aria-label "Toca la caja") and a tap on the model play the `bag-out` animation (the bag leaves through the top and stands beside the box); the button then becomes an undo arrow ("Guardar la bolsa") and tapping again puts the bag back. A drag never triggers it (6 px / 600 ms threshold).
- **Replace a GLB:** overwrite `contendio/modelos3d/<file>.glb` (names in `MODELS` at the top of `model3d.js`). The site models are built from `_fuentes/modelos-3d/replicas/` with `python build/export_web.py` (textures downscaled, KHR_mesh_quantization; no external tools). Any GLB works; keep it under ~1.5 MB, origin at the base centre, front toward +Z, metres. For the box the clip must be named `bag-out`. The premium bottle (R-Kuperat) has no model and keeps its image.

## Design system ("Cielo luminoso")

`contendio/css/site.css` holds the tokens (`:root`: navy / sky / ice colours, radii, shadows, glass, wave masks) and every component below the hero. All classes are namespaced `y-*` so they never collide with the hero CSS or Tailwind; the hero and navbar keep their own inline CSS in `index.html`. Body gets `class="y-site"`.
To add a section: `<section class="y-sec y-sec--white"><div class="y-wrap">...</div></section>`. Background variants: `y-sec--ice | --white | --sky | --photo` (photo sections add `y-sec--in` and set `--wave-bg` to the previous colour); wave shape `y-sec--w2 / --w3`. Typography: `y-eyebrow`, `y-h2` (wrap the accent word in `<em>`), `y-lead`. Cards `y-glass`, buttons `y-btn y-btn--solid|glass|wa`, forms `y-label`/`y-input`/`y-check`, footer `y-foot*`. Mark elements `y-rv` to get the GSAP scroll reveal (content is visible without JS and with reduced motion). Product modal markup is rendered by `renderProductModal()` in `index.html` from the `PRODUCTS` data.

**Inner pages** (landing: `agua-alcalina`, `agua-en-caja`, `bidones-de-agua`, `distribuidores`, `delivery-agua-chiclayo`; legal: `politica-de-privacidad`, `terminos-y-condiciones`) share `site.css` only. Landing = `y-sec--head` header (`y-crumbs`, `y-land` + `y-fig`) -> `y-cards` content -> `y-rgrid` related products -> `y-faq` (`<details>`) + `y-cta` -> `y-links`, then the `y-foot` footer; navigation is the same shared `nav#navbar` as the home (plain CSS in `site.css`: `.nav-pill`, `.nav-link`, `.nav-cta`, mobile hamburger below 768px). On inner pages it ships as `class="nav-solid" data-nav-static` (always frosted white, logo visible, root-relative links such as `/#productos`, no active link) plus a small inline hamburger script; on the home it starts transparent over the hero and `nav-solid` is toggled on scroll. `y-sec--head` pads for the fixed bar height. Legal = same header + one `y-glass y-prose` card (~72ch). Keep every SEO tag/JSON-LD intact when restyling.

## Deploy

`.cpanel.yml` copies an explicit list of files to the web root. If you add a new public page or folder, add it there, otherwise it will not be published. Also add new pages to `sitemap.xml`.

## Conventions

- Optimized assets in `contendio/`; masters in `_fuentes/`.
- Product images: `<name>-<size>.webp` with transparent background.
- Every new page needs a unique title, meta description, canonical, one H1, and an entry in `sitemap.xml`.
