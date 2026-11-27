"""Round products (625 ml bottle, 7 L, 20 L, can): silhouette-traced lathe meshes + cylindrical textures
unwrapped from the FRONT and BACK photos.

    python build_round.py [bottle-625ml bidon-7l bidon-20l lata]
"""
import sys

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from common import *
import parts

import os
GLASS = os.environ.get('GLASS', 'transmission')
LABEL_VARIANT = os.environ.get('LABEL', 'A')   # A = 'Informacion nutricional' design (turnaround sheets), B = earlier 'Analisis quimico' back photo
DEG = np.pi / 180
SMOOTH = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

CFG = {
    "bottle-625ml": dict(
        front=SRC / "Botella Yana Yacu sobre fondo negro.png", fmode="black",
        back=BACK / "Botella de agua, vista trasera.png", bmode="white",
        H=0.215, label=dict(f=(497, 800), b=(655, 1155)), cap=(97, 213), knurl=(106, 172, 56, 0.00035),
        side=dict(path=BACK / "Panel lateral de botella PET transparente.png", f=(800, 1020, 1452), p=(5, 395, 1531)),
        sheet=dict(path=BACK / "essential-625ml.webp_5b1a700f_2K.jpg", boxes={"left": (0, 624, 1330, 2680), "right": (624, 1248, 1330, 2680), "back": (624, 1248, 0, 1300)}, mask="dark", body=False, fneg_top=(-41, -35)),
        base=True, segs=96, step=5, kind="pet", water=dict(row=335, look="D")),
    "bidon-7l": dict(
        front=SRC / "Bidón Yana Yacu Bebidas 7L.png", fmode="black",
        back=BACK / "Bidón de Agua Natural Yanayacu.png", bmode="white",
        H=0.38, label=dict(f=(592, 946), b=(662, 1258)), cap=(160, 232), knurl=(172, 226, 60, 0.0005),
        # cap top + petaloid base reused from the 625 ml (user instruction); sides (body + label wrap) from the 4-view turnaround sheet
        sheet=dict(path=BACK / "bidon-7l.webp_cd1d086a_2K.jpg", boxes={"left": (688, 1376, 0, 1500), "right": (688, 1376, 1500, 3072), "back": (0, 688, 1500, 3072)}, mask="white", body=True, fneg_top=(-37, -29)),
        base=True,
        top_manual=True, handle=True, blend_back=0.3, segs=112, step=5, kind="pet", water=dict(row=410, look="D")),
    "bidon-20l": dict(
        front=SRC / "Bidón azul Yana Yacu sobre fondo negro.png", fmode="black",
        back=BACK / "Garrafa de agua azul de 20 litros.png", bmode="alpha",
        H=0.49, cap=(60, 150), segs=112, step=4, kind="blue", faucet=True, water=dict(row=280, look="D")),
    "lata": dict(
        front=SRC / "Lata Yana Yacu Energy Drink Condensada.png", fmode="alpha",
        back=BACK / "Lata azul helada con condensación intensiva.png", bmode="black",
        H=0.146, segs=96, step=4, kind="can"),
}


# ------------------------------------------------------------------ sources
def load_source(path, mode):
    a = load_rgba(path)
    rgb = a[..., :3]
    if mode == "black":
        m = mask_black_bg(rgb, 30)
    elif mode == "white":
        m = mask_white_bg(rgb, 238)
    else:
        m = ndi.binary_fill_holes(ndi.binary_opening(a[..., 3] > 128, iterations=2))
    return rgb, m, profile_of(m)


def unwrap(img, cx, rfun, yrows, W, theta, sgn, clampv=0.955):
    """Sample `img` for every atlas texel. yrows: (Hh,W) or (Hh,1) source rows. sgn=+1 front camera, -1 back camera."""
    s = np.clip(np.sin(theta), -clampv, clampv)[None, :] * np.ones((yrows.shape[0], 1))
    yr = np.broadcast_to(yrows, s.shape)
    x = cx + sgn * rfun(yr) * s
    return cv2.remap(img.astype(np.float32), x.astype(np.float32), yr.astype(np.float32), cv2.INTER_CUBIC,
                     borderMode=cv2.BORDER_REPLICATE)


def wfront(theta):
    return 1 - SMOOTH(75 * DEG, 105 * DEG, np.abs(theta))


def unsharp(img, amt=0.6, sig=1.6):
    b = cv2.GaussianBlur(img, (0, 0), sig)
    return np.clip(img + amt * (img - b), 0, 255)


def lathe_grid(Y, R, T, name, material):
    """Lathe whose heights vary per column (used for the label ring). Y,R,T are (rows, cols)."""
    P = np.stack([R * np.sin(T), Y, R * np.cos(T)], -1)
    N = grid_normals(P)
    rows, cols = Y.shape
    U = T / (2 * np.pi) + 0.5
    V = np.repeat(np.linspace(0, 1, rows)[:, None], cols, 1)
    idx = grid_indices(rows, cols)
    pos = P.reshape(-1, 3)
    tri = idx.reshape(-1, 3)
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    rad = np.stack([pos[tri[:, 0], 0], 0 * pos[tri[:, 0], 0], pos[tri[:, 0], 2]], -1)
    if (np.einsum("ij,ij->i", fn, rad) < 0).mean() > 0.5:
        idx = tri[:, [0, 2, 1]]
    return Prim(pos, N.reshape(-1, 3), np.stack([U.ravel(), V.ravel()], -1), idx.reshape(-1), material, name)


SHEET7 = BACK / "bidon-7l.webp_cd1d086a_2K.jpg"
SHEET_BOX = {"left": (688, 1376, 0, 1500), "right": (688, 1376, 1500, 3072)}


