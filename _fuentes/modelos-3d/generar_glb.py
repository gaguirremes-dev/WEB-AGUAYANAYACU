#!/usr/bin/env python
"""
Genera modelos 3D (.glb) PROCEDURALES de los productos de Yana Yacu a partir
de sus fotos recortadas (contendio/imagenes/*.webp).

  - Botellas / lata / bidones: solido de revolucion. El perfil r(y) sale de la
    silueta (canal alfa) de la foto. Textura = atlas 2W x H:
        mitad izquierda = foto original (frente, proyeccion cilindrica exacta)
        mitad derecha   = trasera lisa generada con los colores del borde de la
                          silueta (las franjas de etiqueta continuan alrededor,
                          sin logos/texto).
    La malla se parte en mitad frontal (-90..+90 grados) y trasera (+90..270)
    con vertices duplicados en las costuras para que no se estiren los UV.
  - Bidon 7 L: cuerpo de revolucion + asa como "aleta" plana (quad MASK).
  - Caja 20 L: caja con frente y lateral izquierdo rectificados desde la foto
    (que esta en 3/4); resto de caras = color liso de carton.

Uso (desde la raiz del repo):
    python _fuentes/modelos-3d/generar_glb.py            # todos
    python _fuentes/modelos-3d/generar_glb.py lata-energy-drink
Requiere: numpy pillow scipy opencv-python-headless
"""
import io
import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "contendio" / "imagenes"
OUT = ROOT / "_fuentes" / "modelos-3d" / "glb-procedurales"

SEG = 48  # segmentos por mitad (96 en total)
RINGS = 170
RIM_FADE = 7.0  # px de borde que se vuelven mas translucidos (solo plastico transparente)
EDGE_IN = 8  # px hacia dentro desde la silueta para muestrear el color del borde (evita el aro oscuro)
PAD = 16  # margen (px) entre mitades del atlas
TRANS_DROP = 0.72  # cuanta opacidad pierde el plastico transparente (0..1)
EDGE_FALL = 0.10  # ancho (fraccion del arco trasero) en que el color del borde se funde con el color liso

PRODUCTS = {
    "r-kuperat-550ml": dict(src="premium-alcalina-r-kuperat-energy-drink-550ml", h=0.21, metal=0.0, rough=0.30),
    "lata-energy-drink": dict(src="lata-energy-drink", h=0.13, metal=0.70, rough=0.32),
    "essential-625ml": dict(src="essential-625ml", h=0.23, metal=0.0, rough=0.10, trans=True, opaque_to=108),
    "bidon-7l": dict(src="bidon-7l", h=0.34, metal=0.0, rough=0.10, handle=True, trans=True, opaque_to=178),
    "bidon-20l": dict(src="bidon-20l", h=0.50, metal=0.0, rough=0.10, sym="min", trans=True, opaque_to=135, back_mid=False),
    "caja-20l": dict(src="caja-20l", h=0.34, box=True),
}


# ---------------------------------------------------------------- utilidades
def load(src):
    im = Image.open(IMG / f"{src}.webp").convert("RGBA")
    return np.array(im)


def bleed(rgba):
    """Extiende el color de los pixeles solidos hacia fuera (evita halos)."""
    a = rgba[..., 3]
    solid = a > 240
    idx = ndi.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    rgb = rgba[..., :3][idx[0], idx[1]]
    return rgb


