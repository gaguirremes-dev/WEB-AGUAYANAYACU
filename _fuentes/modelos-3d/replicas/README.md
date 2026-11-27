# Replicas 3D Yana Yacu (internal, not deployed)

Textured GLB replicas traced from the product photos (front + back + extra references).

View: <http://127.0.0.1:8000/_fuentes/modelos-3d/replicas/demo-replicas.html>
(model-viewer 3.5.0 vendored in `vendor/`).
Regenerate: `build/build_all.py` (env `LABEL=B` = earlier "Analisis quimico" back photo instead of the sheets' label, `GLASS=blend` = alpha PET).
Screenshots: `build/shoot.py` (`TURN=1` = 8-azimuth + top + bottom turntable, montages in `preview/turntable-*.png`). Silhouette QA: `build/silhouette_check.py <model>`.

## Models

| File | What | Source |
|---|---|---|
| `bottle-625ml.glb` | 625 ml PET bottle | silhouette of the front photo; front label art = front photo; label wrap (left / back / right) = `essential-625ml` 6-view sheet; lateral panel photo = lower-body side relief; star base = bottom view of the 6-view sheet |
| `bidon-7l.glb` | 7 L bottle + handle | own front photo (silhouette + front label); 4-view turnaround sheet for sides, back, label wrap and body side texture; handle loop traced from front + strap thickness from the side views; cap top / star base reused from the 625 ml (user instruction, inference, NOT a photo of the 7 L base) |
| `bidon-20l.glb` | 20 L returnable bottle + lever tap | front/back photos + 20 L reference sheet (base, cap) |
| `lata.glb` | energy drink can | printed body from front + back photos (flanks from the undistorted centre of the back photo, colour-matched row-wise at both seams); lid, seam, tab, rivet, bottom dome rebuilt from the lid / bottom reference photos |
| `caja-20l.glb` | 20 L box, lid always open, refill bag inside (animated) | see below; `caja-20l-cerrada.glb` = closed variant, unlisted |
| `bolsa-recarga-20l.glb` | refill bag with the box tap | **proposed** design |

Metres, origin at the base centre, front = +Z.

## Box (`caja-20l.glb`)
* **Lid:** a real 3 mm cardboard slab hinged on the back top edge, opened 105 deg: printed outer face (Recrear lid panel), plain kraft inner face and four edge strips; wall tops have rim strips and the inner faces of the walls and floor are modelled, so nothing is culled from any angle (checked on the 8-azimuth + top turntable). The earlier lid had its inner face duplicated facing the wrong way (that was the "one side only" bug).
* **Lid art orientation:** the Recrear sheet stacks the lid panel above the front panel, so the image bottom is the box front edge; the art reads upright from above with the box front toward you and is not mirrored. Because the lid is hinged at the back, from behind the opened lid the art is necessarily upside-down (180 deg, not mirrored). `LID_FLIP = True` in `build_box.py` rotates it 180 deg if you prefer it upright from behind.
* **Bag-out animation:** clip `bag-out` (bag node translation + rotation, `tap_hole` scale, `tap` scale). Path: straight up through the open top, over the right wall, down to the floor beside the box (centre offset 0.346 m, gap about 4 cm), both resting on the same floor plane, leaning into the move, ending turned 14 deg toward the viewer and 3 deg back. The page scrubs `currentTime` with a 1.2 s ease-out tween (clamped just below the clip length because `currentTime == duration` wraps to 0). Click/tap on the model (hit-tested, ignored after > 6 px drag) or the "Sacar bolsa / Guardar bolsa" button; the reverse path is the same clip backwards. Tested with real mouse events through CDP. An invisible bounds mesh makes the shadow plane and auto camera cover the final spot. The tap is hidden while the fitting travels inside the box (it would slide through the cardboard) and shown again above the rim.
* When the bag leaves, the face shows the plastic flange: white ring + short stub with a dark-grey bore (not a black disc).
* Sequence: `preview/caja-20l-bag-seq-0..5.png`; lid + interior turntable: `preview/turntable-caja-20l.png`.

## Can (`lata.glb`)
Double-seam lid (seam torus, chuck wall, countersink groove, recessed panel), stay-on tab (outline traced from `lata superiro.jpg`), rivet, planar lid texture from that photo (lighting flattened); bottom: rounded chime, bearing ring, inner chime wall, domed centre. The two stock images with watermarks (`lata inferiori y superior.webp`, `lata completa.webp`) and the red-can bottom photo were structural references only (no pixels used). Lateral artefact fix: the earlier blend put baked highlight strips and different colour levels at the front/flank/back seams; now row-wise gain matching at both seams. Ink-jet code on the base is not reproduced.

## Labels: conflict between designs (user decision recorded)
The user chose the **"Informacion nutricional" design** of the new turnaround sheets as the real back label for the 7 L and the 625 ml. It is applied (label strip = front photo + left / back / right views, each view used once in its own window, 6-deg cross-fades placed in the gap between the wordmark and the icons). The earlier clean back photos (`Botella de agua, vista trasera.png`, `Bidon de Agua Natural Yanayacu.png`) stay in the repo as alternates (`LABEL=B`, not exposed in the demo). Nothing was retyped or altered.
* (a) The nutrition panels, ingredient blocks and small texts on the sheets are AI-garbled and illegible: they cannot be treated as real nutritional information.
* (b) Typos visible on the sheets (not fixed): 7 L left view "Cont. Nino" (tilde on the n) next to "7L" and the same in the front view of the 7 L sheet; 7 L right view "Cont. Nade" ; 625 ml front and left views "Cont. Nafio"; 625 ml back view heading "Nutritional Facts" (English), 625 ml right view "Nutritioen Facts"; 625 ml front view "AGUA PURA / Y NATURAL / PARA TU BIENESTAR" partly garbled ("...ENESTAR"); 7 L back/right headings are Spanish "INFORMACION NUTRICIONAL" with garbled rows.
* (c) Barcodes differ between views of the same sheet: 7 L back 8 997368 583937, 7 L left 9 551092 584882, earlier clean back photo 7 750571 000123; 625 ml back 8 8818 68 639427, 625 ml left 8 9519 95 992862 (as far as legible). Each sheet also shows a nutrition panel on BOTH the back and the right view, i.e. two panels 90 deg apart, which cannot be reconciled without inventing content; both are reproduced as photographed.
* Placeholder company data on the earlier back photos (RUC 20612345678, "Av. Principal 123, Lima", (+51) 987 654 321, www.yanayacu.com) vs the site (RUC 20615455262, Chiclayo, 992 672 660, aguayanayacu.com): not fixed, only present in variant B.

## Bottle base choice (625 ml)
The older `Hoja de referencia` bottom view shows a wide petaloid/V-rib base; the `essential-625ml` sheet shows a six-spoke star with six oval feet pods around a central gate. The side views (front / back / lateral panel) show small oval pods at the lower rim and shallow ribs, which matches the star base, so the **star base** is used (also for the 7 L). The older sheet is still used for the cap-top texture. The top view of the new sheet (cap + neck ring) was only compared, not used.

## Silhouette QA (orthographic GLB raster vs photo mask) - `preview/silhouette-*-{before,after}-{front,back}.png`
Green = photo only, red = model only. IoU front / back: 625 ml 0.990 / 0.985, 7 L 0.982 / 0.943, 20 L 0.988 / 0.988; mean edge error front 0.33 / 1.1 / 1.4 mm.
Fixes: Douglas-Peucker ring placement (keeps ribs), symmetric radius, handle mask no longer filled, shoulders 0.7 front / 0.3 back for the 7 L (the back photo has up to 13 mm wider shoulders), PET as transmission glass (rims read like the photos), label band edges straight with 3 px inset and the label thickness (2 px) subtracted from the body under the label.
Label edge (625 ml and 7 L): the clear-plastic texture and normal map no longer contain the label (they had baked a bright ridge and ghost artwork along the label edge); body radius under the label is reduced by the label thickness and the label ring sits 1.2 px above it (no z-fighting). Not re-derived from the sheets: the full body silhouettes (photo front/back silhouettes kept; the sheets only add side/label/base information).

## Caps and can ends (latest round)
* **Bottle caps (625 ml, 7 L):** rebuilt as a parametric replica of `chapas.jpg` (28-410 closure, white): flat top with rounded edge, ~88 / 112 fine vertical ribs on the upper ~60 % of the height, a stepped-in groove, then a slightly narrower, lightly flared tamper band; proportions are fractions of the measured cap radius/height (`parts_more.pet_cap`). The old cap-top disc (textured crop of an unrelated sheet) was removed.
* **Can ends:** the silhouette's rounded corners no longer close the can, so the lid and bottom are real surfaces. Lid / bottom-dome panels carry the printed blue of the can with the real condensation droplets (texture from the back photo, vertical highlight bands divided out); seam, chime and bearing ring stay neutral brushed aluminium; the stay-on tab and rivet are silver (outline traced from `lata superiro.jpg`). **Assumption:** none of the references (`lata superiro*.jpg`, `lata-parte superior.jpg`, `latas parte superior 2.webp`, `Lata inferior 1.jpg`, `inferior lata.jpg`, `latas inferioir.webp`, `latas inferior 2.jpg`, `lata completa.webp`, `lata inferiori y superior.webp`) shows printed artwork on a can end (real can ends are bare aluminium, bottoms carry only an ink-jet code), so only colour and droplets are extended; no logo or text was placed on the lid or bottom. Watermarked stock images were structure references only.

## Known remaining defects (not fixed)
* 7 L seen from straight above: the cap top reads as a hole (black crescent + the base texture) even though the cap and an explicit top face exist in the GLB; the 625 ml cap top is correct (white). Cause not found; 7 L side and 3/4 views of the cap are correct.
* Can: a small dark pinch point at the centre of the bottom dome and the lid panel looks slightly violet under the neutral environment.
* 625 ml cap: tiny grey dot at the top centre in some top views.
* 625 ml / 7 L seen from above: a dark ring around the cap-top texture (cap-top disc mapping / transmissive neck interior; opaque cap did not remove it).
* 625 ml / 7 L label: nutrition panel appears twice (back + right view) because the sheets show it on both.
* Can: no ink-jet code on the base. (The cyan ring at the bottom and the rainbow tint at the top rim are fixed: rims are now neutral brushed aluminium, the flank patches no longer reflect the photo rim rows into the body, and the body clearcoat was removed.)
* Bag: foil looks blotchy; the tap rides on a thin neck.

## Faucets (`build/tap.py`)
Lever tap (20 L bottle) from `caño*` photos; box tap (box + bag fitting) measured on the head-on Recrear panel. "Box tap = lever tap seen from the front" does NOT hold (blue trophy barrel with wings vs white elbow + paddle lever).

## Assumptions / limits
Single-view silhouettes: exact only for visible views; heights assumed (625 ml 0.215 m, 7 L 0.38 m, 20 L 0.49 m, can 0.146 m, box 0.42 m); box W/H 0.745, D/W 0.632 (+-10 %); bag ~14 L envelope with procedural foil (blotchy look is rough) and a PROPOSED label made only from `contendio/logo/yana-yacu-logo.png`; third-party bag/box photos used as structure only; the can lid tab orientation and the ink-jet code are assumptions; 7 L handle thickness from the side views (about 5.6 mm), width 6.6 mm.

## Still missing for an exact replica
Close-ups of both taps (front/side/top/rear, lever up/down, wall side), box right side / bottom / lid inside, 7 L and 20 L base + cap top, a real refill-bag photo or artwork, real label art (the sheets are garbled).
