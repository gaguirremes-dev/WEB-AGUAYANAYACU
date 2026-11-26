# Propuesta de rediseño: "Cielo luminoso"

Maqueta navegable: `http://127.0.0.1:8000/_propuesta-rediseno.html` (archivo `_propuesta-rediseno.html`, `noindex`, no está enlazado desde ninguna página).
Capturas: `_fuentes/rediseno/propuesta-desktop-*.png` y `propuesta-movil-*.png`.

## 1. Principios

1. **Una sola atmósfera**: cielo, agua y montaña del hero se prolongan en todo el sitio (recortes de `hero-fondo-*.webp`), sin bloques azul marino sólidos.
2. **Vidrio esmerilado sobre fondos claros**: tarjetas blancas translúcidas con blur, borde blanco fino y sombra suave teñida de navy.
3. **Titulares de dos tonos**: navy `#102F5E` + cielo, tipografía Inter 900 con tracking apretado, igual que el hero.
4. **Divisores de agua**: cada sección entra con una ola SVG del color de su fondo (sin imágenes pesadas).
5. **Movimiento contenido**: reveal suave al hacer scroll, un parallax leve y hover con elevación. Todo es opcional: sin JS o con `prefers-reduced-motion` la página se ve completa.

## 2. Tokens

| Grupo | Valores |
|---|---|
| Navy | `#0A1540` (900), `#102F5E` (800, títulos/CTA), `#164B88` (700, hover) |
| Cielo | `#12A0F0` (acento del hero, solo texto grande/decorativo), `#1288E4` (acento display sobre claro), `#0A6DB8` (texto pequeño y enlaces, 4.9:1 sobre hielo) |
| Hielo | `#F6FBFF`, `#EAF6FE` (fondo base), `#D6EEFC`, `#BFE3F8` |
| Texto | títulos `#102F5E`, cuerpo `#34507A` (aprox. 7:1 sobre hielo) |
| WhatsApp | botón `#0E7A3C` con texto blanco (el verde `#25D366` queda solo en el flotante) |
| Tipografía | **Inter** (la misma del sitio, pesos 300-900). H2: `clamp(2.5rem, 7vw, 4.6rem)`, 900, -0.03em. Cuerpo 16-19 px, interlineado 1.6 |
| Radios | 12 / 20 / 28 / 40 px / pill |
| Sombras | sm `0 4 14 /8%`, md `0 10 30 /12%`, lg `0 24 60 /18%` (navy) |
| Espaciado | escala 4-8-16-24-40-64-96; sección `clamp(4.5rem, 9vw, 7.5rem)` |
| Vidrio | `rgba(255,255,255,.72)` + `blur(16px) saturate(1.3)` + borde `rgba(255,255,255,.75)` |

## 3. Componentes

Nav pill + CTA (ya existe en el hero) · eyebrow con filetes · H2 dos tonos · botones (sólido navy, vidrio, WhatsApp) · tarjeta de vidrio · ola divisora · franja de confianza (4 tarjetas) · tarjeta de producto (con badge, "Más popular", selección) · panel/modal de detalle (stage + info + specs + características + CTAs + navegación) · lista de beneficios en píldoras · tarjeta de contacto · formulario · acordeón FAQ · footer en tarjeta de vidrio · flotante WhatsApp.

## 4. Antes → después por sección

| Sección | Antes | Después |
|---|---|---|
| Barra de cifras | Bloque navy con contadores (incluye "85+ distribuidores" y "24 h") | **Eliminada** y sustituida por la franja de confianza con los 4 beneficios ya redactados (DIGESA, pH, despacho, 100% natural). No reutilicé las cifras: no pude verificarlas, conviene que las confirmes |
| La Leyenda | Texto centrado sobre foto oscura al 25% | Foto de la cascada Yanayacu en tarjeta grande de esquina curva + chips de vidrio "Yana / Yacu", cita con filete cielo y texto al lado |
| Productos | Carrusel infinito con tarjetas navy (autoscroll) | Cuadrícula 3x2 en escritorio y carrusel con snap en móvil. Escenario claro con degradado de agua, tarjeta seleccionada resaltada, sin autoscroll (mejor accesibilidad y rendimiento) |
| Modal de producto | Panel navy opaco con borde cian | Panel de vidrio sobre foto de agua, imagen que "flota" suavemente, fichas blancas, CTAs WhatsApp / contacto, flechas y puntos |
| Pureza / Beneficios | Dos bloques navy con vídeo y fotos | No incluidos en la maqueta. Propuesta: fundir "Beneficios" en la franja de confianza y mantener "Pureza" como dúo de fotos con esquinas redondeadas sobre fondo hielo (no cambia el contenido) |
| Socios B2B | Gradiente navy, lista con checks cian, caja de producto | Gran tarjeta con foto del río, panel de vidrio con la misma copy y beneficios en píldoras blancas, caja 20 L sobre el agua |
| Contacto | Fondo navy, formulario oscuro | Foto de agua a pantalla completa con parallax leve, tarjetas de vidrio para teléfono/correo/dirección/WhatsApp y formulario con los mismos campos, etiquetas visibles y foco claro |
| Footer | Navy, texto al 25-45% de opacidad (contraste bajo) | Tarjeta de vidrio sobre foto, texto navy legible, mismos enlaces (incluye Privacidad, Términos, Libro de Reclamaciones) |
| Landing | Cabecera navy, bloques de texto sobre navy | Migas + H1 dos tonos + bidones sobre escenario claro + bloques alternados + FAQ en `<details>` (copy tomada de `bidones-de-agua.html`) |