def runs(row):
    d = np.diff(np.r_[0, row.astype(int), 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def encode(img, jpeg=True, webp=False):
    b = io.BytesIO()
    if webp:
        Image.fromarray(img).save(b, "WEBP", quality=88, method=6)
        return b.getvalue(), "image/webp"
    if jpeg:
        Image.fromarray(img).convert("RGB").save(b, "JPEG", quality=88, optimize=True)
        return b.getvalue(), "image/jpeg"
    Image.fromarray(img).save(b, "PNG", optimize=True)
    return b.getvalue(), "image/png"


# ---------------------------------------------------------------- GLB writer
def write_glb(path, prims, name):
    """prims: lista de dict(pos,nrm,uv,idx,img(bytes),mime,metal,rough,mask,double)."""
    bin_ = bytearray()
    views, accs, imgs, texs, mats, meshprims = [], [], [], [], [], []
    img_cache, webp_used = {}, [False]

    def add_view(data, target=None):
        while len(bin_) % 4:
            bin_.append(0)
        v = dict(buffer=0, byteOffset=len(bin_), byteLength=len(data))
        if target:
            v["target"] = target
        bin_.extend(data)
        views.append(v)
        return len(views) - 1

    for p in prims:
        pos = p["pos"].astype("<f4")
        # normales int8 normalizadas (padding a 4 bytes) y UV uint16 normalizados: archivo mas chico
        n8 = np.zeros((len(pos), 4), np.int8)
        n8[:, :3] = np.clip(np.round(p["nrm"] * 127), -127, 127)
        uv16 = np.clip(np.round(p["uv"] * 65535), 0, 65535).astype("<u2")
        big = len(pos) > 65535
        idx = p["idx"].astype("<u4" if big else "<u2")
        a = {}
        specs = (("POSITION", pos, "VEC3", 5126, False, None),
                 ("NORMAL", n8, "VEC3", 5120, True, 4),
                 ("TEXCOORD_0", uv16, "VEC2", 5123, True, None))
        for key, arr, typ, ct, norm, stride in specs:
            vi = add_view(arr.tobytes(), 34962)
            if stride:
                views[vi]["byteStride"] = stride
            acc = dict(bufferView=vi, componentType=ct, count=len(arr), type=typ)
            if norm:
                acc["normalized"] = True
            if key == "POSITION":
                acc["min"] = pos.min(0).tolist()
                acc["max"] = pos.max(0).tolist()
            accs.append(acc)
            a[key] = len(accs) - 1
        vi = add_view(idx.ravel().tobytes(), 34963)
        accs.append(dict(bufferView=vi, componentType=5125 if big else 5123, count=int(idx.size), type="SCALAR"))
        ia = len(accs) - 1
        key = id(p["img"])
        if key not in img_cache:
            iv = add_view(p["img"])
            imgs.append(dict(bufferView=iv, mimeType=p["mime"]))
            if p["mime"] == "image/webp":
                texs.append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(imgs) - 1))))
                webp_used[0] = True
            else:
                texs.append(dict(source=len(imgs) - 1, sampler=0))
            img_cache[key] = len(texs) - 1
        m = dict(
            name=p.get("mname", "mat"),
            pbrMetallicRoughness=dict(
                baseColorTexture=dict(index=img_cache[key]),
                metallicFactor=p["metal"],
                roughnessFactor=p["rough"],
            ),
            doubleSided=bool(p.get("double", False)),
        )
        if p.get("blend"):
            m["alphaMode"] = "BLEND"
        if p.get("mask"):
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.5
        mats.append(m)
        meshprims.append(dict(attributes=a, indices=ia, material=len(mats) - 1, mode=4))

    gltf = dict(
        asset=dict(version="2.0", generator="yanayacu generar_glb.py"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(mesh=0, name=name)],
        meshes=[dict(name=name, primitives=meshprims)],
        materials=mats,
        textures=texs,
        images=imgs,
        samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
        accessors=accs,
        bufferViews=views,
        buffers=[dict(byteLength=len(bin_))],
    )
    if webp_used[0]:
        gltf["extensionsUsed"] = ["EXT_texture_webp"]
        gltf["extensionsRequired"] = ["EXT_texture_webp"]
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    bin_ += b"\0" * (-len(bin_) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_))


# ---------------------------------------------------------------- revolucion
def profile(rgba, cfg):
    H, W = rgba.shape[:2]
    m = rgba[..., 3] > 128
    ys = np.where(m.any(1))[0]
    top, bot = ys.min(), ys.max()
    mid = range(int(H * 0.4), int(H * 0.75))
    cx = np.median([(np.where(m[y])[0].min() + np.where(m[y])[0].max()) / 2 for y in mid])
    handle = cfg.get("handle")
    rneck = None
    if handle:
        # cuello/tapa del bidon de 7 L: rows 97..140 (run central)
        rneck = np.median([(lambda r: (r[1] - r[0]) / 2)(
            [x for x in runs(m[y]) if x[0] < cx < x[1]][0]) for y in range(100, 135)])
        top = 84      # la tapa empieza aqui; por encima solo hay asa
        hb = 165      # por encima de aqui el run central incluye al asa
    rows, rl, rr = [], [], []
    for y in range(top, bot + 1):
        rs = [x for x in runs(m[y]) if x[0] <= cx <= x[1]]
        if not rs:
            continue
        l, r = rs[0]
        l, r = l - 0.5, r + 0.5
        if handle and y < hb:
            hw = (r - l) / 2
            l, r = cx - min(hw, rneck * 1.07), cx + min(hw, rneck * 1.07)
        rows.append(y)
        rl.append(cx - l)
        rr.append(r - cx)
    rows = np.array(rows)
    rl, rr = np.array(rl), np.array(rr)
    rad = np.minimum(rl, rr) if cfg.get("sym") == "min" else (rl + rr) / 2
    rad = ndi.gaussian_filter1d(rad, 1.5, mode="nearest")
    return rows, rad, cx