def label_rows(img, prof, y0, y1):
    """Rows of the dark label band (largest run of dark rows in the central columns)."""
    cx = prof["cx"]
    col = []
    for y in range(y0, y1):
        r = prof["r"][y]
        col.append(img[y, int(cx - 0.65 * r): int(cx + 0.65 * r)].max(axis=1).mean())
    d = ndi.binary_closing(np.array(col) < 95, iterations=6)
    lab, n = ndi.label(d)
    k = 1 + int(np.argmax(ndi.sum(d, lab, range(1, n + 1))))
    ys = np.nonzero(lab == k)[0]
    return y0 + ys[0], y0 + ys[-1]


def load_sheet_views(sc):
    im = load_rgb(sc["path"])
    out = {}
    for nm, (x0, x1, y0, y1) in sc["boxes"].items():
        sub = im[y0:y1, x0:x1]
        if sc["mask"] == "white":
            m = mask_white_bg(sub, 235)
            pr = profile_of(m)
            Lt, Lb = label_rows(sub, pr, pr["y0"] + 250, pr["y1"] - 200)
            out[nm] = dict(img=sub, prof=pr, Lt=Lt, Lb=Lb, yb=pr["y1"], yt=pr["y0"])
        else:   # label-only use: the dark label bounding box gives rows, axis and radius
            dm = ndi.binary_opening(sub.max(axis=2) < 100, iterations=3)
            dm = ndi.binary_closing(dm, iterations=12)
            rowfrac = dm.mean(axis=1)
            run = ndi.binary_closing(rowfrac > 0.30, iterations=8)
            lab_, n_ = ndi.label(run)
            kk = 1 + int(np.argmax(ndi.sum(run, lab_, range(1, n_ + 1))))
            rr = np.nonzero(lab_ == kk)[0]
            Lt, Lb = int(rr[0]), int(rr[-1])
            cols = np.nonzero(dm[Lt:Lb].mean(axis=0) > 0.3)[0]
            xa, xb = cols.min(), cols.max()
            pr = dict(cx=(xa + xb) / 2.0, r=np.full(sub.shape[0], (xb - xa) / 2.0), y0=Lt, y1=sub.shape[0] - 1)
            out[nm] = dict(img=sub, prof=pr, Lt=Lt, Lb=Lb, yb=sub.shape[0] - 1, yt=Lt)
        print("  sheet view", nm, "label rows", out[nm]["Lt"], out[nm]["Lb"], "cx %.1f r %.1f" % (out[nm]["prof"]["cx"], float(out[nm]["prof"]["r"].max())))
    if sc["mask"] == "dark":
        Lt = int(np.median([v["Lt"] for v in out.values()]))
        Lb = int(np.median([v["Lb"] for v in out.values()]))
        for v in out.values():
            v["Lt"], v["Lb"] = Lt, Lb
    return out


