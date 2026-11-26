# Auditoría SEO — aguayanayacu.com

Fecha: 2026-11-25 · Alcance: todo Perú, sede principal Chiclayo (planta de producción) · Modelo de negocio: despacho y reparto, sin atención en local.

## 1. Resumen

El sitio es rastreable e indexable: no hay bloqueos. Los problemas eran de **medición (no hay Analytics)**, de **peso de archivos** (imágenes de 8 MB, video de 8 MB), de **versiones duplicadas del dominio** y de **una sola página** para todas las búsquedas. Se corrigió todo lo que se puede hacer desde el código. Lo que falta depende de consolas externas (Search Console, Analytics, Google Business Profile) y de datos del negocio (precios, cobertura).

Nada de esto garantiza posiciones ni plazos: Google puede tardar de días a semanas en indexar.

## 2. Estado por fase

| Fase | Elemento | Estado | Evidencia | Acción | Prioridad |
|---|---|---|---|---|---|
| F1 | Google Analytics 4 | ❌ | Sin `gtag`/GTM en el HTML publicado | 👤 Pasar ID `G-…` y agregar etiqueta + eventos | P1 |
| F1 | Política de Privacidad | ❌ | Enlaces con `href="#"` | Redactar y publicar la página (mencionar analítica) | P2 |
| F2 | Search Console | 👤 | Requiere cuenta | Verificar dominio y enviar sitemap | P1 |
| F2 | Google Business Profile | 👤 | Requiere cuenta | Crear como negocio de servicio a domicilio, dirección oculta | P1 |
| F2 | Coherencia NAP | ✅ | Web, pie y JSON-LD coinciden | — | — |
| F3 | robots.txt / noindex | ✅ | `Allow: /`, sin noindex ni X-Robots-Tag | — | — |
| F3 | Versiones del dominio | ⚠️→✅ | `http`, `https`, `www` respondían 200 sin redirigir | `.htaccess` con 301 creado (pendiente de subir) | P1 |
| F3 | Sitemap | ✅ | 7 URLs, `lastmod` al día | Reenviar en Search Console | P2 |
| F4 | Title y description | ✅ | 57 y 157 caracteres, con palabra clave | — | — |
| F4 | H1 | ✅ | "Agua de Mesa Premium que Enamora" | — | — |
| F4 | alt de imágenes `POST_1/3` | ⚠️ | Genéricos | Ver qué muestran y describirlos | P3 |
| F5 | Páginas por intención | ✅ | 5 páginas nuevas (ver sección 3) | Completar con precios y cobertura | P2 |
| F6 | Peso de imágenes/video | ✅ | POST: 8 MB → ~140 KB; video hero: 8 MB → 1,2 MB | — | — |
| F6 | Imágenes con ancho/alto | ✅ | Atributos agregados | — | — |
| F6 | Imagen inexistente (404) | ✅ | `fondoagua.png` referenciada y borrada | Referencia eliminada | P3 |
| F6 | JSON-LD | ✅ | `areaServed` Perú, región Lambayeque, 5 productos | Sin precio: ver nota | P3 |
| F6 | Tailwind por CDN | ⚠️ | `cdn.tailwindcss.com` bloquea el render | Compilar CSS propio (mejora LCP) | P2 |
| F7 | Búsqueda con IA | ✅ | Rastreable e indexable; no requiere `llms.txt` | — | — |

## 3. Páginas nuevas (F5)

| URL | Palabra clave principal | Intención |
|---|---|---|
| `/bidones-de-agua.html` | bidón de agua 20 litros / 7 litros | Transaccional |
| `/agua-alcalina.html` | agua alcalina pH 8.5 / R-Kuperat Energy Drink | Informativa y comercial |
| `/agua-en-caja.html` | agua en caja 20 litros | Comercial |
| `/distribuidores.html` | distribuidor de agua embotellada Perú | B2B |
| `/delivery-agua-chiclayo.html` | delivery de agua en Chiclayo | Transaccional local |

Cada una tiene título y descripción únicos, un H1, canonical, migas de pan con JSON-LD, preguntas frecuentes y enlaces internos. Están enlazadas desde el pie de la home y desde el modal de producto. No incluyen precios, zonas ni plazos: dicen "consulta por WhatsApp".

## 4. Cambios aplicados al código

- `index.html`: título, descripción, H1, párrafo del hero, JSON-LD, dimensiones de imágenes, poster del video, enlaces a páginas nuevas, nuevo modal de producto.
- `.htaccess` (nuevo): redirección 301 a `https://aguayanayacu.com`.
- `sitemap.xml`: 7 URLs.
- Páginas nuevas (5) y `contendio/imagenes/og-image.jpg` (imagen para compartir).
- Optimizados: `post-1.webp`, `post-3.webp`, `imagen-leyenda.webp`, `hero-poster.webp` y los 3 videos `*-web.mp4`.
- Eliminadas (recuperables con git): imágenes sin uso y las originales pesadas de `POST_1`, `POST_3` e `Imagen Leyenda`.

## 5. Pendientes manuales 👤

1. **Subir todo al servidor** y probar `curl -sIL http://www.aguayanayacu.com`: debe dar un 301 a `https://aguayanayacu.com/` y luego 200. Si hay un bucle, borrar `.htaccess` del servidor.
2. **Search Console:** agregar propiedad de tipo Dominio (registro TXT en DNS), enviar `sitemap.xml` y pedir indexación de la home y de las 5 páginas nuevas.
3. **Google Business Profile:** negocio de servicio a domicilio, **sin** marcar "los clientes visitan mi negocio", dirección oculta, hasta 20 zonas de servicio (Chiclayo, José Leonardo Ortiz, La Victoria, Lambayeque, Pimentel y siguientes), horarios iguales a los del sitio, fotos reales de planta, productos y vehículos. La verificación puede pedir un video.
4. **GA4:** crear la propiedad, pasar el ID `G-…`, vincularla con Search Console y definir eventos clave (clic en WhatsApp, llamada, formulario).
5. **Datos del negocio** para completar las páginas: precios o rangos, cobertura por distrito y tiempos de entrega, condiciones para distribuidores. Confirmar el horario Lun–Vie 08:00–18:00, que viene solo del JSON-LD.
6. **Páginas legales:** Privacidad, Términos y DIGESA siguen en `#`.
7. **Compartir enlace:** refrescar la vista previa en el depurador de Facebook.
8. Opcional: Bing Webmaster Tools (importable desde Search Console).

## 6. Qué medir y cuándo

Revisar cada 2 a 4 semanas al inicio: páginas indexadas, consultas y clics en Search Console, Core Web Vitals (LCP ≤ 2,5 s, INP ≤ 200 ms, CLS ≤ 0,1) y eventos de contacto en GA4. Los datos tardan semanas en acumularse.

## 7. Notas

- Los videos y PNG originales están en `_fuentes/` y ya no se publican: `.cpanel.yml` copia solo los archivos del sitio.
- El JSON-LD de producto no tiene precio, así que no genera resultado enriquecido de producto; es esperable.