def back_colors(rgb, rows, rad, cx, EDGE_IN):
    """Color del borde izquierdo/derecho por fila (suavizado)."""
    W = rgb.shape[1]
    EL = np.zeros((rgb.shape[0], 3))
    ER = np.zeros_like(EL)
    for y, r in zip(rows, rad):
        l = int(round(cx - r)); rr = int(round(cx + r))
        EL[y] = rgb[y, max(l, 0) + EDGE_IN: l + EDGE_IN + 4].mean(0)
        ER[y] = rgb[y, max(rr - EDGE_IN - 4, 0): rr - EDGE_IN].mean(0)
    for E in (EL, ER):
        E[:rows[0]] = E[rows[0]]
        E[rows[-1] + 1:] = E[rows[-1]]
    EL = ndi.gaussian_filter1d(EL, 2.0, axis=0, mode="nearest")
    ER = ndi.gaussian_filter1d(ER, 2.0, axis=0, mode="nearest")
    return EL, ER


def lathe(name, cfg, fin_prim=None):
    rgba = load(cfg["src"])
    H, W = rgba.shape[:2]
    rgb = bleed(rgba)
    rows, rad, cx = profile(rgba, cfg)
    top, bot = rows[0], rows[-1]
    s = cfg["h"] / (bot - top)  # metros por pixel

    # --- atlas ---
    EL, ER = back_colors(rgb, rows, rad, cx, EDGE_IN if cfg.get("trans") else 1)
    front_img = rgb
    back_img = np.zeros((H, W, 3), np.uint8)
    t = np.linspace(0, 1, W)
    w = (0.5 - 0.5 * np.cos(np.pi * t))[None, :, None]  # 0 -> borde derecho, 1 -> borde izquierdo
    MID = np.zeros((H, 3))
    for y, r in zip(rows, rad):
        px = rgb[y, int(cx - 0.6 * r): int(cx + 0.6 * r) + 1].astype(float)
        o = np.argsort(px.sum(1))  # color de "cuerpo": pixeles oscuros-medios, ignora letras/logos claros
        MID[y] = px[o[int(len(o) * 0.15): max(int(len(o) * 0.45), int(len(o) * 0.15) + 1)]].mean(0)
    MID[:rows[0]] = MID[rows[0]]; MID[rows[-1] + 1:] = MID[rows[-1]]
    MID = ndi.gaussian_filter1d(MID, 7.0, axis=0, mode="nearest")
    wR = np.exp(-t / EDGE_FALL)[None, :, None]        # peso del color del borde derecho (t=0)
    wL = np.exp(-(1 - t) / EDGE_FALL)[None, :, None]  # peso del borde izquierdo (t=1)
    wm = np.clip(1 - wR - wL, 0, 1) * (1.0 if cfg.get("back_mid", True) else 0.0)
    if not cfg.get("back_mid", True):  # solo interpolacion entre bordes (p.ej. etiqueta que no envuelve)
        wR = 1 - w; wL = w; MID = ER * 0
    back = ER[:, None, :] * wR + EL[:, None, :] * wL + MID[:, None, :] * wm
    back_img[:] = np.clip(back, 0, 255).astype(np.uint8)
    # atlas con margenes (PAD) entre frente/trasera para que el mipmap no mezcle costuras
    gl = np.repeat(front_img[:, :1], PAD, 1)
    gm1 = np.repeat(front_img[:, -1:], PAD, 1)
    gm2 = np.repeat(back_img[:, :1], PAD, 1)
    gr = np.repeat(back_img[:, -1:], PAD, 1)
    atlas = np.concatenate([gl, front_img, gm1, gm2, back_img, gr], 1)
    AW = atlas.shape[1]
    FX, BX = PAD, 2 * PAD + W   # columna donde empieza cada mitad

    # --- anillos ---
    sel = np.unique(np.r_[np.linspace(0, len(rows) - 1, RINGS).round().astype(int), len(rows) - 1])
    ry = rows[sel].astype(float)
    rr_px = rad[sel]
    yw = (bot - ry) * s
    rw = rr_px * s
    drdy = np.gradient(rw, yw)  # dr/dy (y crece hacia arriba; yw decrece con i)
    N = len(sel)

    def half(theta0, front):
        th = theta0 + np.pi * np.arange(SEG + 1) / SEG
        sn, cs = np.sin(th), np.cos(th)
        P = np.zeros((N, SEG + 1, 3)); Nm = np.zeros_like(P); UV = np.zeros((N, SEG + 1, 2))
        for i in range(N):
            P[i, :, 0] = rw[i] * sn; P[i, :, 1] = yw[i]; P[i, :, 2] = rw[i] * cs
            n = np.stack([sn, np.full_like(sn, -drdy[i]), cs], 1)
            Nm[i] = n / np.linalg.norm(n, axis=1, keepdims=True)
            if front:
                u = (FX + cx + 0.5 + rr_px[i] * sn) / AW
            else:
                tt = np.arange(SEG + 1) / SEG
                u = (BX + 0.5 + tt * (W - 1)) / AW
            UV[i, :, 0] = u; UV[i, :, 1] = (ry[i] + 0.5) / H
        return P.reshape(-1, 3), Nm.reshape(-1, 3), UV.reshape(-1, 2)

    parts = [half(-np.pi / 2, True), half(np.pi / 2, False)]
    pos, nrm, uv = [], [], []
    idx = []
    base = 0
    for P, Nm, UV in parts:
        pos.append(P); nrm.append(Nm); uv.append(UV)
        a = (np.arange(N - 1)[:, None] * (SEG + 1) + np.arange(SEG)[None, :]).ravel() + base
        c = a + (SEG + 1)
        idx.append(np.stack([a, c, a + 1], 1)); idx.append(np.stack([a + 1, c, c + 1], 1))
        base += len(P)
    # tapas (ambas mitades, color liso tomado de la trasera)
    for ring, ny in ((0, 1.0), (N - 1, -1.0)):
        ycap = yw[ring]
        vv = (ry[ring] + (4 if ring == 0 else -4) + 0.5) / H
        th = np.linspace(-np.pi / 2, 3 * np.pi / 2, 2 * SEG + 1)
        ctr = np.array([[0, ycap, 0]])
        circ = np.stack([rw[ring] * np.sin(th), np.full_like(th, ycap), rw[ring] * np.cos(th)], 1)
        P = np.vstack([ctr, circ]); Nm = np.tile([[0, ny, 0]], (len(P), 1))
        UV = np.tile([[(BX + W / 2) / AW, vv]], (len(P), 1))
        pos.append(P); nrm.append(Nm); uv.append(UV)
        k = np.arange(1, len(circ))
        idx.append(np.stack([np.full_like(k, base), base + k, base + k + 1], 1))
        base += len(P)
    pos = np.vstack(pos); nrm = np.vstack(nrm); uv = np.vstack(uv); idx = np.vstack(idx)
    # orientacion consistente con las normales
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    flip = (fn * nrm[idx].mean(1)).sum(1) < 0
    idx[flip] = idx[flip][:, [0, 2, 1]]

    nv0 = len(parts[0][0])
    nff = (N - 1) * SEG * 2
    if cfg.get("trans"):
        # pseudo-transparencia: las fotos vienen recortadas sobre fondo blanco, asi que
        # el "agua/PET" (casi blanco) se vuelve translucido; etiqueta y tapa quedan opacas
        whiteness = atlas.min(2) / 255.0
        x = np.clip((whiteness - 0.55) / 0.35, 0, 1)
        alpha = 1 - TRANS_DROP * (x * x * (3 - 2 * x))
        # etiqueta (region oscura conectada, rellenando letras blancas) -> totalmente opaca
        dark = atlas.max(2) < 120
        lab = ndi.binary_fill_holes(ndi.binary_closing(dark, iterations=6))
        lab = ndi.gaussian_filter(lab.astype(float), 1.0)
        alpha = np.maximum(alpha, np.clip(lab * 1.5, 0, 1))
        # el borde de la silueta (aro oscuro de la foto) se atenua para que la costura a +-90 no se vea como una raya
        cols = np.arange(W)[None, :]
        rmap = np.zeros(H); rmap[rows] = rad
        d = np.minimum(cols - (cx - rmap[:, None]), (cx + rmap[:, None]) - cols)
        fade = 0.2 + 0.8 * np.clip(d / RIM_FADE, 0, 1)
        fa = np.ones_like(alpha); fa[:, FX:FX + W] = fade
        alpha = np.where(lab > 0.5, alpha, alpha * fa)
        alpha[:cfg["opaque_to"]] = 1.0
        alpha[:cfg["opaque_to"]] = 1.0
        a_row = np.clip((np.arange(H) - (cfg["opaque_to"] - 6)) / 12.0, 0, 1)  # transicion suave
        alpha = np.minimum(1.0, alpha + (1 - a_row)[:, None])
        rgba_atlas = np.dstack([atlas, np.round(alpha * 255).astype(np.uint8)])
        img, mime = encode(rgba_atlas, webp=True)
        extra = dict(blend=True, double=True)
        prims = [
            dict(pos=pos[nv0:], nrm=nrm[nv0:], uv=uv[nv0:], idx=idx[nff:] - nv0, img=img, mime=mime,
                 metal=cfg["metal"], rough=cfg["rough"], mname="cuerpo", **extra),
            dict(pos=pos[:nv0], nrm=nrm[:nv0], uv=uv[:nv0], idx=idx[:nff], img=img, mime=mime,
                 metal=cfg["metal"], rough=cfg["rough"], mname="cuerpo", **extra),
        ]  # trasera primero: el frente se dibuja encima
    else:
        img, mime = encode(atlas, jpeg=True)
        prims = [dict(pos=pos, nrm=nrm, uv=uv, idx=idx, img=img, mime=mime,
                      metal=cfg["metal"], rough=cfg["rough"], mname="cuerpo")]

    if cfg.get("handle"):
        prims.append(handle_fin(rgba, rgb, cx, rows, rad, top, bot, s, cfg))
    return prims, dict(H=H, W=W, h=cfg["h"], w=2 * rad.max() * s)


