"""Detail parts: can lid, 20 L label patch, faucets, 7 L handle (stubs filled below)."""


# ---------------------------------------------------------------- 625 ml: base + cap top from the reference sheet
import cv2
import numpy as np
from common import *

SHEET = BACK / "Hoja de referencia de botella plástica.png"
BASE_C, BASE_R = (934, 2986), 212      # base seen from below in essential-625ml sheet (1248x3392); the older "Hoja" petaloid base is NOT used (see README)
SHEET625 = BACK / "essential-625ml.webp_5b1a700f_2K.jpg"
TOP_C, TOP_R = (1135, 262), 135        # cap top seen from above (white disc incl. serrated edge)


def _planar(img, cx, cy, R, n=768, flip=False):
    """Square planar crop (n x n) of a circular view; centre of the crop = centre of the circle, edge = radius R."""
    xs = (np.arange(n) / (n - 1) - 0.5) * 2 * R + cx
    ys = (np.arange(n) / (n - 1) - 0.5) * 2 * R + cy
    X, Y = np.meshgrid(xs, ys)
    if flip:
        X = 2 * cx - X
    return cv2.remap(img.astype(np.float32), X.astype(np.float32), Y.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def pet_base(g, R, mpp, y_base_rise=0.0, sheet=None, n_feet=6):
    sheet = load_rgb(SHEET625) if sheet is None else sheet
    """Petaloid base: polar grid with 6 feet, raised valleys between them, domed centre with gate boss.
    Texture/normal come from the 'base seen from below' view (planar projection)."""
    sheet = load_rgb(SHEET) if sheet is None else sheet
    crop = _planar(sheet, *BASE_C, BASE_R)
    Y = (0.3 * crop[..., 0] + 0.59 * crop[..., 1] + 0.11 * crop[..., 2]) / 255
    hp = Y - cv2.GaussianBlur(Y, (0, 0), 14)
    col = np.array([0.80, 0.90, 1.0]) * (1 - np.clip(hp * 6, 0, 1)[..., None]) + np.clip(hp * 6, 0, 1)[..., None]
    col = col * (1 - np.clip(-hp * 6, 0, 1)[..., None]) + np.array([0.5, 0.72, 0.95]) * np.clip(-hp * 6, 0, 1)[..., None]
    alpha = np.clip(0.10 + 3.0 * np.abs(hp) ** 0.9, 0.10, 0.80)
    tex = np.dstack([col * 255, alpha * 255]).astype(np.uint8)
    h = cv2.GaussianBlur(Y, (0, 0), 1.2)
    dx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3) / 8
    dy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3) / 8
    nrm = np.dstack([-dx * 5, dy * 5, np.ones_like(h)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    t_c = g.image(tex, "webp", 85, key="base")
    t_n = g.image(((nrm * 0.5 + 0.5) * 255).astype(np.uint8), "jpeg", 85, key="base_n")
    mat = g.material("PET base", (1, 1, 1, 1), t_c, 0.0, 0.08, "BLEND", True, t_n, 0.6)
    nr, nt = 28, 96
    rho = np.linspace(1.0, 0.0, nr)
    th = np.linspace(-np.pi, np.pi, nt + 1)
    RH, TH = np.meshgrid(rho, th, indexing="ij")
    ss = lambda a_, b_, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a_) / (b_ - a_), 0, 1))
    d_pod = np.abs(((TH + np.pi / 6) % (np.pi / 3)) - np.pi / 6)            # angle to the nearest of 6 spokes / pods (every 60 deg)
    foot = np.exp(-(d_pod / 0.15) ** 2) * ss(0.70, 0.78, RH) * (1 - ss(0.965, 0.995, RH))     # oval contact pods at the rim
    base_h = 0.0035 + 0.0022 * (1 - ss(0.0, 0.65, RH))                      # raised outer ring + shallow dome
    groove = np.exp(-(d_pod / 0.09) ** 2) * ss(0.12, 0.2, RH) * (1 - ss(0.62, 0.74, RH))     # six-spoke star
    Hh = base_h * (1 - foot) + 0.0006 - 0.0012 * groove + 0.0012 * (1 - ss(0.0, 0.1, RH))       # gate boss at the centre
    P = np.stack([RH * R * np.sin(TH), Hh, RH * R * np.cos(TH)], -1)
    N = grid_normals_open(P)
    uv = np.stack([0.5 + 0.5 * RH * np.sin(TH), 0.5 - 0.5 * RH * np.cos(TH)], -1)
    idx = grid_indices(nr, nt + 1).reshape(-1, 3)
    pos = P.reshape(-1, 3)
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    if (fn[:, 1] > 0).mean() > 0.5:     # base faces downward
        idx = idx[:, [0, 2, 1]]
        N = -N
    return Prim(pos, N.reshape(-1, 3), uv.reshape(-1, 2), idx.reshape(-1), mat, "base")


def cap_top_disc(g, y, r, sheet=None):
    sheet = load_rgb(SHEET) if sheet is None else sheet
    crop = _planar(sheet, *TOP_C, TOP_R, 512)
    t = g.image(np.clip(crop, 0, 255).astype(np.uint8), "jpeg", 92, key="captop")
    mat = g.material("cap top (from reference sheet)", (1, 1, 1, 1), t, 0.0, 0.4)
    p = disc(y, r, 96, True, mat, "cap_top", 0.0, 1.0, (0.5, 0.5))
    # planar UV: x->u, z->v
    p.uv = np.stack([0.5 + 0.5 * p.pos[:, 0] / r, 0.5 - 0.5 * p.pos[:, 2] / r], -1).astype(np.float32)
    return p

from parts_more import *
