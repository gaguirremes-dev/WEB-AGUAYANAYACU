"""Headless-Edge screenshot driver (CDP). Renders model-viewer cells of demo-replicas.html.

Usage: python shoot.py            -> all models, views front/back/side/threeq/top (+faucet) into ../preview
       python shoot.py bidon-20l  -> one model
Requires: websocket-client. Assumes the static server on 127.0.0.1:8000 serves the repo root.
"""
import base64, json, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
URL = "http://127.0.0.1:8000/_fuentes/modelos-3d/replicas/demo-replicas.html?shoot=1"
OUT = Path(__file__).resolve().parents[1] / "preview"
PORT = 9444
import os
TURN = os.environ.get('TURN') == '1'
# theta 0deg looks at the +Z face (front), 180deg = back
VIEWS = {
    "front": "0deg 85deg auto", "back": "180deg 85deg auto",
    "side": "90deg 85deg auto", "bottom": "20deg 168deg auto", "threeq": "35deg 70deg auto", "top": "0deg 20deg auto",
}
FAUCET = {"bidon-20l": ("0deg 82deg 0.34m", "0m 0.06m 0.14m"), "caja-20l": ("-18deg 78deg 0.5m", "0.06m 0.07m 0.1m")}


def main():
    only = sys.argv[1:] or None
    only = only or ["bottle-625ml"]
    OUT.mkdir(exist_ok=True)
    prof = Path(__file__).resolve().parent / "_prof"
    import shutil; shutil.rmtree(prof, ignore_errors=True)      # a stale HTTP cache once served old GLBs
    p = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={prof}",
                          "--no-first-run", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                          "--ignore-gpu-blocklist", "--window-size=1500,1100", "about:blank"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")); break
            except Exception:
                time.sleep(.5)
        ws = websocket.create_connection([t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"], timeout=120)
        n = [0]

        def call(m, **pr):
            n[0] += 1; ws.send(json.dumps({"id": n[0], "method": m, "params": pr}))
            while True:
                r = json.loads(ws.recv())
                if r.get("id") == n[0]: return r.get("result", {})

        ev = lambda e: call("Runtime.evaluate", expression=e, returnByValue=True, awaitPromise=True)["result"].get("value")
        call("Emulation.setDeviceMetricsOverride", width=1500, height=1100, deviceScaleFactor=1, mobile=False)
        call("Page.enable"); call("Network.enable"); call("Network.setCacheDisabled", cacheDisabled=True); call("Page.navigate", url=URL)
        time.sleep(6)
        ids = ev("[...document.querySelectorAll('model-viewer')].map(m=>m.id)")
        print("models:", ids)
        for mid in ids:
            if only and mid not in only: continue
            ev(f"""(()=>{{const m=document.getElementById('{mid}');m.removeAttribute('auto-rotate');m.autoRotate=false;m.resetTurntableRotation&&m.resetTurntableRotation();
              document.querySelector('header').style.display='none';document.querySelector('footer').style.display='none';
              document.querySelectorAll('.card').forEach(c=>{{if(!c.contains(m))c.style.display='none'}});
              const c=m.closest('.card');c.style.cssText='position:fixed;left:0;top:0;width:900px;height:900px;border-radius:0;background:linear-gradient(#fff,#d7eeff);z-index:99';
              c.querySelector('.btns').style.display='none';c.querySelector('h2').style.display='none';c.querySelector('small').style.display='none';
              m.style.height='900px';}})()""")
            ev(f"new Promise(r=>{{const m=document.getElementById('{mid}');m.loaded?r(1):m.addEventListener('load',()=>r(1),{{once:true}});setTimeout(()=>r(0),40000)}})")
            import unicodedata, re
            info = json.loads(ev(f"JSON.stringify(MODELS.find(m=>m.id==='{mid}'))"))
            views = {"front": VIEWS["front"], "back": VIEWS["back"], "side": info.get("lateral") or VIEWS["side"], "threeq": VIEWS["threeq"]}
            for lab, v in info.get("views", {}).items():
                slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", lab).encode("ascii", "ignore").decode().lower()).strip("-")
                views[slug] = (v[0], v[1]) if len(v) > 1 else v[0]
            if TURN:
                views = {f"turn{a:03d}": f"{a}deg 82deg auto" for a in range(0, 360, 45)}
                views["turn-top"] = "20deg 12deg auto"
                views["turn-bottom"] = "20deg 168deg auto"
                views["topdown"] = "0deg 1deg auto"; views = {k: v for k, v in views.items() if k == "topdown"} if os.environ.get("ONLYTOP") else views
                views["bottomup"] = "0deg 179deg auto"
            WT = [float(x) for x in os.environ["WTIMES"].split(",")] if os.environ.get("WTIMES") else None
            if WT:
                CLOSE = {"bottle-625ml": ("28deg 72deg 0.16m", "0m 0.165m 0m"), "bidon-7l": ("28deg 68deg 0.3m", "0m 0.25m 0m"),
                         "bidon-20l": ("20deg 55deg 0.55m", "0m 0.32m 0m")}
                views = {"side": VIEWS["side"], "threeq": VIEWS["threeq"], "topdown": "0deg 1deg auto"}
                if mid in CLOSE: views["closeup"] = CLOSE[mid]
            for vn, v in views.items():
                if isinstance(v, tuple): orbit, target = v
                else: orbit, target = v, ev(f"document.getElementById('{mid}').getAttribute('camera-target')")
                ev(f"(()=>{{const m=document.getElementById('{mid}');m.resetTurntableRotation&&m.resetTurntableRotation();m.cameraOrbit='{orbit}';m.cameraTarget='{target}';m.jumpCameraToGoal();}})()")
                time.sleep(1.0); ev("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"); time.sleep(4.0)
                print("  orbit", ev(f"JSON.stringify(document.getElementById('{mid}').getCameraOrbit())"))
                d = call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": 900, "height": 900, "scale": 1})["data"]
                (OUT / f"{mid}-{vn}.png").write_bytes(base64.b64decode(d))
                print("shot", mid, vn)
                if WT:
                    for tt in WT:
                        ev(f"(()=>{{const m=document.getElementById('{mid}');m.animationName='water';m.pause();m.currentTime={tt};}})()")
                        time.sleep(1.2)
                        dw = call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": 900, "height": 900, "scale": 1})["data"]
                        (OUT / f"{mid}-{vn}-t{tt:g}.png").write_bytes(base64.b64decode(dw))
                if os.environ.get("TWO") == "1":      # second frame of the (always playing) water animation, 1.3 s later
                    time.sleep(1.3)
                    d2 = call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": 900, "height": 900, "scale": 1})["data"]
                    (OUT / f"{mid}-{vn}-b.png").write_bytes(base64.b64decode(d2))
            if (not TURN) and ev(f"typeof BAGS!=='undefined' && !!BAGS['{mid}']"):
                # bag sequence + real mouse click test
                ev(f"(()=>{{const m=document.getElementById('{mid}');m.cameraTarget='0.17m 0.2m 0.04m';m.cameraOrbit='14deg 74deg 1.4m';m.jumpCameraToGoal();}})()")
                for i, pr in enumerate([0, 0.2, 0.4, 0.6, 0.8, 1.0]):
                    ev(f"setBagProgress('{mid}',{pr})")
                    time.sleep(1.0); ev("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"); time.sleep(2.5)
                    d = call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": 900, "height": 900, "scale": 1})["data"]
                    (OUT / f"{mid}-bag-seq-{i}.png").write_bytes(base64.b64decode(d))
                    print("shot", mid, "bag-seq", pr)
                ev(f"setBagProgress('{mid}',0)")
                # click test: real mouse press/release on the box centre
                ev(f"(()=>{{const m=document.getElementById('{mid}');m.cameraTarget=m.getAttribute('camera-target');m.cameraOrbit=m.getAttribute('camera-orbit');m.jumpCameraToGoal();}})()")
                time.sleep(3)
                for typ in ("mousePressed", "mouseReleased"):
                    call("Input.dispatchMouseEvent", type=typ, x=450, y=520, button="left", clickCount=1, pointerType="mouse")
                time.sleep(2.5)
                print("click test -> out:", ev(f"BAGS['{mid}'].out"), "p:", ev(f"BAGS['{mid}'].p"))
        ws.close()
    finally:
        p.terminate()


if __name__ == "__main__":
    main()
