"""Shared helpers: image matting, silhouette profiles, lathe meshes and a small GLB writer.

All geometry is in metres, +Y up, origin at the centre of the base, the printed FRONT looks toward +Z
(model-viewer camera-orbit theta=0deg) and the BACK toward -Z.
"""
import io
import json
import os
import struct
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
REPLICAS = HERE.parent
SRC = REPLICAS.parents[1] / "productos-originales"
BACK = SRC / "traseras"
OUT = REPLICAS


# --------------------------------------------------------------------------- images
def load_rgba(path):
    return np.array(Image.open(path).convert("RGBA"))


def load_rgb(path):
    return np.array(Image.open(path).convert("RGB"))


def save_png(arr, path):
    Image.fromarray(arr).save(path)


def mask_black_bg(rgb, thr=22, close=5):
    """Foreground = anything noticeably brighter than the black studio background."""
    m = rgb.max(axis=2) > thr
    m = ndi.binary_closing(m, iterations=close)
    lab, n = ndi.label(m)
    if n > 1:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        m = lab == (1 + int(np.argmax(sizes)))
    return ndi.binary_fill_holes(m)


def mask_white_bg(rgb, thr=240, close=5):
    m = rgb.min(axis=2) < thr
    m = ndi.binary_opening(m, iterations=2)
    m = ndi.binary_closing(m, iterations=close)
    lab, n = ndi.label(m)
    if n > 1:
        sizes = ndi.sum(m, lab, range(1, n + 1))
        m = lab == (1 + int(np.argmax(sizes)))
    return ndi.binary_fill_holes(m)


def row_extent(mask):
    """Per-row [left, right] pixel edges (float, sub-pixel by simple coverage) and validity."""
    h, w = mask.shape
    L = np.full(h, np.nan)
    R = np.full(h, np.nan)
    any_ = mask.any(axis=1)
    idx = np.arange(w)
    for y in np.nonzero(any_)[0]:
        xs = idx[mask[y]]
        L[y], R[y] = xs[0], xs[-1] + 1
    return L, R


def smooth(a, k):
    if k <= 1:
        return a
    pad = k // 2
    ap = np.pad(a, pad, mode="edge")
    return np.convolve(ap, np.ones(k) / k, mode="valid")[: len(a)]


def interp_nan(a):
    a = a.copy()
    ok = ~np.isnan(a)
    a[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], a[ok])
    return a


