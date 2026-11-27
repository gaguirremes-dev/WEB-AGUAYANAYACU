"""20 L bag-in-box (closed and opened-with-bag variants).

Textures: front = rectified 3/4 photo (upper part) + the straight-on bottom panel of 'Recrear_partes_de_caja' (lower part,
faucet inpainted out), left = rectified 3/4 photo, back = flat 'Panel trasero', top (lid) = top panel of 'Recrear_partes_de_caja'.
Right side / bottom = plain kraft (no photo exists).

    python build_box.py           # caja-20l.glb + caja-20l-abierta.glb
"""
import os
import cv2
import numpy as np
from PIL import Image

from common import *
import tap
import build_bag

H_M = 0.42                      # ASSUMED height (m)
WH = 0.745                      # width/height: 3/4-photo vanishing-point analysis (0.757) and the straight-on panel merge (0.742); the flat back panel alone suggests 0.675 but is vertically stretched
DW = 0.632                      # depth/width measured on the straight-on lid panel (841 x 1331 px)
W_M, D_M = H_M * WH, H_M * WH * DW
WALL = 0.004
LID_OPEN = 105      # degrees
LID_FLIP = False    # True: rotate the lid art 180 deg so it reads upright when seen from behind the opened lid

FRONT_Q = np.array([(358, 19), (1095, 106), (1096, 1195), (356, 1282)], np.float32)   # TL TR BR BL in the 3/4 photo
LEFT_Q = np.array([(84, 116), (358, 19), (356, 1282), (91, 1170)], np.float32)
REF = SRC / "traseras" / "caja-bolsa" / "Recrear_partes_de_caja_21fe6a99_2K.jpg"
LID_BOX = (369, 82, 1700, 923)          # x0,y0,x1,y1 of the lid panel in the reference sheet
FRONT_BOX = (369, 1032, 1700, 1962)     # bottom half: lower 47 % of the front face, straight-on
TAP_C = (1012, 1741)                    # flange centre in the reference sheet (px)


def rectify(img, quad, w, h):
    dst = np.array([(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)], np.float32)
    M = cv2.getPerspectiveTransform(quad, dst)
    return cv2.warpPerspective(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), M


def kraft_mask(rgb):
    x = rgb.astype(np.float32)
    R, G, B = x[..., 0], x[..., 1], x[..., 2]
    mx, mn = x.max(2), x.min(2)
    sat = (mx - mn) / np.maximum(mx, 1)
    return (R > G) & (G > B) & (sat > 0.35) & (sat < 0.75) & (mx > 70) & (mx < 235)


def flatten_light(rgb, target, sigma=70):
    km = kraft_mask(rgb).astype(np.float32)
    x = rgb.astype(np.float32)
    num = cv2.GaussianBlur(x * km[..., None], (0, 0), sigma)
    den = cv2.GaussianBlur(km, (0, 0), sigma)[..., None]
    illum = num / np.maximum(den, 1e-3)
    return np.clip(x * np.clip(target[None, None, :] / np.maximum(illum, 1.0), 0.6, 1.7), 0, 255)


def remove_tap_photo(photo):
    x0, x1, y0, y1 = 655, 835, 1000, 1200
    sub = photo[y0:y1, x0:x1].astype(int)
    R, B = sub[..., 0], sub[..., 2]
    sat = (sub.max(2) - sub.min(2)) / np.maximum(sub.max(2), 1)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = (B > R + 20) | ((sub.min(2) > 165) & (sat < 0.25) & (np.hypot(xx - 739, yy - 1084) < 75))
    m = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=4)
    big = np.zeros(photo.shape[:2], np.uint8)
    big[y0:y1, x0:x1] = m
    return cv2.inpaint(photo.copy(), big, 9, cv2.INPAINT_TELEA)


def remove_tap_ref(ref):
    out = ref.copy()
    yy, xx = np.mgrid[0:ref.shape[0], 0:ref.shape[1]]
    m = (np.hypot(xx - TAP_C[0], yy - TAP_C[1]) < 112).astype(np.uint8)
    b = (ref[..., 2] > 140) & (ref[..., 0] < 130) & (ref[..., 2] - ref[..., 0] > 60)
    m = np.maximum(m, cv2.dilate(b.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=3))
    m[:1500] = 0
    return cv2.inpaint(out, m, 9, cv2.INPAINT_TELEA)


