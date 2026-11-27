"""20 L refill bag (bolsa de recarga): metallised foil pillow bag with sealed edges, crinkle normal map, spout fitting
and a PROPOSED Yana Yacu label (no real bag artwork exists). Third-party bag photos were used only as structural
references (shape, seals, fitting position); nothing of their artwork is reproduced.

    python build_bag.py
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import *
import tap
from parts_more import cyl, MM

BAG_W, BAG_H, BAG_T = 0.300, 0.405, 0.186   # flat width, height, max inflated thickness (metres) - ASSUMED, fits the box
SEAL = 0.012                                # heat-sealed margin on all four edges
TAP_Z = 0.099                               # tap flange plane in bag-local z (= half box depth)
SPOUT = (0.0, 0.050 - 0.006)                # fitting position on the front: x, y above the bag bottom
LOGO = REPLICAS.parents[2] / "contendio" / "logo" / "yana-yacu-logo.png"
NAVY = (11, 42, 74)


def thickness(x, y):
    """Half thickness of the inflated pillow at (x, y) (bag-local metres, y from the bottom)."""
    ex = np.clip((BAG_W / 2 - np.abs(x) - SEAL) / (BAG_W / 2 - SEAL), 0, 1)
    ey = np.clip((np.minimum(y, BAG_H - y) - SEAL) / (BAG_H / 2 - SEAL), 0, 1)
    f = lambda e: np.sin(np.pi * e / 2) ** 0.22
    return BAG_T / 2 * f(ex) * f(ey) * (0.82 + 0.18 * ey)


def crinkle_maps(n=1024, seed=7):
    """Procedural foil crinkles: random creases + fbm noise -> (basecolor RGB, normal RGB)."""
    rng = np.random.default_rng(seed)
    h = np.zeros((n, n), np.float32)
    for sigma, amp in ((40, 1.4), (16, 0.9), (6, 0.35)):
        h += cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), sigma) * amp * sigma * 0.08
    cr = np.zeros((n, n), np.float32)
    for _ in range(150):  # creases (mostly vertical-ish, like the real pillow-bag foil)
        x0, y0 = rng.uniform(0, n, 2)
        ang = rng.normal(np.pi / 2, 1.0)
        ln = rng.uniform(30, 120)
        x1, y1 = x0 + ln * np.cos(ang), y0 + ln * np.sin(ang)
        cv2.line(cr, (int(x0), int(y0)), (int(x1), int(y1)), float(rng.uniform(0.4, 1.0)) * rng.choice([-1, 1]), 1, cv2.LINE_AA)
    h += cv2.GaussianBlur(cr, (0, 0), 3.0) * 1.2
    h = cv2.GaussianBlur(h, (0, 0), 0.8)
    dx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8
    dy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
    nm = np.dstack([-dx * 1.3, dy * 1.3, np.ones_like(h)])
    nm /= np.linalg.norm(nm, axis=2, keepdims=True)
    v = np.clip(0.88 + 0.35 * h / (np.abs(h).max() + 1e-6), 0.7, 1.0)
    base = np.dstack([v * 0.80, v * 0.84, v * 0.91]) * 255
    return base.astype(np.uint8), ((nm * 0.5 + 0.5) * 255).astype(np.uint8)


def label_image(w=1400, h=900):
    """PROPOSED label built only from repo logo + text in the box style."""
    im = Image.new("RGB", (w, h), NAVY)
    d = ImageDraw.Draw(im)
    logo = Image.open(LOGO).convert("RGBA")
    lw = int(w * 0.72)
    logo = logo.resize((lw, int(lw * logo.height / logo.width)), Image.LANCZOS)
    im.paste(logo, ((w - lw) // 2, int(h * 0.04)), logo)
    f1 = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", int(h * 0.105))
    f2 = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", int(h * 0.085))
    y = int(h * 0.62)
    for txt, f, col in (("AGUA DE MESA", f1, (255, 255, 255)), ("SIN GAS", f2, (255, 255, 255))):
        tw = d.textlength(txt, font=f)
        d.text(((w - tw) / 2, y), txt, font=f, fill=col)
        y += int(h * 0.125)
    d.rectangle([w * 0.18, y + 4, w * 0.82, y + 12], fill=(30, 190, 245))
    f3 = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", int(h * 0.07))
    t = "Cont. Neto 20 L"
    d.text(((w - d.textlength(t, font=f3)) / 2, y + 26), t, font=f3, fill=(255, 255, 255))
    return np.array(im)


def make_bag(g, cx=0.0, cy=0.0, cz=0.0, seg_u=56, seg_v=90, tap_z=None):
    tap_z = TAP_Z if tap_z is None else tap_z
    """Returns prims (bag-local origin = bottom centre of the bag, front = +Z), translated by (cx, cy, cz)."""
    base, nrm = crinkle_maps()
    t_c = g.image(base, "jpeg", 86, key="foil")
    t_n = g.image(nrm, "jpeg", 86, key="foil_n")
    foil = g.material("metallised foil", (1, 1, 1, 1), t_c, 0.85, 0.36, "OPAQUE", True, t_n, 0.8)
    u = np.linspace(0, 1, seg_u + 1)
    v = np.linspace(0, 1, seg_v + 1)
    X = (u[None, :] - 0.5) * BAG_W * np.ones((len(v), 1))
    Yb = v[:, None] * BAG_H * np.ones((1, len(u)))
    T = thickness(X, Yb) + 0.0006
    prims = []
    for sgn, nm_ in ((1, "bag_front"), (-1, "bag_back")):
        P = np.stack([X, Yb, sgn * T], -1)
        N = grid_normals_open(P) * sgn
        uv = np.stack([np.broadcast_to(u[None, :], X.shape) * 1.0, np.broadcast_to(1 - v[:, None], X.shape)], -1)
        idx = grid_indices(len(v), len(u)).reshape(-1, 3)
        pos = P.reshape(-1, 3)
        fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
        if (fn[:, 2] * sgn < 0).mean() > 0.5:
            idx = idx[:, [0, 2, 1]]
        prims.append(Prim(pos, N.reshape(-1, 3), uv.reshape(-1, 2), idx.reshape(-1), foil, nm_))
    # ----- proposed label on the front sheet
    lw, lh = 0.150, 0.096
    cyl_ = 0.265
    lab = g.image(label_image(), "jpeg", 90, key="bag_label")
    m_lab = g.material("PROPOSED label", (1, 1, 1, 1), lab, 0.0, 0.5, "OPAQUE", False)
    nu, nv = 24, 16
    lx = np.linspace(-lw / 2, lw / 2, nu + 1)[None, :] * np.ones((nv + 1, 1))
    ly = (cyl_ - lh / 2 + np.linspace(0, lh, nv + 1))[:, None] * np.ones((1, nu + 1))
    LP = np.stack([lx, ly, thickness(lx, ly) + 0.0014], -1)
    LN = grid_normals_open(LP)
    luv = np.stack([np.broadcast_to(np.linspace(0, 1, nu + 1)[None, :], lx.shape), np.broadcast_to(1 - np.linspace(0, 1, nv + 1)[:, None], lx.shape)], -1)
    idx = grid_indices(nv + 1, nu + 1).reshape(-1, 3)
    pos = LP.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    if (fn[:, 2] < 0).mean() > 0.5:
        idx = idx[:, [0, 2, 1]]
    prims.append(Prim(pos, LN.reshape(-1, 3), luv.reshape(-1, 2), idx.reshape(-1), m_lab, "label_proposed"))
    # ----- spout fitting: weld flange on the foil + neck (7 mm shank radius, same as the box tap) reaching the tap flange plane
    white = g.material("fitting white", (0.94, 0.95, 0.96, 1), None, 0.0, 0.35)
    sx, sy = SPOUT
    zf = float(thickness(np.array(sx), np.array(sy)))
    fl = cyl([(0.003, 17 * MM * 0.95), (0.0, 17 * MM), (-0.002, 17 * MM), (-0.002, 0), (0.003, 0)], 48, white, "fitting_flange")
    neck = cyl([(tap_z - zf, 7 * MM), (0.003, 7 * MM), (0.003, 0), (tap_z - zf, 0)], 32, white, "fitting_neck")
    for p in (fl, neck):
        transform(p, rot_x(np.pi / 2), (sx, sy, zf))
    prims += [fl, neck]
    for p in prims:
        transform(p, None, (cx, cy, cz))
    return prims, zf


def tap_prims(g, tap_z=TAP_Z):
    """The box tap (all blue, wings, white flange) mounted on the bag fitting, bag-local coordinates."""
    P, _, _ = tap.make_tap(g, "box")
    for p in P:
        transform(p, None, (SPOUT[0], SPOUT[1], tap_z))
    return P


def build():
    g = GLB()
    prims, zf = make_bag(g)
    prims += tap_prims(g)
    node = g.node("bolsa-recarga-20l", g.mesh("bolsa-recarga-20l", prims))
    size = g.save(OUT / "bolsa-recarga-20l.glb", [node], extras={"note": "label is a PROPOSAL; foil crinkles are procedural"})
    print("-> bolsa-recarga-20l.glb %.2f MB" % (size / 1e6), "front surface at spout z=%.3f" % zf)


if __name__ == "__main__":
    build()