def profile_of(mask, sm=3):
    """Return dict(y0,y1,cx,r[y]) : symmetric radius profile about a fixed vertical axis."""
    L, R = row_extent(mask)
    ys = np.nonzero(~np.isnan(L))[0]
    y0, y1 = ys[0], ys[-1] + 1
    cx_rows = (L + R) / 2
    cx = float(np.nanmedian(cx_rows[y0 + (y1 - y0) // 4: y1 - (y1 - y0) // 8]))
    r = np.maximum(R - cx, cx - L)  # outer extent either side (keeps the widest side)
    r2 = (R - L) / 2
    r = np.where(np.isnan(r), np.nan, r2)   # half of the row width (keeps the silhouette symmetric about the axis)
    r = interp_nan(r)
    return dict(y0=y0, y1=y1, cx=cx, r=smooth(r, sm), L=L, R=R)


# --------------------------------------------------------------------------- lathe mesh
class Prim:
    def __init__(self, pos, nrm, uv, idx, material, name="mesh"):
        self.pos = np.asarray(pos, np.float32)
        self.nrm = np.asarray(nrm, np.float32)
        self.uv = np.asarray(uv, np.float32)
        self.idx = np.asarray(idx, np.uint32)
        self.material = material
        self.name = name
        self.col = None          # optional (n, 4) float RGBA in 0..1 written as COLOR_0


def grid_indices(rows, cols):
    """Triangles for a (rows x cols) vertex grid, CCW seen from outside when row grows downward and col grows with theta."""
    r = np.arange(rows - 1)[:, None]
    c = np.arange(cols - 1)[None, :]
    a = r * cols + c
    b = a + 1
    d = a + cols
    e = d + 1
    tri1 = np.stack([a, b, d], -1)
    tri2 = np.stack([b, e, d], -1)
    return np.concatenate([tri1.reshape(-1, 3), tri2.reshape(-1, 3)], 0)


def grid_normals(P):
    """Smooth normals of a (rows, cols, 3) grid whose last column duplicates the first (periodic in cols)."""
    Q = P[:, :-1]
    dth = np.roll(Q, -1, axis=1) - np.roll(Q, 1, axis=1)
    dy = np.gradient(Q, axis=0)
    n = np.cross(dy, dth)   # outward for a profile walked top -> bottom (was inverted: normals pointed into the solid)
    ln = np.linalg.norm(n, axis=-1, keepdims=True)
    n = n / np.maximum(ln, 1e-12)
    return np.concatenate([n, n[:, :1]], axis=1)


def lathe(ys, rs, segs=128, v=None, disp=None, u_off=0.5, outward_check=True, name="lathe", material=None, theta_range=None):
    """Solid of revolution. ys (top->bottom) heights in metres, rs radii. u=theta/2pi+u_off, v = given per ring (0..1)."""
    ys = np.asarray(ys, float)
    rs = np.asarray(rs, float)
    th = np.linspace(-np.pi, np.pi, segs + 1) if theta_range is None else np.linspace(*theta_range, segs + 1)
    T, Y = np.meshgrid(th, ys)
    Rr = np.repeat(rs[:, None], segs + 1, axis=1)
    if disp is not None:
        Rr = Rr + disp(T, Y)
    P = np.stack([Rr * np.sin(T), Y, Rr * np.cos(T)], -1)
    N = grid_normals(P) if theta_range is None else grid_normals_open(P)
    U = (T / (2 * np.pi) + u_off)
    V = np.repeat((np.linspace(0, 1, len(ys)) if v is None else np.asarray(v))[:, None], segs + 1, axis=1)
    idx = grid_indices(len(ys), segs + 1)
    pos = P.reshape(-1, 3)
    nrm = N.reshape(-1, 3)
    # make sure triangles face outward
    tri = idx.reshape(-1, 3)
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    radial = np.stack([pos[tri[:, 0], 0], np.zeros(len(tri)), pos[tri[:, 0], 2]], -1)
    if outward_check and (np.einsum("ij,ij->i", fn, radial) < 0).mean() > 0.5:
        idx = idx.reshape(-1, 3)[:, [0, 2, 1]]
    return Prim(pos, nrm, np.stack([U.ravel(), V.ravel()], -1), idx.reshape(-1), material, name)


def grid_normals_open(P):
    dth = np.gradient(P, axis=1)
    dy = np.gradient(P, axis=0)
    n = np.cross(dth, dy)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)


def disc(y, r, segs=96, up=True, material=None, name="disc", r_in=0.0, uvscale=1.0, uvc=(0.5, 0.5)):
    th = np.linspace(-np.pi, np.pi, segs + 1)
    ring_o = np.stack([r * np.sin(th), np.full_like(th, y), r * np.cos(th)], -1)
    ring_i = np.stack([r_in * np.sin(th), np.full_like(th, y), r_in * np.cos(th)], -1)
    P = np.stack([ring_o, ring_i], 0)  # 2 rows
    n = np.zeros_like(P)
    n[..., 1] = 1 if up else -1
    UV = np.stack([np.stack([uvc[0] + uvscale * np.sin(th) * r / max(r, 1e-9) * 0.5, uvc[1] + uvscale * np.cos(th) * 0.5], -1),
                   np.stack([uvc[0] + uvscale * np.sin(th) * r_in / max(r, 1e-9) * 0.5, uvc[1] + uvscale * np.cos(th) * r_in / max(r, 1e-9) * 0.5], -1)], 0)
    idx = grid_indices(2, segs + 1).reshape(-1, 3)
    pos = P.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    want = 1 if up else -1
    if (fn[:, 1] * want < 0).mean() > 0.5:
        idx = idx[:, [0, 2, 1]]
    return Prim(pos, n.reshape(-1, 3), UV.reshape(-1, 2), idx.reshape(-1), material, name)


def merge_prims(prims, material, name):
    pos, nrm, uv, idx, off = [], [], [], [], 0
    for p in prims:
        pos.append(p.pos); nrm.append(p.nrm); uv.append(p.uv); idx.append(p.idx + off); off += len(p.pos)
    return Prim(np.concatenate(pos), np.concatenate(nrm), np.concatenate(uv), np.concatenate(idx), material, name)


def transform(prim, M=None, t=(0, 0, 0)):
    """Apply a 3x3 matrix then translation (returns the same prim, modified)."""
    M = np.eye(3) if M is None else np.asarray(M, float)
    prim.pos = (prim.pos @ M.T + np.asarray(t)).astype(np.float32)
    nm = np.linalg.inv(M).T
    n = prim.nrm @ nm.T
    prim.nrm = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)).astype(np.float32)
    return prim


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def sweep_profile(path_pts, section, closed_path=True, material=None, name="sweep"):
    """Sweep a 2D section [(a,b),...] (a along the in-plane normal, b along +Z) along a closed polyline in the XY plane."""
    P = np.asarray(path_pts, float)
    n = len(P)
    tang = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    normal = np.stack([-tang[:, 1], tang[:, 0]], -1)  # in-plane normal
    S = np.asarray(section, float)
    m = len(S)
    pts = np.zeros((n, m, 3))
    for j, (a, b) in enumerate(S):
        pts[:, j, 0] = P[:, 0] + normal[:, 0] * a
        pts[:, j, 1] = P[:, 1] + normal[:, 1] * a
        pts[:, j, 2] = b
    G = np.concatenate([pts, pts[:, :1]], axis=1)  # close the section ring
    G = np.concatenate([G, G[:1]], axis=0)  # close the path
    nrm = grid_normals_open(G)
    idx = grid_indices(G.shape[0], G.shape[1]).reshape(-1, 3)
    pos = G.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    ctr = P.mean(0)
    cen = np.repeat(np.concatenate([P, P[:1]], 0)[:, None, :], m + 1, axis=1)
    out = pos - np.concatenate([cen, np.zeros_like(cen[..., :1])], -1).reshape(-1, 3) * 0
    # outward = away from the section centre line
    sec_c = np.zeros_like(G)
    sec_c[..., 0] = np.concatenate([P, P[:1]], 0)[:, None, 0]
    sec_c[..., 1] = np.concatenate([P, P[:1]], 0)[:, None, 1]
    outv = (G - sec_c).reshape(-1, 3)
    if (np.einsum("ij,ij->i", fn, outv[idx[:, 0]]) < 0).mean() > 0.5:
        idx = idx[:, [0, 2, 1]]
        nrm = -nrm
    uv = np.zeros((len(pos), 2), np.float32)
    return Prim(pos, nrm.reshape(-1, 3), uv, idx.reshape(-1), material, name)


