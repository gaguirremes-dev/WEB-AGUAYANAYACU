"""More detail parts: extrusion helpers, 20 L label patch / faucet / base / cap, can lid, 7 L handle."""
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from common import *

BLUE = (0.04, 0.16, 0.78, 1)
WHITE = (0.95, 0.96, 0.97, 1)
SS = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
MM = 0.001


def extrude_convex(poly, z0, z1, material, name="extrude"):
    """Extrude a convex CCW polygon (XY, metres) between z0 and z1."""
    P = np.asarray(poly, float)
    n = len(P)
    pos, nrm, uv, idx = [], [], [], []
    c = P.mean(0)
    for z, nz in ((z1, 1.0), (z0, -1.0)):
        o = len(pos)
        pos += [(c[0], c[1], z)] + [(x, y, z) for x, y in P]
        nrm += [(0, 0, nz)] * (n + 1)
        uv += [(0.5, 0.5)] * (n + 1)
        for i in range(n):
            a, b = o + 1 + i, o + 1 + (i + 1) % n
            idx += [o, a, b] if nz > 0 else [o, b, a]
    for i in range(n):
        j = (i + 1) % n
        e = P[j] - P[i]
        nn = np.array([e[1], -e[0]])
        nn /= np.linalg.norm(nn) + 1e-12
        o = len(pos)
        pos += [(P[i][0], P[i][1], z0), (P[j][0], P[j][1], z0), (P[j][0], P[j][1], z1), (P[i][0], P[i][1], z1)]
        nrm += [(nn[0], nn[1], 0)] * 4
        uv += [(0, 0)] * 4
        idx += [o, o + 1, o + 2, o, o + 2, o + 3]
    return Prim(pos, nrm, uv, idx, material, name)


def rounded_poly(x0, y0, x1, y1, r, n=8):
    pts = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
        for k in range(n + 1):
            a = np.radians(a0 + 90 * k / n)
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
    return pts


def cyl(pairs, segs=48, material=None, name="cyl", disp=None):
    """Lathe around +Y from (y, r) pairs; r=0 closes the ends."""
    pts = sorted(pairs, key=lambda p: -p[0])
    ys = np.array([p[0] for p in pts])
    rs = np.array([p[1] for p in pts])
    return lathe(ys, rs, segs, name=name, material=material, disp=disp)


# ------------------------------------------------------------------ 20 L bottle
def remove_faucet_20l(F):
    """Inpaint the faucet out of the front photo so it is not baked into the body texture twice."""
    x0, x1, y0, y1 = 585, 712, 1028, 1192
    sub = F[y0:y1, x0:x1].astype(int)
    R, B = sub[..., 0], sub[..., 2]
    m = ((B > 140) & (R < 105) & (B - R > 85)) | ((sub.min(axis=2) > 205) & ((B - R) < 40))
    m = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=5)
    big = np.zeros(F.shape[:2], np.uint8)
    big[y0:y1, x0:x1] = m
    return cv2.inpaint(F.copy(), big, 7, cv2.INPAINT_TELEA)


def _open_grid_prim(T, Yg, Rm, mat, name):
    P = np.stack([Rm * np.sin(T), Yg, Rm * np.cos(T)], -1)
    N = grid_normals_open(P)
    rows, cols = T.shape
    uv = np.stack([np.repeat(np.linspace(0, 1, cols)[None, :], rows, 0), np.repeat(np.linspace(0, 1, rows)[:, None], cols, 1)], -1)
    idx = grid_indices(rows, cols).reshape(-1, 3)
    pos = P.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    rad_ = np.stack([pos[idx[:, 0], 0], 0 * pos[idx[:, 0], 0], pos[idx[:, 0], 2]], -1)
    if (np.einsum("ij,ij->i", fn, rad_) < 0).mean() > 0.5:
        idx = idx[:, [0, 2, 1]]
    return Prim(pos, N.reshape(-1, 3), uv.reshape(-1, 2), idx.reshape(-1), mat, name)


