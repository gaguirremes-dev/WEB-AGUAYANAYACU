"""Orthographic silhouette check: rasterise the GLB (front and back view) over the source photo mask and report IoU / edge error.

    python silhouette_check.py bidon-7l [tag]        -> preview/silhouette-<name>-<tag>-{front,back}.png + printed metrics
"""
import sys

import cv2
import numpy as np
import trimesh
from PIL import Image

import build_round as br
from common import *


def raster(glb, cx, y1, mpp, shape, mirror=False):
    sc = trimesh.load(str(glb))
    tris = []
    for m in sc.dump():
        v = np.asarray(m.vertices)
        f = np.asarray(m.faces)
        u = cx + (-v[:, 0] if mirror else v[:, 0]) / mpp
        w = y1 - v[:, 1] / mpp
        tris.append(np.stack([u, w], -1)[f])
    T = np.concatenate(tris).astype(np.float32)
    mask = np.zeros(shape, np.uint8)
    P = np.round(T * 16).astype(np.int32)
    for t in P:
        cv2.fillConvexPoly(mask, t, 1, shift=4)
    return mask.astype(bool)


def extents(m, rows):
    L = np.full(len(rows), np.nan)
    R = np.full(len(rows), np.nan)
    for i, y in enumerate(rows):
        xs = np.nonzero(m[y])[0]
        if len(xs):
            L[i], R[i] = xs[0], xs[-1]
    return L, R


def check(name, tag="after"):
    c = br.CFG[name]
    F, mF, pF = br.load_source(c["front"], c["fmode"])
    B, mB, pB = br.load_source(c["back"], c["bmode"])
    if c.get("handle"):   # the handle opening must stay empty (the geometry masks fill holes)
        mF = mF.copy(); mF[:290] = (F.max(2) > 30)[:290]
        mB = mB.copy(); mB[:290] = (B.min(2) < 238)[:290]
    y0, y1 = pF["y0"], pF["y1"]
    mpp = c["H"] / (y1 - y0)
    cx = pF["cx"]
    glb = OUT / f"{name}.glb"
    mm = raster(glb, cx, y1, mpp, mF.shape)
    mmb = raster(glb, cx, y1, mpp, mF.shape, mirror=True)
    # back photo mask warped into the front frame (uniform scale by height, mirrored about the axis)
    sy = (pB["y1"] - pB["y0"]) / (y1 - y0)
    M = np.array([[-1 / sy, 0, cx + pB["cx"] / sy], [0, 1 / sy, y0 - pB["y0"] / sy]], np.float32)
    mBw = cv2.warpAffine(mB.astype(np.uint8), M, (mF.shape[1], mF.shape[0]), flags=cv2.INTER_NEAREST).astype(bool)
    res = {}
    for key, ph, mod in (("front", mF, mm), ("back", mBw, mmb)):
        inter, uni = (ph & mod).sum(), (ph | mod).sum()
        res[key] = inter / uni
        rows = np.arange(y0 + 5, y1 - 5, 4)
        Lp, Rp = extents(ph, rows)
        Lm, Rm = extents(mod, rows)
        err = np.nanmax([np.abs(Lp - Lm), np.abs(Rp - Rm)], axis=0) * mpp * 1000
        res[key + "_edge_mm"] = (float(np.nanmean(err)), float(np.nanmax(err)), int(rows[np.nanargmax(err)]))
        rgb = (F if key == "front" else np.dstack([cv2.warpAffine(B[..., i], M, (mF.shape[1], mF.shape[0])) for i in range(3)])).copy()
        ov = (rgb * 0.45).astype(np.uint8)
        ov[ph & ~mod] = [0, 255, 0]       # photo only
        ov[mod & ~ph] = [255, 0, 0]       # model only
        ov[ph & mod] = (ov[ph & mod] * 0.5 + np.array([0, 60, 120]) * 0.5).astype(np.uint8)
        Image.fromarray(ov).save(OUT / "preview" / f"silhouette-{name}-{tag}-{key}.png")
    print(name, tag, "IoU front %.4f back %.4f" % (res["front"], res["back"]),
          "edge err mm (mean,max,row) front", tuple(round(v, 2) for v in res["front_edge_mm"]), "back", tuple(round(v, 2) for v in res["back_edge_mm"]))
    return res


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "after")