def back_remap(view, yrows, theta):
    pr = view["prof"]
    rS = lambda y: np.interp(y, np.arange(len(pr["r"])), pr["r"])
    sn = np.clip(np.sin(theta), -0.975, 0.975)[None, :]
    yy = np.broadcast_to(yrows, (yrows.shape[0], len(theta))).astype(np.float32)
    x = pr["cx"] - rS(yy) * sn                      # back camera: image-right = model -X
    return cv2.remap(view["img"].astype(np.float32), x.astype(np.float32), yy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def side_remap(view, yrows, theta, sign):
    """Sample a turnaround side view. sign +1 = right side (theta>0, image-left = front), -1 = left side."""
    pr = view["prof"]
    rS = lambda y: np.interp(y, np.arange(len(pr["r"])), pr["r"])
    cs = np.clip(np.cos(theta), -0.955, 0.955)[None, :] * (-1.0 if sign > 0 else 1.0)
    yy = np.broadcast_to(yrows, (yrows.shape[0], len(theta))).astype(np.float32)
    x = pr["cx"] + rS(yy) * cs
    return cv2.remap(view["img"].astype(np.float32), x.astype(np.float32), yy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def compose_label(Fl, S1, S2, Bl, thA, fwin=(46, 58), swin=(56, 74), tag='', fneg=None):
    """Registered, non-overlapping label strip. Neighbouring views are registered by their FEATURE-FREE gaps (column of minimum
    edge activity in the overlap): the view is shifted so its gap sits on the neighbour's gap, and the strip is cut exactly there
    (cross-fade only ~8 px), so content left of the gap comes from one view and content right of it from the other: no glyph is
    duplicated or cut mid-letter."""
    Wl = Fl.shape[1]
    colof = lambda deg: int(np.clip((deg / 360.0 + 0.5) * (Wl - 1), 0, Wl - 1))
    deg_of = lambda c: (c / (Wl - 1) - 0.5) * 360

    def activity(A):
        g = np.abs(np.diff(A.mean(axis=2), axis=1)).mean(axis=0)
        return cv2.GaussianBlur(g.reshape(1, -1).astype(np.float32), (0, 0), 9).ravel()

    def gap(A, lo, hi):
        c0, c1 = sorted((colof(lo), colof(hi)))
        return c0 + int(np.argmin(activity(A)[c0:c1]))

    roll = lambda A, sh: np.roll(A, -sh, axis=1)
    # front <-> sides: front gap 46..57 deg (between the wordmark and the icons), side gap searched after the side's own wordmark
    gF1, gS1 = gap(Fl, *fwin), gap(S1, *swin)
    gF2, gS2 = gap(Fl, *(fneg or (-fwin[1], -fwin[0]))), gap(S2, -swin[1], -swin[0])
    S1a, S2a = roll(S1, gS1 - gF1), roll(S2, gS2 - gF2)
    # sides <-> back (single back shift, taken from the left side; the right seam is cut at the min-activity column)
    gS1b, gB1 = gap(S1a, 100, 132), gap(Bl, 100, 140)
    Ba = roll(Bl, gB1 - gS1b)
    cFL, cRF = gF1, gF2
    cLB = gS1b
    cBR = gap(Ba, -134, -102) if False else None
    act = activity(S2a) + activity(Ba)
    c0, c1 = sorted((colof(-142), colof(-96)))
    cBR = c0 + int(np.argmin(act[c0:c1]))
    print("  label gaps" + tag + ": F|L %.1f (side gap %.1f -> shift %.1f deg) R|F %.1f (side %.1f) L|B %.1f (back gap %.1f) B|R %.1f" %
          (deg_of(gF1), deg_of(gS1), (gS1 - gF1) * 360 / Wl, deg_of(gF2), deg_of(gS2), deg_of(cLB), deg_of(gB1), deg_of(cBR)))
    j = np.arange(Wl, dtype=np.float32)
    st = lambda c, w=3.0: 0.5 * (1 + np.tanh((j - c) / w))          # 0 -> 1 across column c (about 6 px wide)
    wR = st(cBR) * (1 - st(cRF))
    wF = st(cRF) * (1 - st(cFL))
    wL = st(cFL) * (1 - st(cLB))
    wB = (1 - st(cBR)) + st(cLB)
    out = Fl * wF[None, :, None] + S1a * wL[None, :, None] + S2a * wR[None, :, None] + Ba * wB[None, :, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def can_blend(Fa, Ba, B, cxB, rB, yB, Wd, Hd, theta):
    """Can: front photo for the front, the real back photo for the back, and for the flanks (52..138 deg) two patches taken
    from the UNDISTORTED centre of the back photo (right: mirrored/offset differently from left) instead of the edge-compressed
    pixels of either photo -> no stretched droplets, no tiled pattern, smooth feathers."""
    ac = np.abs(theta)
    wF = (1 - SMOOTH(52 * DEG, 72 * DEG, ac))[None, :, None]
    wB = SMOOTH(112 * DEG, 138 * DEG, ac)[None, :, None]
    S = np.zeros_like(Fa)
    yb = np.broadcast_to(yB, (Hd, Wd)).astype(np.float32)
    for sign, dy, mirror in ((1, 70.0, 1.0), (-1, -70.0, -1.0)):
        tau = (np.abs(theta) - 95 * DEG) / (43 * DEG)                      # -1..1 across the flank
        yy = yb + dy
        x = cxB + mirror * 0.70 * rB(np.clip(yy, 0, B.shape[0] - 1)) * (tau[None, :] * (1 if sign > 0 else 1))
        patch = cv2.remap(B.astype(np.float32), x.astype(np.float32), yy.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        m = (np.sign(theta) == sign)[None, :, None]
        S = np.where(m, patch, S)
    # remove the baked vertical highlight bands of the back photo from the flank patches (keep droplets)
    wsel = ((ac > 52 * DEG) & (ac < 138 * DEG))
    for sign in (1, -1):
        cols = np.nonzero(wsel & (np.sign(theta) == sign))[0]
        prof = S[:, cols].mean(axis=(0, 2))
        low = cv2.GaussianBlur(prof.reshape(1, -1).astype(np.float32), (0, 0), 12).ravel()
        gain = np.clip(prof.mean() / np.maximum(low, 1.0), 0.6, 1.5)
        S[:, cols] *= gain[None, :, None]
    # colour continuity at the seams: row-wise gain so flank patch matches the front photo (and the back photo matches the flank)
    def colmean(arr, lo, hi, sign):
        cols = np.nonzero((ac > lo * DEG) & (ac < hi * DEG) & (np.sign(theta) == sign))[0]
        return arr[:, cols].mean(axis=1)                                  # (Hd, 3)
    Ba = Ba.copy()
    for sign in (1, -1):
        gF = colmean(Fa, 32, 46, sign) / np.maximum(colmean(S, 62, 76, sign), 1)
        gF = cv2.GaussianBlur(gF.astype(np.float32), (1, 0), 0) if False else gF
        gF = np.stack([cv2.GaussianBlur(gF[:, i].reshape(-1, 1).astype(np.float32), (0, 0), 25).ravel() for i in range(3)], 1)
        m = (np.sign(theta) == sign)[None, :, None]
        S = np.where(m, S * np.clip(gF, 0.7, 1.35)[:, None, :], S)
        gB = colmean(S, 112, 126, sign) / np.maximum(colmean(Ba, 142, 156, sign), 1)
        gB = np.stack([cv2.GaussianBlur(gB[:, i].reshape(-1, 1).astype(np.float32), (0, 0), 25).ravel() for i in range(3)], 1)
        Ba = np.where(m, Ba * np.clip(gB, 0.7, 1.35)[:, None, :], Ba)
    wS = 1 - wF - wB
    return (Fa * wF + S * wS + Ba * wB).astype(np.float32)


# ------------------------------------------------------------------ main builder
def build(name):
    c = dict(CFG[name])
    if os.environ.get("WEB") == "1":          # site export: ~30 % fewer segments around the axis
        c["segs"] = int(c["segs"] * 0.7)
    kind = c["kind"]
    F, mF, pF = load_source(c["front"], c["fmode"])
    B, mB, pB = load_source(c["back"], c["bmode"])
    y0, y1 = pF["y0"], pF["y1"]
    mpp = c["H"] / (y1 - y0)
    print(name, "mpp(mm/px)=%.4f" % (mpp * 1000), "front rows", y0, y1, "back rows", pB["y0"], pB["y1"])

    F_orig = F
    if c.get("faucet"):
        F = parts.erase_label_20l(parts.remove_faucet_20l(F))
    rF_rows = pF["r"].copy()
    if c.get("top_manual"):  # 7 L: the handle pollutes the silhouette above the neck, trace the cap/neck by hand
        man = [(160, 78), (163, 90), (168, 94.5), (228, 94.5), (231, 98.5), (241, 98.5), (244, 107), (277, 108), (283, 103), (288, 93)]
        ys_m = np.array([m[0] for m in man], float)
        rs_m = np.array([m[1] for m in man], float)
        rows = np.arange(len(rF_rows))
        top = rows < 288
        rF_rows[top] = np.interp(rows[top], ys_m, rs_m, left=0, right=93)
        y0_geo = 160
    else:
        y0_geo = y0
    if kind == "can":
        # droplets pollute the silhouette: keep a constant body radius, blend the measured (smoothed) tapers at both ends
        rows_ = np.arange(len(rF_rows))
        rs_ = smooth(ndi.median_filter(rF_rows, size=9, mode="nearest"), 25)
        body = float(np.median(rF_rows[y0 + int(0.15 * (y1 - y0)): y0 + int(0.85 * (y1 - y0))]))
        wend = 1 - SMOOTH(0.035, 0.10, np.minimum((rows_ - y0) / (y1 - y0), (y1 - rows_) / (y1 - y0)))
        rF_rows = body * (1 - wend) + rs_ * wend
    rF = lambda y: np.interp(y, np.arange(len(rF_rows)), rF_rows)
    rB_rows = pB["r"]
    rB = lambda y: np.interp(y, np.arange(len(rB_rows)), rB_rows)
    cxF, cxB = pF["cx"], pB["cx"]
    if c.get("blend_back"):
        # front and back photos disagree about the shoulders (back is wider): use a weighted mean there, front elsewhere
        sy_ = (pB["y1"] - pB["y0"]) / (y1 - y0)
        rows_ = np.arange(len(rF_rows))
        rbm = np.interp(pB["y0"] + (rows_ - y0) * sy_, np.arange(len(rB_rows)), rB_rows) / sy_
        wgt = c["blend_back"] * SMOOTH(286, 300, rows_) * (1 - SMOOTH(c["label"]["f"][0] - 60, c["label"]["f"][0], rows_))
        rF_rows[:] = (1 - wgt) * rF_rows + wgt * rbm

    # front-row -> back-row anchors
    sb = (pB["y1"] - pB["y0"]) / (y1 - y0)  # overall back/front scale (rows)
    lab = c.get("label")
    if lab:
        EDGE = 3   # px trimmed inside the printed label edges (anti-aliased plastic/rim pixels must not bleed into the band)
        fT2, fB2 = lab["f"][0] + EDGE, lab["f"][1] - EDGE
        b0, b1 = lab["b"][0] + EDGE, lab["b"][1] - EDGE
        bT_eq = y0 + (b0 - pB["y0"]) / sb
        bB_eq = y0 + (b1 - pB["y0"]) / sb
        band_top, band_bot = min(fT2, bT_eq), max(fB2, bB_eq)      # one straight band for the whole circumference
        if LABEL_VARIANT == "A" and c.get("sheet") and "back" in c["sheet"]["boxes"]:
            band_top, band_bot = fT2, fB2                           # sheet label: same height all around
        a_f = [y0, band_top, band_bot, y1]
        a_b = [pB["y0"], b0, b1, pB["y1"]]
    elif kind == "blue":
        a_f = [y1 - 1100, y1]
        a_b = [pB["y1"] - 1100 * (2 * pB["r"].max()) / (2 * pF["r"].max()), pB["y1"]]
    else:
        a_f, a_b = [y0, y1], [pB["y0"], pB["y1"]]
    f2b = lambda y: np.interp(y, a_f, a_b, left=None, right=None) + np.where(y < a_f[0], (y - a_f[0]) * sb, 0)

    g = GLB()
    prims = []

    # ---------------- body rows
    cap = c.get("cap")
    body_top = cap[1] - 4 if cap else y0_geo
    if kind == "can":
        body_top = y0 + int(0.004 / mpp)       # the silhouette's rounded top/bottom corners would close the can: the new lid/bottom are built instead
    dense = np.arange(body_top, y1 + 1, 1.0)
    curve = np.stack([rF(dense) * 1.0, dense], -1).astype(np.float32).reshape(-1, 1, 2)
    keep = cv2.approxPolyDP(curve, 0.30, False).reshape(-1, 2)[:, 1]      # rows where the silhouette really bends (ribs, shoulders)
    rows_px = np.unique(np.concatenate([keep, np.arange(body_top, y1, c["step"] + 3), [float(y1)]])).astype(float)
    if kind == "can":
        y_end = y1 - int(0.0035 / mpp)
        rows_px = np.append(rows_px[rows_px < y_end], float(y_end))
    r_px = rF(rows_px)
    if lab:   # the photo silhouette includes the label thickness: the body underneath is thinner, the label mesh restores the outline
        DELTA = 2.0
        r_px = r_px - DELTA * SMOOTH(band_top - 4, band_top, rows_px) * (1 - SMOOTH(band_bot, band_bot + 4, rows_px))
    # bottom closure (punt)
    extra = [] if kind == 'can' else [(y1 - 1.5, 0.93), (y1 - 4, 0.6), (y1 - 7, 0.3), (y1 - 9, 0.0)]
    ys_px = np.concatenate([rows_px, [e[0] for e in extra]])
    rs_px = np.concatenate([r_px, [r_px[-1] * e[1] for e in extra]])
    vrow = np.clip((ys_px - body_top) / (y1 - body_top), 0, 1)
    ys_m = (y1 - ys_px) * mpp
    rs_m = rs_px * mpp

    # ---------------- atlas (body)
    Wd, Hd = (1536, 2048) if kind == 'can' else (1280, 1792)
    theta = (np.arange(Wd) / (Wd - 1) - 0.5) * 2 * np.pi
    yF = (body_top + np.arange(Hd) / (Hd - 1) * (y1 - body_top))[:, None]
    yB = f2b(yF)
    Fa = unwrap(F, cxF, rF, yF, Wd, theta, +1)
    Ba = unwrap(B, cxB, rB, yB, Wd, theta, -1)
    wf = wfront(theta)[None, :, None]
    A = Fa * wf + Ba * (1 - wf)
    if kind == "can":
        A = can_blend(Fa, Ba, B, cxB, rB, yB, Wd, Hd, theta)
    views = load_sheet_views(c["sheet"]) if c.get("sheet") else None
    if views and c["sheet"]["body"]:
        ac = np.abs(theta)
        wF_ = (1 - SMOOTH(40 * DEG, 70 * DEG, ac))[None, :, None]
        wB_ = SMOOTH(110 * DEG, 140 * DEG, ac)[None, :, None]
        fB_ = c["label"]["f"][1]
        cov = SMOOTH(fB_ - 4, fB_ + 40, yF)[:, :, None]          # side photos drive everything below the label
        Sp = {}
        for sign, nm in ((1, "left"), (-1, "right")):
            v_ = views[nm]
            # piecewise row map front -> view: label bottom -> label bottom, bottle bottom -> bottle bottom
            ymap = np.interp(yF, [fB_, y1], [v_["Lb"], v_["yb"]])
            Sp[sign] = side_remap(v_, ymap, theta, sign)
        Sa = np.where((theta > 0)[None, :, None], Sp[1], Sp[-1])
        wfF = cov * wF_ + (1 - cov) * wf
        wfB = cov * wB_ + (1 - cov) * (1 - wf)
        wfS = cov * (1 - wF_ - wB_)
        A = Fa * wfF + Ba * wfB + Sa * wfS
    if c.get("side"):
        sd = c["side"]
        S_, mS, pS = load_source(sd["path"], "black")
        rS = lambda y: np.interp(y, np.arange(len(pS["r"])), pS["r"])
        yS = np.interp(yF, sd["f"], sd["p"])
        cov = SMOOTH(sd["f"][0] - 2, sd["f"][0] + 40, yF)[:, :, None]          # (Hd,1,1)
        ac = np.abs(theta)
        wF_ = (1 - SMOOTH(40 * DEG, 70 * DEG, ac))[None, :, None]
        wB_ = SMOOTH(110 * DEG, 140 * DEG, ac)[None, :, None]
        # lateral photo: right side (theta>0) x = cx - r cos(theta); left side (theta<0) x = cx + r cos(theta)
        cs = np.clip(np.cos(theta), -0.955, 0.955)[None, :] * np.where(theta > 0, -1.0, 1.0)[None, :]
        ys_ = np.broadcast_to(yS, (Hd, Wd))
        xS = pS["cx"] + rS(ys_) * cs
        Sa = cv2.remap(S_.astype(np.float32), xS.astype(np.float32), ys_.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        wfF = cov * wF_ + (1 - cov) * wf
        wfB = cov * wB_ + (1 - cov) * (1 - wf)
        wfS = cov * (1 - wF_ - wB_)
        A = Fa * wfF + Ba * wfB + Sa * wfS
    A = A.astype(np.float32)
    if kind == "pet" and lab:
        # remove the printed label from the clear-plastic texture: linear fill across the band so no edge ridge / ghost art is baked
        i0 = int((band_top - body_top) / (y1 - body_top) * (Hd - 1)) - 3
        i1 = int((band_bot - body_top) / (y1 - body_top) * (Hd - 1)) + 3
        a_, b_ = A[max(i0 - 8, 0)], A[min(i1 + 8, Hd - 1)]
        tt = np.linspace(0, 1, i1 - i0 + 1)[:, None, None]
        A[i0:i1 + 1] = a_[None] * (1 - tt) + b_[None] * tt

    if kind == "pet":
        Y = (0.3 * A[..., 0] + 0.59 * A[..., 1] + 0.11 * A[..., 2]) / 255.0
        hp = Y - cv2.GaussianBlur(Y, (0, 0), 9)
        tint = np.array([0.80, 0.90, 1.00])
        deep = np.array([0.50, 0.72, 0.95])
        pos_ = np.clip(hp * 7, 0, 1)[..., None]
        neg_ = np.clip(-hp * 7, 0, 1)[..., None]
        col = tint * (1 - pos_) + 1.0 * pos_
        col = col * (1 - neg_) + deep * neg_
        alpha = np.clip(0.04 + 2.2 * np.abs(hp) ** 0.9, 0.04, 0.55)
        # fade the label rows (hidden by the opaque label ring) to avoid dark ghost lines
        tex = np.dstack([col * 255, alpha * 255]).astype(np.uint8)
        h = cv2.GaussianBlur(Y, (0, 0), 2.0)
        dhx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8
        dhy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
        S = 2.5
        n = np.dstack([-dhx * S, dhy * S, np.ones_like(h)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        ntex = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
        t_nrm = g.image(ntex, "jpeg", 80, key="clear_n")
        if GLASS == "transmission":
            # physically based clear PET: reflections/refraction come from the environment, silhouette rims read by Fresnel
            tcol = (0.86 + 0.14 * np.clip(0.5 + hp * 4, 0, 1)[..., None] * np.array([1.0, 1.0, 1.0])) * np.array([0.93, 0.97, 1.0])
            t_col = g.image((np.clip(tcol, 0, 1) * 255).astype(np.uint8), "jpeg", 80, key="clear")
            m_clear = g.material("PET clear", (1, 1, 1, 1), t_col, 0.0, 0.03, "OPAQUE", True, t_nrm, 0.8,
                                 ext={"KHR_materials_transmission": {"transmissionFactor": 0.94}, "KHR_materials_ior": {"ior": 1.45},
                                      "KHR_materials_volume": {"thicknessFactor": 0.0025, "attenuationDistance": 0.4, "attenuationColor": [0.86, 0.94, 1.0]},
                                      "KHR_materials_specular": {"specularFactor": 1.0}})
        else:
            t_col = g.image(tex, "webp", 80, key="clear")
            m_clear = g.material("PET clear", (1, 1, 1, 1), t_col, 0.0, 0.06, "BLEND", True, t_nrm, 0.8,
                                 ext={"KHR_materials_ior": {"ior": 1.45}, "KHR_materials_specular": {"specularFactor": 1.0}})
    elif kind == "blue":
        # coloured PET: take the photo colour, translucent, frosted bands stay (they are in the photo)
        Aq = A.copy()
        tex = np.dstack([np.clip(Aq, 0, 255), np.full(Aq.shape[:2], 168, np.float32)]).astype(np.uint8)
        t_col = g.image(tex, "webp", 82, key="blue")
        Y = (0.3 * Aq[..., 0] + 0.59 * Aq[..., 1] + 0.11 * Aq[..., 2]) / 255.0
        h = cv2.GaussianBlur(Y, (0, 0), 1.0)
        dhx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8
        dhy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
        n = np.dstack([-dhx * 9, dhy * 9, np.ones_like(h)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        t_nrm = g.image(((n * 0.5 + 0.5) * 255).astype(np.uint8), "jpeg", 88, key="blue_n")
        m_clear = g.material("PET blue", (1, 1, 1, 1), t_col, 0.0, 0.12, "BLEND", True, t_nrm, 0.7,
                             ext={"KHR_materials_ior": {"ior": 1.45}})
    else:  # can
        t_col = g.image(np.clip(A, 0, 255).astype(np.uint8), "jpeg", 92, key="can")
        m_clear = None

    # ---------------- body / can pieces
    if kind == "can":
        # the photo's rim-adjacent rows carry cyan/blue glow reflections: replace the last/first rows of the printed body by the colour just inside
        i_lo, i_hi = int(0.10 * Hd), int(0.885 * Hd)
        top_ref = A[i_lo: i_lo + 30].mean(axis=0, keepdims=True)
        bot_ref = A[i_hi - 30: i_hi].mean(axis=0, keepdims=True)
        wt = np.clip((i_lo - np.arange(Hd)) / 10.0 + 0.5, 0, 1)[:, None, None]
        wb = np.clip((np.arange(Hd) - i_hi) / 10.0 + 0.5, 0, 1)[:, None, None]
        A = (A * (1 - wt) + top_ref * wt) * (1 - wb) + bot_ref * wb
        A = A.astype(np.float32)
        # rim rows by saturation
        sat = (A.max(2) - A.min(2)) / np.maximum(A.max(2), 1)
        rowsat = sat.mean(1)
        top_end = 90 / (y1 - y0) * Hd * 0 + int(np.nonzero(rowsat[: Hd // 4] > 0.35)[0][0]) if (rowsat[: Hd // 4] > 0.35).any() else 80
        bot_start = Hd - 1 - int(np.nonzero(rowsat[::-1][: Hd // 4] > 0.35)[0][0]) if (rowsat[::-1][: Hd // 4] > 0.35).any() else Hd - 80
        v_top, v_bot = 0.052, 0.930      # fixed rim bands (the photo rims carry blue glow reflections: never use them as colour)
        print("  can rim v", v_top, v_bot)
        m_rim = g.material("aluminium rim (neutral brushed)", (0.80, 0.81, 0.83, 1), None, 1.0, 0.36, "OPAQUE", True)
        m_body = g.material("printed can body", (1, 1, 1, 1), t_col, 0.0, 0.62, "OPAQUE", False)
        full = lathe(ys_m, rs_m, c["segs"], v=vrow, name="can")
        # split by ring into three prims
        parts_ = []
        ringv = vrow
        cuts = [0.0, v_top, v_bot, 1.01]
        cols = c["segs"] + 1
        for k, mat in enumerate([m_rim, m_body, m_rim]):
            sel = np.nonzero((ringv >= cuts[k] - 1e-9) & (ringv <= cuts[k + 1] + 1e-9))[0]
            if k == 0:
                sel = np.nonzero(ringv <= v_top)[0]
            if k == 2:
                sel = np.nonzero(ringv >= v_bot)[0]
            i0, i1 = max(sel[0] - (1 if k > 0 else 0), 0), min(sel[-1] + 2, len(ringv))
            if k == 0:
                i0 = 0
            sub = lathe(ys_m[i0:i1], rs_m[i0:i1], c["segs"], v=vrow[i0:i1], name=["rim_top", "body", "rim_bottom"][k], material=mat)
            prims.append(sub)
        near_top = ys_m > ys_m[0] - 0.006
        near_bot = ys_m < ys_m[-1] + 0.006
        R_top = float(rs_m[near_top].max())      # the very first silhouette row is the rounded corner (tiny radius): use the seam radius
        R_bot = float(rs_m[near_bot].max())
        print("  can ends: seam radius %.1f mm, bottom radius %.1f mm" % (R_top * 1000, R_bot * 1000))
        prims += parts.can_lid(g, R_top, float(ys_m[0]) + 0.003)
        prims += parts.can_bottom(g, R_bot, 0.0)
    else:
        body = lathe(ys_m, rs_m, c["segs"], v=vrow, name="body", material=m_clear)
        prims.append(body)

    # ---------------- cap
    if cap:
        ct, cb = cap
        crow = np.arange(ct, cb + 1, 2).astype(float)
        crow = np.append([ct - 0.5], crow)
        cr = rF(crow)
        cr[0] = 0.0
        k = c.get("knurl")
        disp = None
        if k:
            ka, kb, nteeth, amp = k

            def disp(T, Yy, ka=ka, kb=kb, nteeth=nteeth, amp=amp):
                ypx = y1 - Yy / mpp
                msk = SMOOTH(ka - 2, ka + 3, ypx) * (1 - SMOOTH(kb - 3, kb + 2, ypx))
                return amp * msk * (0.5 * np.cos(nteeth * T) - 0.5)

        cap_color = (0.30, 0.38, 0.85) if kind == "blue" else (0.93, 0.95, 0.98)
        if kind == "blue":
            m_cap = g.material("cap blue", (0.06, 0.18, 0.80, 1), None, 0.0, 0.28,
                               ext={"KHR_materials_clearcoat": {"clearcoatFactor": 0.6, "clearcoatRoughnessFactor": 0.1}})
        elif name == "bottle-625ml":
            m_cap = g.material("cap white", (0.95, 0.96, 0.97, 1), None, 0.0, 0.42, "OPAQUE", True)
        else:
            m_cap = g.material("cap white", (0.95, 0.96, 0.97, 1), None, 0.0, 0.42, "OPAQUE", True)
        if kind == "pet":
            capm = parts.pet_cap(g, m_cap, (y1 - ct) * mpp, (cb - ct) * mpp, float(rF(ct + 0.4 * (cb - ct))) * mpp, nribs=88 if name == "bottle-625ml" else 112)
        else:
            capm = lathe((y1 - crow) * mpp, cr * mpp, c["segs"] if not k else 144, disp=disp, name="cap", material=m_cap)
        prims.extend(capm if isinstance(capm, list) else [capm])
        # the cap underside / tamper band closes against the neck, nothing else visible

    # ---------------- label ring (pet bottles) / label patch (20 L)
    if lab:
        segsL = 128
        thL = np.linspace(-np.pi, np.pi, segsL + 1)
        nL = 28
        vv = np.linspace(0, 1, nL)[:, None]
        Ypx = (band_top + vv * (band_bot - band_top)) * np.ones((1, segsL + 1))
        Rpx = rF(Ypx) + (2.0 if c.get('water') else 1.2)
        # label atlas
        Wl, Hl = 2048, 640
        thA = (np.arange(Wl) / (Wl - 1) - 0.5) * 2 * np.pi
        v = (np.arange(Hl) / (Hl - 1))[:, None]
        rb = band_top + v * (band_bot - band_top)
        # front art is bottom-aligned in the band (extra rows above it replicate its plain top edge); back art keeps its native scale
        yFl = np.clip(fT2 + (rb - (band_bot - (fB2 - fT2))), fT2, fB2)
        yBl = np.clip(b0 + (rb - bT_eq) * sb, b0, b1)
        Fl = unwrap(F, cxF, rF, yFl, Wl, thA, +1, 0.975)
        Bl = unwrap(B, cxB, rB, yBl, Wl, thA, -1, 0.975)
        # rows above the front art (band is taller than the front label): flat label navy, not a smeared copy of the edge row
        raw_y = fT2 + (rb - (band_bot - (fB2 - fT2)))
        strip = F[int(fT2) + 4: int(fT2) + 10, int(cxF - 0.35 * rF(fT2 + 6)): int(cxF + 0.35 * rF(fT2 + 6))].reshape(-1, 3)
        navy = np.median(strip, axis=0).astype(np.float32)
        mpad = np.clip((fT2 + 1 - raw_y) / 6.0, 0, 1)[:, :, None] * np.ones((1, Wl, 1), np.float32)
        Fl = Fl * (1 - mpad) + navy[None, None, :] * mpad
        Fl = unsharp(Fl, 0.7, 1.8)
        wl = wfront(thA)[None, :, None]
        if views:
            aca = np.abs(thA)
            wF2 = (1 - SMOOTH(47 * DEG, 53 * DEG, aca))[None, :, None]
            # each turnaround view is used once, in its own window (front 0, left +90, back 180, right -90): no panel is repeated
            wL2 = ((thA > 0) * SMOOTH(47 * DEG, 53 * DEG, aca) * (1 - SMOOTH(112 * DEG, 126 * DEG, aca)))[None, :, None]
            wR2 = ((thA < 0) * SMOOTH(47 * DEG, 53 * DEG, aca) * (1 - SMOOTH(92 * DEG, 108 * DEG, aca)))[None, :, None]
            wB2 = 1 - wF2 - wL2 - wR2
            if LABEL_VARIANT == "A" and "back" in views:
                vb = views["back"]
                rawb = vb["Lt"] + 3 + (rb - band_top) / (band_bot - band_top) * (vb["Lb"] - vb["Lt"] - 6)
                Bl = back_remap(vb, np.clip(rawb, vb["Lt"] + 3, vb["Lb"] - 3), thA)
            Sl = {}
            for sign, nm in ((1, "left"), (-1, "right")):
                v_ = views[nm]
                raw = v_["Lt"] + 3 + (rb - (band_bot - (fB2 - fT2))) * ((v_["Lb"] - v_["Lt"] - 6) / (fB2 - fT2))
                part = side_remap(v_, np.clip(raw, v_["Lt"] + 3, v_["Lb"] - 3), thA, sign)
                mp = np.clip((v_["Lt"] + 4 - raw) / 6.0, 0, 1)[:, :, None]
                Sl[sign] = part * (1 - mp) + navy[None, None, :] * mp
            Sla = np.where((thA > 0)[None, :, None], Sl[1], Sl[-1])
            # two row regions with their own registration: icons/wordmark rows and the 'Cont. Neto / volume' text rows (the latter
            # sits across the front/side crossover, so its seam is placed left of the text instead)
            k = int(0.78 * Hl)
            Lt_ = compose_label(Fl[:k], Sl[1][:k], Sl[-1][:k], Bl[:k], thA, (46, 58), (56, 74), " top", fneg=c["sheet"].get("fneg_top"))
            Lb_ = compose_label(Fl[k:], Sl[1][k:], Sl[-1][k:], Bl[k:], thA, (34, 46), (50, 72), " bottom", fneg=(-58, -46))
            ft = np.clip((np.arange(Hl) - k) / 16.0 + 0.5, 0, 1)[:, None, None]
            Lfull = np.concatenate([Lt_, Lb_], 0).astype(np.float32)
            blend_rows = np.arange(max(k - 8, 0), min(k + 8, Hl))
            for r_ in blend_rows:      # vertical feather between the two registered regions
                a_ = Lt_[min(r_, k - 1)].astype(np.float32) if r_ < k else Lt_[k - 1].astype(np.float32)
                b_ = Lb_[max(r_ - k, 0)].astype(np.float32)
                Lfull[r_] = a_ * (1 - ft[r_, 0, 0]) + b_ * ft[r_, 0, 0]
            L = np.clip(Lfull, 0, 255).astype(np.uint8)
        else:
            L = np.clip(Fl * wl + Bl * (1 - wl), 0, 255).astype(np.uint8)
        t_lab = g.image(L, "jpeg", 93, key="label")
        m_lab = g.material("printed label", (1, 1, 1, 1), t_lab, 0.0, 0.62, "OPAQUE", False,
                           ext={"KHR_materials_specular": {"specularFactor": 0.35}})
        T2 = np.repeat(thL[None, :], nL, 0)
        prims.append(lathe_grid((y1 - Ypx) * mpp, Rpx * mpp, T2, "label", m_lab))
        Image.fromarray(L).save(OUT / "preview" / f"_atlas_label_{name}.png")
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(OUT / "preview" / f"_atlas_body_{name}.png")

    if c.get("base"):
        prims.append(parts.pet_base(g, rs_m[len(rows_px) - 1] * 0.985, mpp))
    if False and c.get("captop"):   # superseded by the parametric cap (parts.pet_cap)
        prims.append(parts.cap_top_disc(g, (y1 - (cap[0] - 0.5)) * mpp + 0.0002, rF(cap[0] + 7) * mpp * 0.93))
    extra_nodes = []
    if name == "bidon-20l":
        prims += parts.label_20l(g, F_orig, cxF, rF, y1, mpp)
        prims.append(parts.base_20l(g, rs_m[len(rows_px) - 1] * 0.985, mpp))
        prims.append(parts.cap_top_20l(g, (y1 - (cap[0] - 0.5)) * mpp + 0.0002, rF(cap[0] + 8) * mpp * 0.93))
        import tap
        P_, lev_, piv_ = tap.make_tap(g, "bottle")
        y_ax = (y1 - 1180) * mpp + 0.0258
        r_w = float(rF(y1 - y_ax / mpp)) * mpp
        place = np.array([0.0, y_ax, r_w - 0.0006])
        for p_ in P_:
            transform(p_, None, place)
        prims += P_
        extra_nodes.append(g.node("faucet_lever", g.mesh("faucet_lever", lev_), t=list(place + np.array(piv_))))
    if c.get("handle"):
        prims += parts.handle_7l(g, y1, mpp)

    water_anim = None
    if c.get("water"):
        wc = c["water"]
        wshell, wband, wy, wR = parts.water_parts(g, rows_px, r_px, y1, mpp, wc["row"], os.environ.get("WATER_LOOK") or wc["look"],
                                              segs=max(48, int(c["segs"] * 0.6)))
        prims.append(wshell)         # alpha-blended shell outside the PET (label ring stays above it)
        wnode = g.node("water_surface", g.mesh("water_surface", [wband]), t=[0.0, wy, 0.0])
        extra_nodes.append(wnode)
        # 4 s seamless loop: small tilt about X and Z at different harmonics + a sub-millimetre bob (always playing, no textures)
        from scipy.spatial.transform import Rotation as Rot
        T, K = 4.0, 32
        tt = np.linspace(0, T, K + 1)
        ph = 2 * np.pi * tt / T
        # the rigid band must stay on the wall for every frame: its edge may move at most ~0.6 mm vertically
        # (tilt = 0.6 mm / band radius, capped at 1.1 deg) and the bob is 0.4 mm; the drag speed-up only changes playback speed
        tilt = min(1.1, float(np.degrees(0.0006 / wR)))
        rx = tilt * (np.sin(ph) + 0.25 * np.sin(3 * ph + 0.6))
        rz = 0.8 * tilt * np.sin(2 * ph + 0.9)
        quats = np.array([Rot.from_euler("xz", [a_, b_], degrees=True).as_quat() for a_, b_ in zip(rx, rz)])
        bob = 0.0004 * np.sin(3 * ph + 0.3)
        trans = np.array([[0.0, wy + d_, 0.0] for d_ in bob])
        water_anim = (wnode, tt, quats, trans)
    mesh = g.mesh(name, prims)
    node = g.node(name, mesh, children=extra_nodes or None)
    if water_anim:
        wnode, tt, quats, trans = water_anim
        g.animation("water", [(wnode, "rotation", tt, quats, "LINEAR"), (wnode, "translation", tt, trans, "LINEAR")])
    size = g.save(OUT / f"{name}.glb", [node], extras={"source": "traced from single-view photos", "height_m": c["H"]})
    print("  ->", name + ".glb", "%.2f MB" % (size / 1e6), "verts", sum(len(p.pos) for p in prims))


if __name__ == "__main__":
    (OUT / "preview").mkdir(exist_ok=True)
    for n in (sys.argv[1:] or list(CFG)):
        build(n)
