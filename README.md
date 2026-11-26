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
│   ├── imagenes/              Optimized images (WebP): products, hero-*, og-image.jpg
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

## Design system ("Cielo luminoso")

`contendio/css/site.css` holds the tokens (`:root`: navy / sky / ice colours, radii, shadows, glass, wave masks) and every component below the hero. All classes are namespaced `y-*` so they never collide with the hero CSS or Tailwind; the hero and navbar keep their own inline CSS in `index.html`. Body gets `class="y-site"`.
To add a section: `<section class="y-sec y-sec--white"><div class="y-wrap">...</div></section>`. Background variants: `y-sec--ice | --white | --sky | --photo` (photo sections add `y-sec--in` and set `--wave-bg` to the previous colour); wave shape `y-sec--w2 / --w3`. Typography: `y-eyebrow`, `y-h2` (wrap the accent word in `<em>`), `y-lead`. Cards `y-glass`, buttons `y-btn y-btn--solid|glass|wa`, forms `y-label`/`y-input`/`y-check`, footer `y-foot*`. Mark elements `y-rv` to get the GSAP scroll reveal (content is visible without JS and with reduced motion). Product modal markup is rendered by `renderProductModal()` in `index.html` from the `PRODUCTS` data.

**Inner pages** (landing: `agua-alcalina`, `agua-en-caja`, `bidones-de-agua`, `distribuidores`, `delivery-agua-chiclayo`; legal: `politica-de-privacidad`, `terminos-y-condiciones`) share `site.css` only. Landing = `y-sec--head` header (`y-crumbs`, `y-land` + `y-fig`) -> `y-cards` content -> `y-rgrid` related products -> `y-faq` (`<details>`) + `y-cta` -> `y-links`, then the `y-foot` footer; navigation is `y-nav` (hamburger below 1100px, small inline JS). Legal = same header + one `y-glass y-prose` card (~72ch). Keep every SEO tag/JSON-LD intact when restyling.

## Deploy

`.cpanel.yml` copies an explicit list of files to the web root. If you add a new public page or folder, add it there, otherwise it will not be published. Also add new pages to `sitemap.xml`.

## Conventions

- Optimized assets in `contendio/`; masters in `_fuentes/`.
- Product images: `<name>-<size>.webp` with transparent background.
- Every new page needs a unique title, meta description, canonical, one H1, and an entry in `sitemap.xml`.