def box_prim(sx, sy, sz, center=(0, 0, 0), material=None, name="box", rad=0.0, seg=1):
    """Axis aligned box with per-face UV (0..1)."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    faces = {
        "+z": ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0, 0, 1)),
        "-z": ([(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)], (0, 0, -1)),
        "+x": ([(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)], (1, 0, 0)),
        "-x": ([(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)], (-1, 0, 0)),
        "+y": ([(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)], (0, 1, 0)),
        "-y": ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0, -1, 0)),
    }
    pos, nrm, uv, idx = [], [], [], []
    for k, (q, n) in faces.items():
        o = len(pos)
        pos += q; nrm += [n] * 4
        uv += [(0, 1), (1, 1), (1, 0), (0, 0)]
        idx += [o, o + 1, o + 2, o, o + 2, o + 3]
    pos = np.array(pos) + np.asarray(center)
    return Prim(pos, nrm, uv, idx, material, name)


# --------------------------------------------------------------------------- GLB writer
def _img_bytes(img, fmt, quality=90):
    im = Image.fromarray(img) if isinstance(img, np.ndarray) else img
    b = io.BytesIO()
    if fmt == "jpeg":
        im.convert("RGB").save(b, "JPEG", quality=quality, subsampling=0, optimize=True)
    elif fmt == "webp":
        im.save(b, "WEBP", quality=quality, method=6)
    else:
        im.save(b, "PNG", optimize=True)
    return b.getvalue(), {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[fmt]


WEB = os.environ.get("WEB") == "1"                 # lightweight export for the public site (see export_web.py)
WEB_OUT = os.environ.get("WEB_OUT")


class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.views, self.accessors, self.images, self.textures, self.materials = [], [], [], [], []
        self.meshes, self.nodes = [], []
        self.ext_used = set()
        self._img_cache = {}
        self.ext_required = False
        self.animations = []

    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.views.append(v)
        return len(self.views) - 1

    def _acc(self, arr, ctype, atype, target, minmax=False):
        vi = self._view(arr.tobytes(), target)
        a = {"bufferView": vi, "componentType": ctype, "count": int(arr.shape[0]), "type": atype}
        if minmax:
            a["min"] = arr.min(0).astype(float).tolist()
            a["max"] = arr.max(0).astype(float).tolist()
        self.accessors.append(a)
        return len(self.accessors) - 1

    def image(self, arr, fmt="jpeg", quality=90, key=None):
        if key and key in self._img_cache:
            return self._img_cache[key]
        if WEB:   # smaller textures for the site: downscale + lower quality (the full-quality files stay in the demo build)
            im = Image.fromarray(arr) if isinstance(arr, np.ndarray) else arr
            lim = 1280 if (key or "").startswith("label") else (384 if (key or "").startswith("base") else 896)
            sc = min(1.0, lim / max(im.size))
            if sc < 1.0:
                im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
            arr, quality = im, min(quality, 72)
        data, mime = _img_bytes(arr, fmt, quality)
        vi = self._view(data)
        self.images.append({"bufferView": vi, "mimeType": mime, "name": key or f"img{len(self.images)}"})
        if fmt == "webp":
            self.textures.append({"extensions": {"EXT_texture_webp": {"source": len(self.images) - 1}}, "sampler": 0})
            self.ext_used.add("EXT_texture_webp"); self.ext_required = True
        else:
            self.textures.append({"source": len(self.images) - 1, "sampler": 0})
        t = len(self.textures) - 1
        if key:
            self._img_cache[key] = t
        return t

    def material(self, name, color=(1, 1, 1, 1), tex=None, metal=0.0, rough=0.5, alpha="OPAQUE", double=False,
                 normal_tex=None, normal_scale=1.0, emissive=None, ext=None, mr_tex=None):
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": list(color), "metallicFactor": metal, "roughnessFactor": rough},
             "alphaMode": alpha, "doubleSided": double}
        if tex is not None:
            m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tex}
        if mr_tex is not None:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": mr_tex}
        if normal_tex is not None:
            m["normalTexture"] = {"index": normal_tex, "scale": normal_scale}
        if emissive:
            m["emissiveFactor"] = list(emissive)
        if ext:
            m["extensions"] = ext
            self.ext_used.update(ext.keys())
        if alpha == "MASK":
            m["alphaCutoff"] = 0.5
        self.materials.append(m)
        return len(self.materials) - 1

    def mesh(self, name, prims):
        out = []
        for p in prims:
            extra_att = {}
            if getattr(p, "col", None) is not None:
                cq = np.clip(np.round(np.asarray(p.col) * 255), 0, 255).astype(np.uint8)
                cacc = self._acc(cq, 5121, "VEC4", 34962)
                self.accessors[cacc]["normalized"] = True
                extra_att["COLOR_0"] = cacc
            if WEB:   # KHR_mesh_quantization: int8 normals, uint16 UVs (when inside 0..1), uint16 indices when possible
                self.ext_used.add("KHR_mesh_quantization")
                self.quantized = True
                nq = np.zeros((len(p.nrm), 4), np.int8)
                nq[:, :3] = np.clip(np.round(p.nrm * 127), -127, 127).astype(np.int8)
                vi = self._view(nq.tobytes(), 34962)
                self.views[vi]["byteStride"] = 4
                self.accessors.append({"bufferView": vi, "componentType": 5120, "normalized": True, "count": int(len(nq)), "type": "VEC3"})
                nacc = len(self.accessors) - 1
                if p.uv.min() >= 0.0 and p.uv.max() <= 1.0:
                    uacc = self._acc(np.round(p.uv * 65535).astype(np.uint16), 5123, "VEC2", 34962)
                    self.accessors[uacc]["normalized"] = True
                else:
                    uacc = self._acc(p.uv, 5126, "VEC2", 34962)
                att = {"POSITION": self._acc(p.pos, 5126, "VEC3", 34962, True), "NORMAL": nacc, "TEXCOORD_0": uacc}
                if len(p.pos) < 65535:
                    ind = self._acc(p.idx.astype(np.uint16).reshape(-1, 1), 5123, "SCALAR", 34963)
                else:
                    ind = self._acc(p.idx.reshape(-1, 1), 5125, "SCALAR", 34963)
                att.update(extra_att)
                out.append({"attributes": att, "indices": ind, "material": p.material, "mode": 4})
                continue
            att = {"POSITION": self._acc(p.pos, 5126, "VEC3", 34962, True),
                   "NORMAL": self._acc(p.nrm, 5126, "VEC3", 34962),
                   "TEXCOORD_0": self._acc(p.uv, 5126, "VEC2", 34962)}
            ind = self._acc(p.idx.reshape(-1, 1), 5125, "SCALAR", 34963)
            att.update(extra_att)
            out.append({"attributes": att, "indices": ind, "material": p.material, "mode": 4})
        self.meshes.append({"name": name, "primitives": out})
        return len(self.meshes) - 1

    def node(self, name, mesh=None, t=None, children=None, r=None, s=None):
        n = {"name": name}
        if r is not None:
            n["rotation"] = [float(v) for v in r]
        if s is not None:
            n["scale"] = [float(v) for v in s]
        if mesh is not None:
            n["mesh"] = mesh
        if t is not None:
            n["translation"] = list(t)
        if children:
            n["children"] = children
        self.nodes.append(n)
        return len(self.nodes) - 1

    def animation(self, name, channels):
        """channels: list of (node_index, path['translation'|'rotation'|'scale'], times, values, interpolation)."""
        samplers, chans = [], []
        for node, path, times, vals, interp in channels:
            ti = self._acc(np.asarray(times, np.float32).reshape(-1, 1), 5126, "SCALAR", None, True)
            v = np.asarray(vals, np.float32)
            vi = self._acc(v, 5126, "VEC4" if path == "rotation" else "VEC3", None, False)
            samplers.append({"input": ti, "output": vi, "interpolation": interp})
            chans.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})
        self.animations.append({"name": name, "samplers": samplers, "channels": chans})

    def save(self, path, roots, extras=None):
        g = {"asset": {"version": "2.0", "generator": "yanayacu replicas build"},
             "scene": 0, "scenes": [{"nodes": roots}], "nodes": self.nodes, "meshes": self.meshes,
             "materials": self.materials, "accessors": self.accessors, "bufferViews": self.views,
             "buffers": [{"byteLength": len(self.bin)}]}
        if self.animations:
            g["animations"] = self.animations
        if self.images:
            g["images"] = self.images
            g["textures"] = self.textures
            g["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}]
        if self.ext_used:
            g["extensionsUsed"] = sorted(self.ext_used)
            req = (["EXT_texture_webp"] if self.ext_required else []) + (["KHR_mesh_quantization"] if getattr(self, "quantized", False) else [])
            if req:
                g["extensionsRequired"] = req
        if extras:
            g["asset"]["extras"] = extras
        print("   images:", [(im["name"], round(self.views[im["bufferView"]]["byteLength"] / 1e6, 2)) for im in self.images])
        js = json.dumps(g, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        b = bytes(self.bin) + b"\0" * (-len(self.bin) % 4)
        total = 12 + 8 + len(js) + 8 + len(b)
        if WEB_OUT:
            path = Path(WEB_OUT) / Path(path).name
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(js), 0x4E4F534A)); f.write(js)
            f.write(struct.pack("<II", len(b), 0x004E4942)); f.write(b)
        return total
