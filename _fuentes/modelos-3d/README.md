# Modelos 3D (.glb) de los productos

Los `.glb` de `_fuentes/modelos-3d/glb-procedurales/` son **aproximaciones procedurales** generadas desde las fotos recortadas
(`contendio/imagenes/*.webp`). Frente = la foto; reverso = liso (colores del borde, sin logos).

## Regenerar

```bash
python -m venv venv && venv/bin/pip install numpy pillow scipy opencv-python-headless
python _fuentes/modelos-3d/generar_glb.py              # todos
python _fuentes/modelos-3d/generar_glb.py bidon-20l    # uno
```

Parametros por producto (altura real en metros, metal/rugosidad, transparencia) en el dict `PRODUCTS` del script.
Los translucidos (essential, bidones) usan textura WebP con alfa (`EXT_texture_webp`) y `alphaMode=BLEND`.

## Reemplazar por modelos reales

Cuando haya modelos de escaneo (fotogrametria) o generados con IA: exportar a `.glb` (< ~1 MB, textura <= 1024 px),
guardarlos con el mismo nombre en `_fuentes/modelos-3d/glb-procedurales/` y listo; la pagina solo referencia la ruta.
Probar con <https://modelviewer.dev/editing/> o `_demo-3d.html`.