def label_20l(g, F, cxF, rF, y1, mpp):
    """Rounded-rectangle sticker on the front of the 20 L bottle, unwrapped from the photo (alpha masked)."""
    sub = F[600:940, 360:900].astype(int)
    R, G, B = sub[..., 0], sub[..., 1], sub[..., 2]
    m = (R < 70) & (G < 115) & (B < 150) & (B > R + 8)
    m = ndi.binary_closing(m, iterations=6)
    lab, n = ndi.label(m)
    k = 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1))))
    ys, xs = np.nonzero(lab == k)
    x0, x1, ya, yb = xs.min() + 360, xs.max() + 361, ys.min() + 600, ys.max() + 601
    print("  20L label bbox", x0, x1, ya, yb)
    rmid = float(rF((ya + yb) / 2))
    thL = float(np.arcsin(np.clip((cxF - x0) / rmid, -0.97, 0.97)))
    thR = float(np.arcsin(np.clip((x1 - cxF) / rmid, -0.97, 0.97)))
    Wt = 1536
    arc = (thL + thR) * rmid
    Ht = int(Wt * (yb - ya) / arc)
    th = np.linspace(-thL, thR, Wt)
    Y = np.broadcast_to(np.linspace(ya, yb, Ht)[:, None], (Ht, Wt))
    X = cxF + rF(Y) * np.sin(th)[None, :]
    tex = cv2.remap(F.astype(np.float32), X.astype(np.float32), Y.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    yy_, xx_ = np.mgrid[0:Ht, 0:Wt].astype(np.float32)
    rad = 0.10 * Ht
    dx = np.maximum(np.abs(xx_ - Wt / 2) - (Wt / 2 - rad), 0)
    dy = np.maximum(np.abs(yy_ - Ht / 2) - (Ht / 2 - rad), 0)
    alpha = np.clip(rad - np.hypot(dx, dy) + 0.5, 0, 1)
    edge = np.minimum(np.minimum(xx_, Wt - 1 - xx_), np.minimum(yy_, Ht - 1 - yy_))
    alpha = np.minimum(alpha, np.clip(edge - 2.5, 0, 1))
    rgba = np.dstack([np.clip(tex, 0, 255), alpha * 255]).astype(np.uint8)
    t = g.image(rgba, "webp", 92, key="label20")
    mat = g.material("printed label", (1, 1, 1, 1), t, 0.0, 0.55, "MASK", False, ext={"KHR_materials_specular": {"specularFactor": 0.35}})
    segs, rows = 72, 40
    thg = np.linspace(-thL, thR, segs + 1)
    ypx = np.linspace(ya, yb, rows)
    T = np.repeat(thg[None, :], rows, 0)
    Rm = (rF(np.repeat(ypx[:, None], segs + 1, 1)) + 0.9) * mpp
    Yg = np.repeat(((y1 - ypx) * mpp)[:, None], segs + 1, 1)
    return [_open_grid_prim(T, Yg, Rm, mat, "label")]


def faucet_20l(g, y_px_bottom, y1, mpp, rF):
    """Push-type bottle tap built from the front photo + the side-profile reference sheet.
    Returns (static_prims, lever_prims, lever_pivot) in metres; bottle front = +Z, lever points to +X."""
    blue = g.material("faucet blue ABS", BLUE, None, 0.0, 0.28, ext={"KHR_materials_clearcoat": {"clearcoatFactor": 0.4, "clearcoatRoughnessFactor": 0.2}})
    white = g.material("faucet white PP", WHITE, None, 0.0, 0.40)
    dark = g.material("faucet bore", (0.05, 0.07, 0.10, 1), None, 0.0, 0.8)
    y_n = (y1 - y_px_bottom) * mpp
    y_stub = y_px_bottom - 8 * MM / mpp
    r_wall = float(rF(y_stub)) * mpp
    z_ax = r_wall + 14 * MM
    P = [cyl([(0, 9.6 * MM), (0.8 * MM, 10.4 * MM), (12 * MM, 10.4 * MM), (13 * MM, 9.6 * MM), (14 * MM, 9.6 * MM),
              (21 * MM, 11 * MM), (22 * MM, 10 * MM), (22 * MM, 0)], 56, white, "faucet_tube"),
         cyl([(0.5 * MM, 6.6 * MM), (0.5 * MM, 0)], 40, dark, "faucet_bore")]
    stub_len = z_ax - r_wall + 5 * MM
    stub = cyl([(stub_len, 0), (stub_len, 6.5 * MM), (0, 6.5 * MM), (0, 0)], 40, white, "faucet_inlet")
    transform(stub, rot_x(-np.pi / 2), (0, 8 * MM, 0))
    P.append(stub)

    def knurl(T, Yy):
        return 0.0004 * (0.5 * np.cos(36 * T) - 0.5) * SS(22.2 * MM, 23 * MM, Yy) * (1 - SS(31.2 * MM, 32 * MM, Yy))

    P.append(cyl([(22 * MM, 12.2 * MM), (22.4 * MM, 12.8 * MM), (31.5 * MM, 12.8 * MM), (32.6 * MM, 11.6 * MM), (33 * MM, 9.4 * MM),
                  (33 * MM, 0), (22 * MM, 0)], 72, blue, "faucet_collar", disp=knurl))
    P.append(cyl([(33 * MM, 9.2 * MM), (42.5 * MM, 8.4 * MM), (42.5 * MM, 0), (33 * MM, 0)], 48, blue, "faucet_stem"))
    for p in P:
        transform(p, None, (0, y_n, z_ax))
    pivot = (0.0, y_n + 42.5 * MM, z_ax)
    head = cyl([(0, 9.6 * MM), (3.2 * MM, 9.0 * MM), (4.4 * MM, 7.5 * MM), (4.4 * MM, 0), (0, 0)], 48, blue, "lever_head")
    arm_outline = [(-6 * MM, 0.2 * MM), (14 * MM, 0.2 * MM), (30 * MM, 0.6 * MM), (46 * MM, 1.4 * MM), (47.5 * MM, 2.8 * MM),
                   (46 * MM, 4.2 * MM), (30 * MM, 4.6 * MM), (14 * MM, 4.8 * MM), (-6 * MM, 4.8 * MM)]
    arm = extrude_convex(arm_outline, -5.5 * MM, 5.5 * MM, blue, "lever_arm")
    return P, [head, arm], pivot


SHEET20 = BACK / "Referencia de Garrafón Azul Translúcido.png"


def _planar(img, cx, cy, R, n=768):
    xs = (np.arange(n) / (n - 1) - 0.5) * 2 * R + cx
    ys = (np.arange(n) / (n - 1) - 0.5) * 2 * R + cy
    X, Y = np.meshgrid(xs, ys)
    return cv2.remap(img.astype(np.float32), X.astype(np.float32), Y.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def base_20l(g, R, mpp):
    """Base from the 'seen from below' view of the 20 L reference sheet: central gate boss ringed by a cross of 4 rib slots."""
    sheet = load_rgb(SHEET20)
    crop = _planar(sheet, 1097, 250, 232, 768)
    t = g.image(np.clip(crop, 0, 255).astype(np.uint8), "jpeg", 88, key="base20")
    h = cv2.GaussianBlur((crop.mean(2) / 255).astype(np.float32), (0, 0), 1.5)
    dx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8
    dy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
    nm = np.dstack([-dx * 4, dy * 4, np.ones_like(h)])
    nm /= np.linalg.norm(nm, axis=2, keepdims=True)
    tn = g.image(((nm * 0.5 + 0.5) * 255).astype(np.uint8), "jpeg", 85, key="base20_n")
    mat = g.material("PET blue base", (1, 1, 1, 1), t, 0.0, 0.2, "OPAQUE", True, tn, 0.6)
    nr, nt = 30, 96
    rho = np.linspace(1.0, 0.0, nr)
    th = np.linspace(-np.pi, np.pi, nt + 1)
    RH, TH = np.meshgrid(rho, th, indexing="ij")
    cross = np.maximum.reduce([np.exp(-((np.sin(TH - k * np.pi / 2)) * RH * R / (7 * MM)) ** 2) * (np.cos(TH - k * np.pi / 2) > 0) for k in range(4)])
    cross = cross * SS(0.30, 0.38, RH) * (1 - SS(0.66, 0.74, RH))
    boss = 1 - SS(0.0, 0.2, RH)
    Hh = 0.0012 + 0.0045 * (1 - SS(0.18, 0.85, RH)) + 0.0085 * boss - 0.0035 * cross
    P = np.stack([RH * R * np.sin(TH), Hh, RH * R * np.cos(TH)], -1)
    N = grid_normals_open(P)
    uv = np.stack([0.5 + 0.5 * RH * np.sin(TH), 0.5 - 0.5 * RH * np.cos(TH)], -1)
    idx = grid_indices(nr, nt + 1).reshape(-1, 3)
    pos = P.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    if (fn[:, 1] > 0).mean() > 0.5:
        idx = idx[:, [0, 2, 1]]
        N = -N
    return Prim(pos, N.reshape(-1, 3), uv.reshape(-1, 2), idx.reshape(-1), mat, "base")


def cap_top_20l(g, y, r):
    sheet = load_rgb(SHEET20)
    crop = _planar(sheet, 437, 238, 56, 384)
    t = g.image(np.clip(crop, 0, 255).astype(np.uint8), "jpeg", 90, key="captop20")
    mat = g.material("cap top (from reference sheet)", (1, 1, 1, 1), t, 0.0, 0.3)
    p = disc(y, r, 72, True, mat, "cap_top", 0.0, 1.0, (0.5, 0.5))
    p.uv = np.stack([0.5 + 0.5 * p.pos[:, 0] / r * 0.88, 0.5 - 0.5 * p.pos[:, 2] / r * 0.88], -1).astype(np.float32)
    return p


# ------------------------------------------------------------------ can lid (ASSUMPTION: standard stay-on-tab lid)
def can_top(r_top, y_top, g):
    al = g.material("aluminium lid", (0.80, 0.81, 0.83, 1), None, 1.0, 0.28)
    score = g.material("lid score", (0.45, 0.46, 0.48, 1), None, 1.0, 0.5)
    prims = []
    rl = r_top * 0.83
    wall = cyl([(0, r_top * 0.95), (-0.0016, r_top * 0.90), (-0.0042, rl), (-0.0045, rl), (-0.0045, 0)], 96, al, "lid_panel")
    # open ring: lip -> countersink wall -> lid disc
    transform(wall, None, (0, y_top, 0))
    prims.append(wall)
    ly = y_top - 0.0045
    # stay-on tab (rounded rectangle) + finger hole + rivet
    tab = rounded_poly(-0.0105, -0.0075, 0.0105, 0.0075, 0.005)
    tab_p = extrude_convex(tab, -0.0009, 0.0009, al, "tab")
    transform(tab_p, rot_x(-np.pi / 2), (0.0, ly + 0.0016, 0.0035))
    prims.append(tab_p)
    hole = rounded_poly(-0.0052, -0.0038, 0.0052, 0.0038, 0.0035)
    hole_p = extrude_convex(hole, -0.0001, 0.0001, score, "finger_hole")
    transform(hole_p, rot_x(-np.pi / 2), (0.0, ly + 0.0027, 0.0075))
    prims.append(hole_p)
    rivet = cyl([(0.0007, 0.0020), (0.0007, 0.0), (0, 0)], 24, score, "rivet")
    transform(rivet, None, (0.0, ly + 0.0007, -0.0005))
    prims.append(rivet)
    # score line (opening) as a thin dark ring
    ring = lathe(np.array([0.0002, 0.0, ]), np.array([rl * 0.62, rl * 0.60]), 64, material=score, name="score")
    transform(ring, None, (0, ly + 0.0002, 0))
    ring.pos[:, 0] *= 1.0
    prims.append(ring)
    return prims


# ------------------------------------------------------------------ 7 L handle
def chaikin(P, it=3):
    P = np.asarray(P, float)
    for _ in range(it):
        Q = []
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            Q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        P = np.array(Q)
    return P


def handle_7l(g, y1, mpp):
    """Loop handle traced from the front/back photos (same silhouette in both): flat strap in the XY plane."""
    m = g.material("handle white PE", (0.93, 0.94, 0.97, 1), None, 0.0, 0.42)
    left = [(-118, 38), (-142, 46), (-156, 62), (-158, 82), (-150, 110), (-138, 148), (-130, 166), (-129, 200), (-129, 250), (-124, 264)]
    bottom = [(-110, 270), (110, 270)]
    right = [(-x, y) for x, y in reversed(left)]
    path = left + bottom + right + [(0, 33)]
    P = np.array([(dx * mpp, (y1 - y) * mpp) for dx, y in path])
    P = chaikin(P, 3)
    th = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    sg = lambda v: np.sign(v) * np.abs(v) ** 0.6
    sec = [(0.0033 * sg(np.cos(t)), 0.0028 * sg(np.sin(t))) for t in th]
    p = sweep_profile(P, sec, True, m, "handle")
    return [p]


def erase_label_20l(F):
    """Inpaint the printed sticker out of the body texture (it is a separate mesh) so it does not ghost through the back."""
    x0, x1, y0, y1 = 400, 862, 630, 912
    sub = F[y0:y1, x0:x1].astype(int)
    R, G, B = sub[..., 0], sub[..., 1], sub[..., 2]
    m = ((R < 90) & (G < 140) & (B < 190)) | (sub.min(axis=2) > 225) | ((B - R) > 60) & (G > 120) & (R < 110)
    m = ndi.binary_closing(m, iterations=3)
    big = np.zeros(F.shape[:2], np.uint8)
    big[y0:y1, x0:x1] = 1
    big = cv2.dilate(big, np.ones((3, 3), np.uint8), iterations=2)
    # rounded rectangle covering the whole sticker (+ margin)
    return cv2.inpaint(F, big, 15, cv2.INPAINT_TELEA)


# ------------------------------------------------------------------ can ends (rebuilt from lid / base references)
CAN_REF_TOP = SRC / "traseras" / "lata" / "lata superiro.jpg"     # clean lid top view (texture + tab outline reference)
TOP_C, TOP_R, TOP_W = (278, 275), 215.0, 554                      # lid centre / outer rim radius / image size in that photo


def catmull(pts, n=7):
    P = np.asarray(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.array(out)


def _profile_lathe(path_ry, segs, mat, name):
    """path_ry: (r, y) points in metres ordered so that the surface normal (rotate path direction +90 deg) points outwards."""
    r = np.clip(path_ry[:, 0], 0, None)
    y = path_ry[:, 1]
    p = lathe(y, r, segs, outward_check=False, name=name, material=mat)
    return p


CAN_BACK = BACK / "Lata azul helada con condensación intensiva.png"


def can_paint_material(g):
    """Printed-blue coating for the lid panel and the bottom dome: colour and condensation droplets are taken from the real back photo
    of the can (centre region, vertical highlight bands divided out). No logo / text is placed on the ends: none of the references
    shows artwork there (commercial can ends are bare aluminium; only the colour continuity is reproduced)."""
    if "canpaint" in g._img_cache:
        return g._img_cache["canpaint_mat"]
    im = np.array(Image.open(CAN_BACK).convert("RGB")).astype(np.float32)
    crop = im[700:1400, 40:740]
    lum = crop.mean(axis=2)
    flat = crop / np.maximum(cv2.GaussianBlur(lum, (0, 0), 45), 1)[..., None]
    mean = crop.reshape(-1, 3).mean(axis=0)
    tex = np.clip(flat * mean[None, None, :] * 0.95, 0, 255).astype(np.uint8)
    ti = g.image(tex, "jpeg", 90, key="canpaint")
    m = g.material("can end (printed blue)", (0.88, 0.88, 0.92, 1), ti, 0.10, 0.50, "OPAQUE", True)
    g._img_cache["canpaint_mat"] = m
    return m


def can_lid(g, R, y_top, segs=120):
    """Double-seamed lid: seam torus, chuck wall, countersink groove, recessed panel, raised stay-on tab + rivet.
    Texture = planar projection of the lid photo reference (flattened lighting)."""
    ref = np.array(Image.open(CAN_REF_TOP).convert("RGB")).astype(np.float32)
    grey = ref.mean(2)
    flat = np.clip(0.74 * grey / np.maximum(cv2.GaussianBlur(grey, (0, 0), 55), 1) + 0.03, 0, 1)
    tex = g.image((np.dstack([flat] * 3) * 255 * np.array([0.97, 0.99, 1.0])).astype(np.uint8), "jpeg", 92, key="canlid")
    mm = 0.001
    al = g.material("can lid (brushed aluminium)", (1, 1, 1, 1), tex, 0.95, 0.34, "OPAQUE", True)
    # path from the panel centre outwards: panel -> countersink groove -> chuck wall -> seam top -> seam outer wall
    rel = [(0, -4.0), (R / mm - 8.5, -4.2), (R / mm - 6.3, -4.5), (R / mm - 5.3, -5.1), (R / mm - 4.6, -3.2), (R / mm - 3.9, -1.2),
           (R / mm - 3.0, 0.1), (R / mm - 2.0, 0.55), (R / mm - 0.9, 0.55), (R / mm - 0.15, 0.15), (R / mm + 0.25, -0.7), (R / mm + 0.25, -1.9), (R / mm, -3.2)]
    pts = catmull([(r, y) for r, y in rel], 6) * mm
    pts[:, 1] += y_top - 0.55 * mm
    # textured flat panel only; seam / chuck wall / groove are plain neutral aluminium (a planar projection would stripe the walls)
    plain = g.material("aluminium (brushed, neutral)", (0.80, 0.81, 0.83, 1), None, 1.0, 0.36, "OPAQUE", True)
    k = int(np.nonzero(pts[:, 0] > (R - 6.3 * mm))[0][0])
    paint = can_paint_material(g)
    lid = _profile_lathe(pts[: k + 1], segs, paint, "can_lid_panel")
    rim = _profile_lathe(pts[k:], segs, plain, "can_seam")
    out = [lid, rim]
    # raised tab (convex hull outline traced on the reference), rivet
    hull = np.array([(232, 168), (255, 150), (318, 150), (342, 170), (346, 238), (340, 300), (318, 334), (262, 336), (238, 302), (226, 238)], float)
    xm = (hull[:, 0] - TOP_C[0]) / TOP_R * R
    zm = (hull[:, 1] - TOP_C[1]) / TOP_R * R
    poly = np.stack([xm, -zm], -1)
    area = 0.5 * np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
    if area < 0:
        poly = poly[::-1]
    tab = extrude_convex(poly, -0.5 * mm, 0.5 * mm, al, "tab")
    transform(tab, rot_x(-np.pi / 2), (0, y_top - 4.2 * mm + 1.4 * mm, 0))
    rivet = cyl([(1.9 * mm, 0.8 * mm), (1.5 * mm, 2.1 * mm), (0, 2.2 * mm), (0, 0)], 32, al, "rivet")
    transform(rivet, None, (0, y_top - 4.2 * mm + 0.9 * mm, 0.0))
    out += [tab, rivet]
    rim.uv = np.zeros((len(rim.pos), 2), np.float32)
    lid.uv = np.stack([0.5 + 0.5 * lid.pos[:, 0] / R, 0.5 + 0.5 * lid.pos[:, 2] / R], -1).astype(np.float32)
    for p in (tab, rivet):   # planar UVs into the lid photo
        p.uv = np.stack([(TOP_C[0] + p.pos[:, 0] / R * TOP_R) / TOP_W, (TOP_C[1] + p.pos[:, 2] / R * TOP_R) / TOP_W], -1).astype(np.float32)
    return out


def can_bottom(g, R, y_bot, segs=120):
    """Bottom: rounded chime + bearing ring in neutral aluminium, painted domed centre (same printed blue as the body)."""
    mm = 0.001
    paint = can_paint_material(g)
    plain = g.material("aluminium bottom ring (neutral)", (0.80, 0.81, 0.83, 1), None, 1.0, 0.36, "OPAQUE", True)
    rel = [(0, 9.0), (R / mm - 14, 8.2), (R / mm - 8.5, 7.0), (R / mm - 5.8, 5.2), (R / mm - 4.5, 2.6), (R / mm - 3.4, 0.5), (R / mm - 2.4, 0.0),
           (R / mm - 1.2, 0.0), (R / mm - 0.35, 0.7), (R / mm, 2.2), (R / mm, 4.5)]
    pts = catmull(rel, 6) * mm
    pts[:, 1] += y_bot
    k = int(np.nonzero(pts[:, 0] > (R - 5.2 * mm))[0][0])
    dome = _profile_lathe(pts[: k + 1], segs, paint, "can_bottom_dome")
    ring = _profile_lathe(pts[k:], segs, plain, "can_bottom_ring")
    dome.uv = np.stack([0.5 + 0.5 * dome.pos[:, 0] / R, 0.5 + 0.5 * dome.pos[:, 2] / R], -1).astype(np.float32)
    ring.uv = np.zeros((len(ring.pos), 2), np.float32)
    return [dome, ring]


def pet_cap(g, mat, y_top, H, Rc, nribs=90, segs=160):
    """28-410 style PET closure replicated from chapas.jpg: flat top with rounded edge, finely ribbed upper body (about 2/3 of the
    height), a stepped-in groove, then a slightly narrower, lightly flared tamper band at the bottom. Proportions are fractions of
    the measured cap height / radius so the same shape serves the 625 ml (OD ~28 mm) and the 7 L closure."""
    prof = [(0.0, 0.0), (0.0, 0.55), (0.0, 0.86), (0.012, 0.955), (0.05, 0.992), (0.10, 1.0),     # (t from top, r / Rc): flat top, round edge
            (0.62, 1.0), (0.665, 0.985), (0.70, 0.925), (0.73, 0.925),                                  # end of ribs, step to the tamper band
            (0.90, 0.935), (0.965, 0.955), (1.0, 0.96), (1.0, 0.0)]                                      # lightly flared band, flat underside
    P = catmull([(r, t) for t, r in prof], 4)
    r_, t_ = np.clip(P[:, 0], 0, None) * Rc, np.clip(P[:, 1], 0, 1)

    def ribs(T, Y):
        t = (y_top - Y) / H
        ramp = SS(0.09, 0.16, t) * (1 - SS(0.58, 0.64, t))
        return 0.00028 * ramp * (0.5 * np.cos(nribs * T) - 0.5) * (Rc / 0.0143)

    body = lathe(y_top - t_ * H, r_, segs, disp=ribs, name="cap", material=mat)
    top = disc(y_top + 0.00015, 0.955 * Rc, 96, True, mat, "cap_top_face")       # explicit flat top face (seen from above)
    return [body, top]


WATER_LOOKS = {   # tint (rgb), alpha at the surface -> alpha at the bottom
    "A": ((0.14, 0.55, 0.96), 0.20, 0.38),
    "B": ((0.04, 0.44, 0.92), 0.30, 0.52),
    "C": ((0.22, 0.66, 1.00), 0.15, 0.30),
    "D": ((0.06, 0.48, 0.93), 0.24, 0.46),      # chosen: clear but clearly blue, deeper toward the bottom
}


def water_parts(g, rows_px, r_px, y1, mpp, fill_row, look, segs=64, offset=0.00016):
    """Water seen through the PET, WITHOUT a second transmissive layer.
    A transparent mesh placed inside a transmissive PET is hidden by the PET's depth write, so the water is a thin alpha-blended
    shell lying 0.16 mm OUTSIDE the PET (nearer to the camera, so it passes the depth test) from the base up to the water line:
    vertex colour/alpha get deeper blue toward the bottom, and a brighter meniscus band at the top sits on its own node (animated:
    tilt + bob = slosh). The label ring is radius +2 px, i.e. above the shell, so the label stays opaque and untinted.
    Returns (shell_prim, band_prim, band_center_y)."""
    tint, a_top, a_bot = look if isinstance(look, tuple) else WATER_LOOKS[look]
    sel = (rows_px >= fill_row) & (rows_px <= y1 - 14)
    idx = np.nonzero(sel)[0]
    idx = np.unique(np.concatenate([idx[::3], idx[-1:]]))
    ry = rows_px[idx]
    rr = r_px[idx] * mpp + offset
    ys = (y1 - ry) * mpp
    ys = np.append(ys, ys[-1])
    rs = np.append(rr, rr[-1] * 0.9)                  # tucked under the base edge
    mat = g.material("water (blend shell)", (1, 1, 1, 1), None, 0.0, 0.05, "BLEND", False,
                     ext={"KHR_materials_specular": {"specularFactor": 1.0}})
    # shell starts 3.5 mm below the surface (the band covers the top)
    band_h = 0.0025
    keep = ys <= ys[0] - band_h
    shell = lathe(ys[keep], rs[keep], segs, name="water_shell", material=mat)
    yy = np.repeat(shell.pos[:, 1].reshape(-1, segs + 1)[:, :1], segs + 1, axis=1).ravel()
    depth = np.clip((ys[0] - yy) / max(ys[0] - ys[-1], 1e-6), 0, 1)
    rim = 0.5 + 0.5 * np.cos(np.arctan2(shell.pos[:, 0], shell.pos[:, 2]) * 1.0)   # slight left/right variation of the deep blue
    alpha = a_top + (a_bot - a_top) * depth ** 0.8
    shade = 1.0 - 0.45 * depth                          # darker / more saturated toward the bottom
    shell.col = np.stack([tint[0] * shade, tint[1] * shade, np.minimum(1.0, tint[2] * (1.0 - 0.1 * depth)), alpha], -1)
    # meniscus band: lathe of the top 3.5 mm, bright, own node (origin = water line centre)
    sel_b = ys >= ys[0] - band_h
    ysb = ys[sel_b] - ys[0]
    rsb = rs[sel_b]
    if len(ysb) < 3:
        ysb = np.array([0.0, -band_h * 0.5, -band_h]); rsb = np.array([rs[0], rs[0], rs[0]])
    # smooth rim: top lip curls inward by 0.5 mm like a meniscus
    ysb = np.concatenate([[0.0002], ysb]); rsb = np.concatenate([[rsb[0] - 0.0005], rsb])
    bmat = g.material("water meniscus (blend)", (1, 1, 1, 1), None, 0.0, 0.03, "BLEND", True,
                      ext={"KHR_materials_specular": {"specularFactor": 1.0}})
    band = lathe(ysb, rsb, segs, outward_check=False, name="water_band", material=bmat)
    n_b = len(band.pos)
    v = np.linspace(0, 1, len(ysb))[:, None] * np.ones((1, segs + 1))
    vv = v.ravel()   # soft: alpha 0 at both edges (no hard ring / block), peak in the middle
    band.col = np.stack([0.80 - 0.45 * vv, 0.93 - 0.35 * vv, np.ones(n_b), 0.62 * np.sin(np.pi * vv) ** 1.3], -1)
    return shell, band, float(ys[0]), float(rs[0])

