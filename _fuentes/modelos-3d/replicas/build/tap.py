"""Parametric tap ('caño') mesh sets, in millimetre-derived metres.

Local frame: origin on the container wall surface at the shank axis, +Z = outward from the wall, +Y = up.

Variant "bottle": the white/blue push-lever tap seen in caño.png / caño 2.webp / caño 3.jpg (and in the 20 L photos):
    white threaded shank + round flange + hex nut, white elbow body, collar ring (blue, ribbed), pivot lug,
    blue paddle lever (separate node), white rectangular spout angled outward/down.
Variant "box": the all-blue bag-in-box tap seen head-on in the 3/4 box photo: white round flange, blue
    trophy-shaped barrel with top disc, two side wings and a vertical slit. It re-uses the same flange/shank builders.
"""
import numpy as np

from common import *
from parts_more import cyl, extrude_convex, rounded_poly, SS, MM

BLUE = (0.075, 0.20, 0.75, 1)      # sampled from the photos (#1f3fbf-ish)
BLUE_BOX = (0.07, 0.42, 0.90, 1)   # the box tap is a lighter, cyan-leaning blue in the 3/4 photo
WHITE = (0.94, 0.95, 0.96, 1)


def _mats(g, blue):
    return dict(
        blue=g.material("tap blue plastic", blue, None, 0.0, 0.38,
                        ext={"KHR_materials_clearcoat": {"clearcoatFactor": 0.15, "clearcoatRoughnessFactor": 0.3}}),
        white=g.material("tap white plastic", WHITE, None, 0.0, 0.32,
                         ext={"KHR_materials_clearcoat": {"clearcoatFactor": 0.25, "clearcoatRoughnessFactor": 0.3}}),
        dark=g.material("tap bore / slit", (0.04, 0.06, 0.09, 1), None, 0.0, 0.85),
        steel=g.material("tap pin", (0.75, 0.77, 0.80, 1), None, 1.0, 0.3),
    )


def _z_axis(prim, z0=0.0):
    """Turn a Y-axis lathe into a Z-axis one (bottom of lathe y=0 -> z=z0, +y -> +z)."""
    transform(prim, rot_x(np.pi / 2), (0, 0, z0))
    return prim


def hex_prism(r, z0, z1, mat, name="hex"):
    pts = [(r * np.cos(a), r * np.sin(a)) for a in np.arange(6) * np.pi / 3]
    return extrude_convex(pts, z0, z1, mat, name)


def flange_shank(m, flange_r, flange_t, shank_r, z_end, hex_r=10 * MM, with_nut=True):
    """Common wall-side hardware: flange resting on the outside wall (z 0..t), threaded shank through the wall, hex nut inside."""
    P = []
    f = cyl([(flange_t, flange_r * 0.93), (flange_t * 0.7, flange_r), (0, flange_r), (0, 0), (flange_t, 0)], 64, m["white"], "flange")
    P.append(_z_axis(f, 0.0))
    # shank: from inside the wall out to the elbow
    sh = cyl([(z_end, shank_r), (flange_t, shank_r), (flange_t, 0), (z_end, 0)], 40, m["white"], "shank")
    P.append(_z_axis(sh, 0.0))
    thread = cyl([(0, shank_r * 0.92), (-12 * MM, shank_r * 0.92), (-12 * MM, 0)], 40, m["white"], "thread")
    P.append(_z_axis(thread, 0.0))
    if with_nut:
        P.append(hex_prism(hex_r, -9 * MM, -4 * MM, m["white"], "hex_nut"))
    return P