## 5. Reglas de movimiento

- Reveal `y: 28 -> 0`, `opacity 0 -> 1`, 0.8 s, `power2.out`, una sola vez (`ScrollTrigger once`).
- Parallax: solo la foto de la leyenda (-9%) y el fondo del contacto (-6%), con `scrub`.
- Hover (solo dispositivos con puntero): elevación de 3-8 px, desplazamiento de la flecha 3-4 px.
- Imagen del modal: flotación de 10 px en 5 s.
- Sin vídeo ni marquee infinito fuera del hero. Con `prefers-reduced-motion` no se registra ningún tween ni animación CSS.
- El contenido es visible por defecto en CSS; GSAP solo añade el `from`. Si falla la CDN, nada queda oculto.

## 6. Accesibilidad

- Texto de cuerpo >= 4.5:1; enlaces/etiquetas pequeñas en `#0A6DB8`; el cielo `#12A0F0` solo en titulares grandes.
- Foco visible de 3 px (`outline` cielo) en todos los controles; la tarjeta de producto usa un `<button>` real con área clicable ampliada.
- Etiquetas `<label>` reales en el formulario (antes eran solo texto sin asociar); `aria-live` en el panel de detalle; `alt` en todas las imágenes de producto.
- Los emojis de los badges (⚡ 💧 📦) se sustituyen por texto (pH, litros, ml).
- Pendiente de validar con herramienta: contraste sobre áreas con foto (formulario y tarjetas de vidrio sobre agua).

## 7. Esfuerzo para implementarlo de verdad

Alcance: `index.html` + 5 landings (`agua-alcalina`, `agua-en-caja`, `bidones-de-agua`, `delivery-agua-chiclayo`, `distribuidores`) + 2 legales.

| Paso | Estimado |
|---|---|
| 1. Pasar tokens y componentes a `tailwind.config` / CSS compartido (`assets/site.css`) | 0.5 día |
| 2. Reconstruir secciones de `index.html` (leyenda, productos, modal, socios, contacto, footer) conservando IDs y JS (`openProductModal`, formulario, hCaptcha) | 1.5-2 días |
| 3. Plantilla de landing y regenerarla en las 5 páginas (hoy son HTML casi duplicado) | 1 día |
| 4. Páginas legales y de reclamaciones (ligeras) | 0.5 día |
| 5. QA: móvil 390/768/1440, contraste, Lighthouse, navegación por teclado, formulario | 1 día |
| **Total** | **aprox. 4.5-5 días** |

Riesgos:
- **Tailwind por CDN** (`cdn.tailwindcss.com`) compila en el navegador: ya penaliza el rendimiento y no es recomendable en producción. Aprovechar el rediseño para compilar un CSS estático (Tailwind CLI) es lo ideal; añade ~0.5 día pero mejora LCP.
- `backdrop-filter` en muchas tarjetas es costoso en móviles modestos: limitarlo a las tarjetas visibles, con fallback de fondo blanco opaco al 90%.
- La foto de fondo 1920 se reutiliza en B2B, contacto y footer (una sola descarga en caché), pero debe ir con `loading="lazy"`.
- Cifras de la barra actual (85+, 24 h) y la afirmación "Cumple Ley 29733" necesitan confirmación del cliente antes de volver a publicarse.
- La imagen oficial del Libro de Reclamaciones (tarjeta INDECOPI) debe mantenerse tal cual en el footer real; en la maqueta uso un botón equivalente.
- Los 3 flujos que tocan PHP/hCaptcha/cPanel (`.cpanel.yml`, formulario de reclamaciones) no cambian, pero hay que repetir pruebas tras el cambio de markup.

## 8. Direcciones alternativas (solo descritas, no construidas)

**B. "Azul profundo premium"**: vuelve al navy como protagonista, pero refinado: gradientes `#0A1540 -> #102F5E`, vidrio oscuro, acentos cielo y detalles dorados/plata finos. Más "marca de lujo", menos coherente con el hero luminoso (habría que oscurecer el hero o cortarlo con una transición). Riesgo: pesadez visual y contraste de texto fino.

**C. "Orgánico / natural"**: paleta arena + verde selva + azul agua, formas orgánicas (blobs, bordes irregulares), fotografía de naturaleza más grande (cascada, selva) y tipografía con un serif para titulares. Transmite origen y pureza; necesita más fotos y se aleja más del hero actual.

**D (opcional). "Mínimo editorial"**: fondo blanco, mucho aire, fotos a sangre y tipografía grande monocroma. Es la más rápida y ligera, pero pierde la calidez y el efecto agua.