def handle_fin(rgba, rgb, cx, rows, rad, top, bot, s, cfg):
    """Asa del bidon de 7 L: quad plano con alfa = foto menos el cilindro."""
    H, W = rgba.shape[:2]
    y1 = 170
    a = (rgba[..., 3] > 128).copy()
    yy, xx = np.mgrid[0:H, 0:W]
    rmap = np.zeros(H); rmap[rows] = rad
    inside = (np.abs(xx - cx) <= rmap[yy] + 2.5) & (yy >= top)
    a &= ~inside
    a[y1:] = False
    ys = np.where(a.any(1))[0]; xs = np.where(a.any(0))[0]
    y0, y1 = max(ys.min() - 2, 0), ys.max() + 3
    x0, x1 = max(xs.min() - 2, 0), xs.max() + 3
    tex = np.dstack([rgb[y0:y1, x0:x1], (a[y0:y1, x0:x1] * 255).astype(np.uint8)])
    # rebordeo suave del alfa
    al = ndi.gaussian_filter(tex[..., 3].astype(float), 0.7)
    tex[..., 3] = np.clip(al * 1.3, 0, 255).astype(np.uint8)
    img, mime = encode(tex, jpeg=False)
    X0, X1 = (x0 - cx) * s, (x1 - cx) * s
    Y0, Y1 = (bot - y1) * s, (bot - y0) * s
    pos = np.array([[X0, Y0, 0], [X1, Y0, 0], [X1, Y1, 0], [X0, Y1, 0]], float)
    nrm = np.tile([[0, 0, 1.0]], (4, 1))
    uv = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float)
    idx = np.array([[0, 1, 2], [0, 2, 3]])
    return dict(pos=pos, nrm=nrm, uv=uv, idx=idx, img=img, mime=mime, metal=0.0, rough=0.2,
                mask=True, double=True, mname="asa")


