"""Lightweight GLB export for the public site -> contendio/modelos3d/ (run from this folder).

    python export_web.py

Same geometry/textures as the demo models, with textures downscaled (max 896 px, 1280 px for labels, lower quality) and
KHR_mesh_quantization (int8 normals, uint16 UVs/indices). Needs no external tool.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ["WEB"] = "1"
os.environ["WEB_OUT"] = str(ROOT / "contendio" / "modelos3d")

import build_round  # noqa: E402  (must be imported after the env vars are set)
import build_box  # noqa: E402

if __name__ == "__main__":
    (build_round.OUT / "preview").mkdir(exist_ok=True)
    for n in ("bottle-625ml", "bidon-7l", "bidon-20l", "lata"):
        build_round.build(n)
    build_box.build(True)