def make_tap(g, variant="bottle", z_axis=22 * MM):
    """Returns (static_prims, lever_prims_or_[], lever_pivot) in the local frame described above."""
    if variant == "box":
        return _box_tap(g)
    m = _mats(g, BLUE)
    P = flange_shank(m, 12.0 * MM, 3.5 * MM, 8.0 * MM, z_axis)
    za = z_axis
    # --- white vertical elbow body (rounded bottom merges into the spout)
    body = cyl([(5.0 * MM, 10.4 * MM), (4.0 * MM, 10.7 * MM), (-8 * MM, 10.7 * MM), (-12 * MM, 8.0 * MM), (-13 * MM, 0), (5 * MM, 0)], 56, m["white"], "elbow_body")
    transform(body, None, (0, 0, za))
    P.append(body)
    # --- rectangular spout, angled 35 deg off vertical, outward + down, with an oblique cut
    sec = rounded_poly(-8.5 * MM, -6.2 * MM, 8.5 * MM, 6.2 * MM, 3.0 * MM, 5)
    L = 21 * MM
    spout = extrude_convex(sec, 0, L, m["white"], "spout")
    inner = extrude_convex(rounded_poly(-6.0 * MM, -3.9 * MM, 6.0 * MM, 3.9 * MM, 2.0 * MM, 4), L - 0.2 * MM, L + 0.15 * MM, m["dark"], "spout_bore")
    for pr in (spout, inner):
        transform(pr, rot_x(np.radians(55)), (0, -5 * MM, za))
    P += [spout, inner]
    # --- blue ribbed collar
    rib = lambda T, Y: 0.0005 * (0.5 * np.cos(44 * T) - 0.5) * SS(5.2 * MM, 6 * MM, Y) * (1 - SS(13.0 * MM, 13.8 * MM, Y))
    collar = cyl([(14.4 * MM, 11.4 * MM), (14.0 * MM, 12.8 * MM), (5.2 * MM, 12.8 * MM), (4.2 * MM, 11.6 * MM), (4.2 * MM, 0),
                  (14.4 * MM, 0)], 72, m["blue"], "collar", disp=rib)
    transform(collar, None, (0, 0, za))
    P.append(collar)
    inner_top = cyl([(14.5 * MM, 9.6 * MM), (14.5 * MM, 0)], 56, m["dark"], "collar_well")
    transform(inner_top, None, (0, 0, za))
    P.append(inner_top)
    # --- pivot lug (static, part of the stem) on the wall side of the collar top
    lug = extrude_convex(rounded_poly(-6.2 * MM, 0, 6.2 * MM, 11 * MM, 1.5 * MM, 4), -3.2 * MM, 3.2 * MM, m["blue"], "lug")
    transform(lug, None, (0, 14.0 * MM, za - 5.5 * MM))
    P.append(lug)
    pin = cyl([(7.0 * MM, 1.1 * MM), (-7.0 * MM, 1.1 * MM), (-7.0 * MM, 0), (7.0 * MM, 0)], 16, m["steel"], "pin")
    transform(pin, rot_z(np.pi / 2), (0, 22.0 * MM, za - 5.5 * MM))
    P.append(pin)
    # --- paddle lever (separate node, pivot at the pin). Extends outward and ~25 deg upward.
    outline = rounded_poly(-5.2 * MM, -5.0 * MM, 5.2 * MM, 38 * MM, 2.2 * MM, 5)
    paddle = extrude_convex(outline, -1.9 * MM, 1.9 * MM, m["blue"], "paddle")
    ridges = []
    for k in range(5):  # grip ridges on the top face near the tip
        y = (22 + 2.6 * k) * MM
        ridges.append(extrude_convex([(-3.4 * MM, y), (3.4 * MM, y), (3.4 * MM, y + 1.1 * MM), (-3.4 * MM, y + 1.1 * MM)], 1.9 * MM, 2.5 * MM, m["blue"], "ridge"))
    hub = cyl([(5.2 * MM, 5.6 * MM), (-5.2 * MM, 5.6 * MM), (-5.2 * MM, 0), (5.2 * MM, 0)], 24, m["blue"], "hub")
    transform(hub, rot_z(np.pi / 2), (0, 0, 0))
    lev = [paddle] + ridges + [hub]
    R = rot_x(np.radians(65))      # local +Y (length) -> outward/up (sin25 up, cos25 out)
    for pr in lev:
        transform(pr, R, (0, 0, 0))
    pivot = (0.0, 22.0 * MM, za - 5.5 * MM)
    return P, lev, pivot


def _box_tap(g):
    """Bag-in-box tap, dimensions measured on the head-on panel (Recrear_partes_de_caja): flange r 23.6 mm, disc r 17.4 mm,
    wings span +-28.6 mm, total height 49 mm below the disc top. Origin = flange centre on the face plane."""
    m = _mats(g, BLUE_BOX)
    P = flange_shank(m, 23.6 * MM, 2.6 * MM, 7.0 * MM, 17 * MM, hex_r=10 * MM, with_nut=True)
    za = 17 * MM
    disc = cyl([(18.0 * MM, 15.0 * MM), (17.2 * MM, 16.8 * MM), (9.8 * MM, 17.4 * MM), (9.4 * MM, 16.6 * MM), (9.4 * MM, 0), (18.0 * MM, 0)], 72, m["blue"], "tap_top_disc")
    barrel = cyl([(9.4 * MM, 16.2 * MM), (0, 16.4 * MM), (-4.3 * MM, 16.0 * MM), (-13.5 * MM, 14.0 * MM), (-18 * MM, 12.6 * MM),
                  (-20.5 * MM, 8.5 * MM), (-22.5 * MM, 6.5 * MM), (-25.5 * MM, 6.5 * MM), (-26.5 * MM, 8.2 * MM), (-30.5 * MM, 8.2 * MM),
                  (-31.3 * MM, 6.8 * MM), (-31.3 * MM, 5.0 * MM)], 72, m["blue"], "tap_barrel")
    hole = cyl([(-31.2 * MM, 4.6 * MM), (-31.2 * MM, 0)], 32, m["dark"], "tap_outlet")
    P += [disc, barrel, hole]
    for p in (disc, barrel, hole):
        transform(p, None, (0, 0, za))
    for sgn in (-1, 1):  # side wings (pill shaped), centred 2.5 mm above the flange centre
        w = extrude_convex(rounded_poly(13.0 * MM, -3.4 * MM, 28.6 * MM, 3.4 * MM, 3.2 * MM, 6), -4.8 * MM, 4.8 * MM, m["blue"], "wing")
        if sgn < 0:
            w.pos[:, 0] *= -1
            w.nrm[:, 0] *= -1
            w.idx = w.idx.reshape(-1, 3)[:, [0, 2, 1]].reshape(-1)
        transform(w, None, (0, 2.5 * MM, za))
        P.append(w)
    slit = extrude_convex([(-0.7 * MM, -21 * MM), (0.7 * MM, -21 * MM), (0.7 * MM, 9 * MM), (-0.7 * MM, 9 * MM)], 0, 0.9 * MM, m["dark"], "slit")
    transform(slit, None, (0, 0, za + 15.6 * MM))
    P.append(slit)
    return P, [], (0, 0, 0)