# ---------------------------------------------------------------- caja
def warp(rgba, quad, size):
    w, h = size
    dst = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(np.float32(quad), dst)
    return cv2.warpPerspective(bleed(rgba), M, (w, h), flags=cv2.INTER_CUBIC)


def box(name, cfg):
    rgba = load(cfg["src"])
    H, W = rgba.shape[:2]
    # esquinas medidas sobre la foto 3/4: (TL, TR, BR, BL)
    front = [(204, 12), (720, 28), (720, 874), (204, 888)]
    left = [(6, 76), (196, 14), (196, 888), (6, 852)]
    fh = 890
    fw = 522
    depth_ratio = 0.6
    tf = warp(rgba, front, (fw, fh))
    tl = warp(rgba, left, (int(fw * depth_ratio), fh))
    cardboard = np.median(rgba[420:470, 214:240, :3].reshape(-1, 3), 0)
    patch_w = 16
    atlas = np.zeros((fh, fw + tl.shape[1] + 3 * patch_w, 3), np.uint8)
    atlas[:, :fw] = tf
    atlas[:, fw:fw + tl.shape[1]] = tl
    ox = fw + tl.shape[1]
    shades = [1.0, 0.82, 0.92]  # top, side/back (sombreadas), bottom
    for i, k in enumerate(shades):
        atlas[:, ox + i * patch_w: ox + (i + 1) * patch_w] = np.clip(cardboard * k, 0, 255)
    AW = atlas.shape[1]
    hh = cfg["h"]
    ww = hh * fw / fh
    dd = ww * depth_ratio
    x0, x1, z0, z1 = -ww / 2, ww / 2, -dd / 2, dd / 2

    def uvr(px0, px1, py0=0, py1=fh):
        return [(px0 / AW, py1 / fh), (px1 / AW, py1 / fh), (px1 / AW, py0 / fh), (px0 / AW, py0 / fh)]

    def patch(i):
        c = (ox + i * patch_w + patch_w / 2) / AW
        return [(c, 0.5)] * 4

    # cada cara: 4 esquinas CCW vistas desde fuera (BL, BR, TR, TL)
    faces = [
        ([(x0, 0, z1), (x1, 0, z1), (x1, hh, z1), (x0, hh, z1)], (0, 0, 1), [(0, 1), (fw / AW, 1), (fw / AW, 0), (0, 0)]),
        ([(x0, 0, z0), (x0, 0, z1), (x0, hh, z1), (x0, hh, z0)], (-1, 0, 0),
         [(fw / AW, 1), ((fw + tl.shape[1]) / AW, 1), ((fw + tl.shape[1]) / AW, 0), (fw / AW, 0)]),
        ([(x1, 0, z1), (x1, 0, z0), (x1, hh, z0), (x1, hh, z1)], (1, 0, 0), patch(1)),
        ([(x1, 0, z0), (x0, 0, z0), (x0, hh, z0), (x1, hh, z0)], (0, 0, -1), patch(1)),
        ([(x0, hh, z1), (x1, hh, z1), (x1, hh, z0), (x0, hh, z0)], (0, 1, 0), patch(0)),
        ([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], (0, -1, 0), patch(2)),
    ]
    pos, nrm, uv, idx = [], [], [], []
    for i, (c, n, u) in enumerate(faces):
        pos += c; nrm += [n] * 4; uv += u
        b = i * 4
        idx += [[b, b + 1, b + 2], [b, b + 2, b + 3]]
    img, mime = encode(atlas)
    return [dict(pos=np.array(pos, float), nrm=np.array(nrm, float), uv=np.array(uv, float),
                 idx=np.array(idx), img=img, mime=mime, metal=0.0, rough=0.75, mname="carton")], \
        dict(h=hh, w=ww, d=dd)


# ---------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or list(PRODUCTS)
    for n in names:
        cfg = PRODUCTS[n]
        prims, info = box(n, cfg) if cfg.get("box") else lathe(n, cfg)
        p = OUT / f"{n}.glb"
        write_glb(p, prims, n)
        print(f"{n}: {p.stat().st_size/1024:.0f} KB  {info}")


if __name__ == "__main__":
    main()