def plain_kraft(color, n=512, seam_top=True, seed=1):
    rng = np.random.default_rng(seed)
    noise = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 1.2) * 3.0
    fine = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 14) * 6.0
    base = np.array(color, np.float32)[None, None, :] + (noise + fine)[..., None]
    if seam_top:
        y = int(0.012 * n)
        base[y:y + 2] *= 0.86
        base[:y] *= 1.03
    return np.clip(base, 0, 255).astype(np.uint8)


def quad(p0, ur, vu, mat, name, inset=0.0):
    wl, hl = np.linalg.norm(ur), np.linalg.norm(vu)
    un, vn = ur / wl, vu / hl
    bl = p0 + (un + vn) * inset
    w, h = wl - 2 * inset, hl - 2 * inset
    P = np.array([bl, bl + un * w, bl + un * w + vn * h, bl + vn * h])
    n = np.cross(un, vn)
    u0, u1, v0, v1 = inset / wl, 1 - inset / wl, inset / hl, 1 - inset / hl
    UV = np.array([(u0, 1 - v0), (u1, 1 - v0), (u1, 1 - v1), (u0, 1 - v1)])
    return Prim(P, [n] * 4, UV, [0, 1, 2, 0, 2, 3], mat, name)


def textures():
    photo = load_rgb(SRC / "Caja Yana Yacu_ Pureza en Cada Gota.png")
    panel = load_rgb(BACK / "Panel trasero de caja Yana Yacu.png")
    ref = load_rgb(REF)
    pm = mask_black_bg(panel, 25, close=3)
    ys, xs = np.nonzero(pm)
    panel = panel[ys.min() + 4: ys.max() - 3, xs.min() + 4: xs.max() - 3]
    target = np.median(panel[kraft_mask(panel)].reshape(-1, 3), axis=0).astype(np.float32)
    print("kraft target", target)
    Wf = 1024
    Hf = int(Wf / WH)
    front, Mf = rectify(remove_tap_photo(photo), FRONT_Q, Wf, Hf)
    # --- merge the straight-on lower panel (higher quality, true proportions)
    fx0, fy0, fx1, fy1 = FRONT_BOX
    pan = remove_tap_ref(ref)[fy0:fy1, fx0:fx1]
    s = Wf / pan.shape[1]
    pan = cv2.resize(pan, (Wf, int(pan.shape[0] * s)), interpolation=cv2.INTER_AREA)
    ph = pan.shape[0]
    # vertical alignment by template matching of the wave/drop art (top 200 rows of the panel)
    g1 = cv2.cvtColor(front, cv2.COLOR_RGB2GRAY)
    g2 = cv2.cvtColor(pan[:200, 80:-80], cv2.COLOR_RGB2GRAY)
    res = cv2.matchTemplate(g1[Hf - ph - 140: Hf - ph + 140], g2, cv2.TM_CCOEFF_NORMED)
    _, mv, _, loc = cv2.minMaxLoc(res)
    oy = Hf - ph - 140 + loc[1]
    print("front merge: match %.2f at row %d (expected %d)" % (mv, oy, Hf - ph))
    if mv < 0.35:
        oy = Hf - ph
    oy = int(np.clip(oy, 0, Hf - ph + 40))
    comp = front.astype(np.float32)
    h_take = min(ph, Hf - oy)
    w = np.clip((np.arange(h_take) - 0) / 40.0, 0, 1)[:, None, None]
    comp[oy: oy + h_take] = comp[oy: oy + h_take] * (1 - w) + pan[:h_take].astype(np.float32) * w
    front = flatten_light(comp, target)
    left, _ = rectify(photo, LEFT_Q, int(Hf * DW * WH), Hf)
    left = flatten_light(left, target, 90)
    left = np.clip(left + 0.6 * (left - cv2.GaussianBlur(left, (0, 0), 1.5)), 0, 255)
    back = flatten_light(panel, target, 120)
    lx0, ly0, lx1, ly1 = LID_BOX
    lid = flatten_light(ref[ly0:ly1, lx0:lx1], target, 120)
    for n_, a in (("front", front), ("left", left), ("back", back), ("lid", lid)):
        Image.fromarray(a.astype(np.uint8)).save(OUT / "preview" / f"_box_{n_}.png")
    tcx = (TAP_C[0] - fx0) / (fx1 - fx0)
    tap_xy = ((tcx - 0.5) * W_M, (fy1 - 1 - TAP_C[1]) / (fx1 - fx0) * W_M)
    print("tap flange centre (m)", tap_xy)
    return dict(front=front, left=left, back=back, top=lid), target, tap_xy


