"""Regenerate every GLB in ../ (run from this folder).

    python -m venv venv && venv/Scripts/pip install numpy pillow scipy opencv-python-headless websocket-client
    python build_all.py            # all models
    python shoot.py                # screenshots into ../preview (needs Edge + the static server on :8000)
"""
import build_round
import build_box

if __name__ == "__main__":
    (build_round.OUT / "preview").mkdir(exist_ok=True)
    for n in build_round.CFG:
        build_round.build(n)
    build_box.build(False)
    build_box.build(True)
    build_box.build_bag.build()