def build(open_=False):
    T, target, (tx, ty) = textures()
    g = GLB()
    tex = {k: g.image(v.astype(np.uint8), "jpeg", 90, key=k) for k, v in T.items()}
    kc = tuple(int(v) for v in target)
    tex["right"] = g.image(plain_kraft(kc, 512, True, 2), "jpeg", 88, key="right")
    tex["bottom"] = g.image(plain_kraft(kc, 512, False, 4), "jpeg", 88, key="bottom")
    tex["inner"] = g.image(plain_kraft((int(kc[0] * 0.9), int(kc[1] * 0.88), int(kc[2] * 0.85)), 512, False, 5), "jpeg", 85, key="inner")
    mat = {k: g.material(f"cardboard {k}", (1, 1, 1, 1), t, 0.0, 0.88) for k, t in tex.items()}
    if os.environ.get("WEB") != "1":
        tex["top_flip"] = g.image(np.rot90(T["top"].astype(np.uint8), 2).copy(), "jpeg", 90, key="top_flip")
    if os.environ.get("WEB") != "1":
        mat["top_flip"] = g.material("cardboard lid (flipped art)", (1, 1, 1, 1), tex["top_flip"], 0.0, 0.88)
    mat["edge"] = g.material("cardboard edge", tuple(float(v) for v in np.array(target) / 255 * 0.92) + (1.0,), None, 0.0, 0.9)

    hx, hz = W_M / 2, D_M / 2
    b = 0.0012
    X, Y, Z = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    faces = {
        "front": (np.array([-hx, 0, hz]), X * W_M, Y * H_M),
        "back": (np.array([hx, 0, -hz]), -X * W_M, Y * H_M),
        "left": (np.array([-hx, 0, -hz]), Z * D_M, Y * H_M),
        "right": (np.array([hx, 0, hz]), -Z * D_M, Y * H_M),
        "bottom": (np.array([-hx, 0, -hz]), X * W_M, Z * D_M),
    }
    if not open_:
        faces["top"] = (np.array([-hx, H_M, hz]), X * W_M, -Z * D_M)
    prims = [quad(p0, ur, vu, mat[k], k, b) for k, (p0, ur, vu) in faces.items()]

    # bevel strips + corner triangles (plain kraft)
    C = lambda s: np.array([s[0] * hx, H_M / 2 + s[1] * H_M / 2, s[2] * hz])
    def inset(sv, a):
        s2 = np.array(sv, float); s2[a] = 0
        return C(sv) - b * s2
    pos, nrm, idx = [], [], []
    def add_tri(p, n):
        o = len(pos); pos.extend(p); nrm.extend([n] * 3); idx.extend([o, o + 1, o + 2])
    def orient(p, n):
        return p if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), n) > 0 else [p[0], p[2], p[1]]
    for a in range(3):
        for bb in range(a + 1, 3):
            c = 3 - a - bb
            for sa in (-1, 1):
                for sb in (-1, 1):
                    n = np.zeros(3); n[a] = sa; n[bb] = sb; n /= np.linalg.norm(n)
                    if open_ and ((a == 1 and sa == 1) or (bb == 1 and sb == 1)):
                        continue
                    ends = []
                    for sc in (-1, 1):
                        s = [0, 0, 0]; s[a] = sa; s[bb] = sb; s[c] = sc
                        ends.append((inset(s, a), inset(s, bb)))
                    q = [ends[0][0], ends[1][0], ends[1][1], ends[0][1]]
                    add_tri(orient([q[0], q[1], q[2]], n), n); add_tri(orient([q[0], q[2], q[3]], n), n)
    for sx in (-1, 1):
        for sy in (-1, 1):
            if open_ and sy == 1:
                continue
            for sz in (-1, 1):
                s = (sx, sy, sz)
                add_tri(orient([inset(s, 0), inset(s, 1), inset(s, 2)], np.array(s, float) / np.sqrt(3)), np.array(s, float) / np.sqrt(3))
    prims.append(Prim(np.array(pos), np.array(nrm), np.zeros((len(pos), 2)), np.array(idx), mat["edge"], "bevel"))

    if not open_:   # closed variant (unlisted): static tap on the face
        P, _, _ = tap.make_tap(g, "box")
        for p in P:
            transform(p, None, (tx, ty, hz - 0.0003))
        prims += P

    name = "caja-20l" if open_ else "caja-20l-cerrada"
    hp = None
    if open_:
        w = WALL
        inner = mat["inner"]
        prims += [
            quad(np.array([-hx + w, w, hz - w]), -Z * (D_M - 2 * w), Y * (H_M - w), inner, "in_left"),
            quad(np.array([hx - w, w, -hz + w]), Z * (D_M - 2 * w), Y * (H_M - w), inner, "in_right"),
            quad(np.array([hx - w, w, hz - w]), -X * (W_M - 2 * w), Y * (H_M - w), inner, "in_front"),
            quad(np.array([-hx + w, w, -hz + w]), X * (W_M - 2 * w), Y * (H_M - w), inner, "in_back"),
            quad(np.array([-hx + w, w, hz - w]), X * (W_M - 2 * w), -Z * (D_M - 2 * w), inner, "in_floor"),
        ]
        # top rim of the walls (cardboard thickness)
        for p0, ur, vu in ((np.array([-hx, H_M, hz]), X * W_M, -Z * w), (np.array([-hx, H_M, -hz + w]), X * W_M, -Z * w),
                           (np.array([-hx, H_M, hz - w]), X * w, -Z * (D_M - 2 * w)), (np.array([hx - w, H_M, hz - w]), X * w, -Z * (D_M - 2 * w))):
            prims.append(quad(p0, ur, vu, mat["edge"], "rim"))
        # lid = real 3 mm cardboard slab hinged on the back top edge: printed outer face, plain kraft inner face, 4 edge strips
        LID_T = 0.003
        hinge = np.array([0.0, H_M, -hz])
        R = rot_x(np.radians(-LID_OPEN))
        lid = []
        top_art = mat["top_flip"] if (LID_FLIP and "top_flip" in mat) else mat["top"]
        lid.append(quad(np.array([-hx, H_M + LID_T, hz]), X * W_M, -Z * D_M, top_art, "lid_outer", b))   # faces up, art as in the Recrear panel
        lid.append(quad(np.array([hx, H_M, hz]), -X * W_M, -Z * D_M, mat["inner"], "lid_inner", b))       # faces down
        for p0, ur, vu in ((np.array([-hx, H_M, hz]), X * W_M, Y * LID_T), (np.array([hx, H_M, -hz]), -X * W_M, Y * LID_T),
                           (np.array([-hx, H_M, -hz]), Z * D_M, Y * LID_T), (np.array([hx, H_M, hz]), -Z * D_M, Y * LID_T)):
            lid.append(quad(p0, ur, vu, mat["edge"], "lid_edge"))
        for lp in lid:
            lp.pos = ((lp.pos - hinge) @ R.T + hinge).astype(np.float32)
            lp.nrm = (lp.nrm @ R.T).astype(np.float32)
        prims += lid
        # plastic flange left on the face when the bag (and its tap) is taken out: white ring + short stub, dark-grey (not black) bore
        wh = g.material("flange white", (0.93, 0.94, 0.95, 1), None, 0.0, 0.45, "OPAQUE", True)
        bore = g.material("flange bore", (0.20, 0.21, 0.23, 1), None, 0.0, 0.85, "OPAQUE", True)
        mm = 0.001
        ring = disc(0.0, 23.6 * mm, 64, True, wh, "flange_ring", r_in=10.5 * mm)
        stub = lathe(np.array([0.0, 8.0, 8.0, 1.0, 1.0]) * mm, np.array([11.0, 11.0, 7.6, 7.6, 0.0]) * mm, 48, outward_check=False, material=wh, name="flange_stub")
        bore_d = disc(1.0 * mm, 7.6 * mm, 48, True, bore, "flange_bore")
        for pr in (ring, stub, bore_d):
            transform(pr, rot_x(np.pi / 2), (tx, ty, hz + 0.0004))
        hp = [ring, stub, bore_d]
    mesh = g.mesh(name, prims)
    box_node = g.node("box", mesh)
    kids = [box_node]
    if open_:
        # refill bag (with its tap) = separate node; clip 'bag-out': up through the open top, over the right wall, down to the floor beside the box
        bag_p, zf = build_bag.make_bag(g, tap_z=hz)
        bag_mesh = g.mesh("bag", bag_p)
        tap_node = g.node("tap", g.mesh("tap", build_bag.tap_prims(g, hz)))
        bag0 = np.array([tx, WALL + 0.002, 0.0])
        bag_node = g.node("bag", bag_mesh, t=list(bag0), children=[tap_node])
        hole_node = g.node("tap_hole", g.mesh("tap_hole", hp), s=[0, 0, 0])
        kids += [hole_node, bag_node]
        from scipy.spatial.transform import Rotation as Rot
        Xr = W_M / 2 + build_bag.BAG_W / 2 + 0.04          # bag centre offset to the right of the box centre line (small gap between them)
        yfl = 0.0013                                       # bag bottom seal resting on the SAME floor plane as the box
        way = np.array([bag0, [tx, H_M + 0.045, 0.0], [tx + Xr, H_M + 0.045, 0.0], [tx + Xr, yfl, 0.035]])
        P = way.copy()
        for _ in range(3):                                  # Chaikin corner rounding, end points kept
            Q = [P[0]]
            for i in range(len(P) - 1):
                Q += [0.75 * P[i] + 0.25 * P[i + 1], 0.25 * P[i] + 0.75 * P[i + 1]]
            Q.append(P[-1])
            P = np.array(Q)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        sg = L / L[-1]
        ss = lambda a_, b_, x_: (lambda t_: t_ * t_ * (3 - 2 * t_))(np.clip((x_ - a_) / (b_ - a_), 0, 1))
        roll = -10 * np.sin(np.pi * np.clip((sg - 0.30) / 0.48, 0, 1))            # lean into the sideways move
        yaw = -14 * ss(0.55, 1.0, sg)                                               # turn label + tap toward the viewer
        pitch = -3 * ss(0.8, 1.0, sg)                                               # relaxed, slightly leaning pose on the floor
        quats = np.array([Rot.from_euler("yzx", [yw, rl, pt], degrees=True).as_quat() for yw, rl, pt in zip(yaw, roll, pitch)])
        for i in range(1, len(quats)):
            if np.dot(quats[i], quats[i - 1]) < 0:
                quats[i] = -quats[i]
        s_show = float(sg[np.argmax(P[:, 1] >= H_M + 0.02)])                        # tap visible again once it is above the rim
        g.animation("bag-out", [
            (bag_node, "translation", sg, P, "LINEAR"),
            (bag_node, "rotation", sg, quats, "LINEAR"),
            (hole_node, "scale", [0.0, 0.03], [[0, 0, 0], [1, 1, 1]], "STEP"),
            (tap_node, "scale", [0.0, 0.02, s_show], [[1, 1, 1], [0, 0, 0], [1, 1, 1]], "STEP"),
        ])
        # invisible bounds hint so the shadow plane / auto camera cover the bag's final spot
        ghost = g.material("bounds hint", (0, 0, 0, 0), None, 0.0, 1.0, "BLEND", True)
        gx = tx + Xr + 0.2
        gp = Prim([(-0.2, 0, 0.0), (gx, 0, 0.0), (gx, 0.01, 0.0)], [(0, 0, 1)] * 3, [(0, 0), (1, 0), (1, 1)], [0, 1, 2], ghost, "bounds")
        kids.append(g.node("bounds", g.mesh("bounds", [gp])))
        print("   bag path: %d keys, tap shown at s=%.2f, end offset x=%.3f" % (len(P), s_show, Xr))
    root = g.node(name, children=kids)
    size = g.save(OUT / f"{name}.glb", [root], extras={"height_m": H_M, "dims_m": [W_M, H_M, D_M]})
    print("-> %s.glb %.2f MB" % (name, size / 1e6), "W,D,H = %.3f %.3f %.3f" % (W_M, D_M, H_M))


if __name__ == "__main__":
    (OUT / "preview").mkdir(exist_ok=True)
    build(False)
    build(True)
    build_bag.build()
